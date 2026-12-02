"""API principal de PhisLens: OCR estructurado y noticias de ciberseguridad."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware

from information_extraction.service import NewsService

from .ocr_service import analyze_image_bytes


MAX_IMAGE_BYTES = 10 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
}


def allowed_origins() -> list[str]:
    raw = os.getenv("PHISLENS_ALLOWED_ORIGINS", "http://localhost:4321,http://127.0.0.1:4321")
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


app = FastAPI(
    title="PhisLens API",
    version="0.1.0",
    description="Extrae texto y datos de capturas de correo o WhatsApp y publica noticias verificables.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Accept", "Content-Type"],
)

news_service = NewsService()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "phislens"}


@app.post("/api/v1/analyze-image")
async def analyze_image(image: Annotated[UploadFile, File(description="Captura PNG, JPG o WEBP")]) -> dict:
    content_type = (image.content_type or "").lower()
    if content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(status_code=415, detail="Formato no compatible. Usa PNG, JPG o WEBP.")

    content = await image.read(MAX_IMAGE_BYTES + 1)
    await image.close()
    if not content:
        raise HTTPException(status_code=400, detail="La imagen está vacía.")
    if len(content) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="La imagen supera el límite de 10 MB.")

    safe_name = Path(image.filename or f"captura{ALLOWED_IMAGE_TYPES[content_type]}").name
    try:
        analysis = await run_in_threadpool(
            analyze_image_bytes,
            content,
            safe_name,
            ALLOWED_IMAGE_TYPES[content_type],
        )
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="No se pudo leer la imagen enviada.") from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="El motor OCR no está disponible temporalmente.") from exc
    return {"ok": True, "analysis": analysis}


@app.get("/api/v1/cyber-news")
async def cyber_news(
    limit: int = Query(6, ge=1, le=6),
    refresh: bool = Query(False, description="Actualiza los RSS en vez de usar la caché."),
) -> dict:
    return await run_in_threadpool(news_service.get_news, limit, refresh, None, None)

