"""Punto de entrada ASGI de PhisLens y compatibilidad con la API inicial."""

from pathlib import Path
from typing import Annotated

from fastapi import File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

from backend.app.main import app
from backend.app.api.v1.endpoints.news import news_service
from backend.ocr_service import analyze_image_bytes


_LEGACY_TYPES = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}


@app.post("/api/v1/analyze-image", include_in_schema=False)
async def legacy_analyze_image(image: Annotated[UploadFile, File()]) -> dict:
    """Contrato anterior conservado durante la migración del frontend."""
    content_type = (image.content_type or "").lower()
    if content_type not in _LEGACY_TYPES:
        raise HTTPException(status_code=415, detail="Formato no compatible. Usa PNG, JPG o WEBP.")
    content = await image.read(10 * 1024 * 1024 + 1)
    await image.close()
    if not content:
        raise HTTPException(status_code=400, detail="La imagen está vacía.")
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="La imagen supera el límite de 10 MB.")
    result = await run_in_threadpool(
        analyze_image_bytes,
        content,
        Path(image.filename or "captura").name,
        _LEGACY_TYPES[content_type],
    )
    return {"ok": True, "analysis": result}

__all__ = ["app"]

