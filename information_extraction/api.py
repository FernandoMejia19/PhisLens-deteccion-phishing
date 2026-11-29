"""API HTTP para presentar seis noticias verificables en PhisLens."""

from __future__ import annotations

import os
from typing import Literal

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware

from .config import DEFAULT_LIMIT, MAX_LIMIT, method_catalog
from .models import CyberNewsResponse, PhishingMethod
from .service import NewsService


def allowed_origins() -> list[str]:
    raw = os.getenv("NEWS_ALLOWED_ORIGINS", "http://localhost:5173,http://localhost:3000")
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


app = FastAPI(
    title="PhisLens Cyber News API",
    version="1.0.0",
    description="Agrega fuentes oficiales sobre phishing, smishing, quishing y suplantación.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins(),
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["Accept", "Content-Type"],
)

service = NewsService()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "cyber-news"}


@app.get("/api/v1/cyber-news", response_model=CyberNewsResponse)
def cyber_news(
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
    method: Literal[
        "email_phishing",
        "smishing_whatsapp",
        "quishing",
        "spear_phishing",
        "vishing",
        "bec",
        "social_media",
    ] | None = Query(None, description="Modalidad concreta de phishing."),
    language: Literal["es", "en", "all"] = Query("es", description="Idioma del artículo; use all para ambos."),
    refresh: bool = Query(False, description="Fuerza actualización de los RSS; usar sólo desde tareas internas."),
) -> dict:
    selected_language = None if language == "all" else language
    return service.get_news(limit=limit, refresh=refresh, method=method, language=selected_language)


@app.get("/api/v1/cyber-news/methods", response_model=list[PhishingMethod])
def phishing_methods(
    language: Literal["es", "en", "all"] = Query("es"),
) -> list[dict]:
    selected_language = None if language == "all" else language
    catalog = method_catalog()
    for method in catalog:
        result = service.get_news(limit=6, method=method["id"], language=selected_language)
        method["available_count"] = result["available_count"]
        method["has_six"] = result["available_count"] >= 6
    return catalog
