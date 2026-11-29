"""Modelos de salida de la API."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, HttpUrl


class CyberNewsItem(BaseModel):
    id: str
    title: str
    summary: str
    url: HttpUrl
    image_url: HttpUrl | None = None
    published_at: datetime | None = None
    source: str
    source_type: str
    source_website: HttpUrl
    language: str
    categories: list[str] = Field(default_factory=list)
    methods: list[str] = Field(default_factory=list)
    relevance_score: float = 0.0


class SourceStatus(BaseModel):
    source: str
    source_key: str | None = None
    ok: bool
    items_read: int = 0
    error: str | None = None


class CyberNewsResponse(BaseModel):
    items: list[CyberNewsItem]
    count: int
    generated_at: datetime
    cache_status: str
    stale: bool = False
    selected_method: str | None = None
    selected_language: str | None = None
    requested_count: int
    available_count: int
    partial: bool = False
    sources: list[SourceStatus] = Field(default_factory=list)


class PhishingMethod(BaseModel):
    id: str
    label: str
    description: str
    available_count: int = 0
    has_six: bool = False
