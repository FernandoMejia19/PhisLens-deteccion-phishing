from __future__ import annotations

import os
from dataclasses import dataclass


def _origins() -> tuple[str, ...]:
    raw = os.getenv("PHISLENS_ALLOWED_ORIGINS", "http://localhost:4321,http://127.0.0.1:4321")
    return tuple(item.strip() for item in raw.split(",") if item.strip())


@dataclass(frozen=True)
class Settings:
    app_name: str = "PhisLens API"
    app_version: str = "1.0.0"
    api_prefix: str = "/api/v1"
    max_image_bytes: int = int(os.getenv("PHISLENS_MAX_IMAGE_BYTES", str(10 * 1024 * 1024)))
    max_text_chars: int = int(os.getenv("PHISLENS_MAX_TEXT_CHARS", "50000"))
    allowed_origins: tuple[str, ...] = _origins()


settings = Settings()
