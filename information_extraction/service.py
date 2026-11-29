"""Agregador de fuentes oficiales sobre phishing y suplantación de identidad."""

from __future__ import annotations

import hashlib
import json
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import feedparser
import requests
from bs4 import BeautifulSoup

from .config import CACHE_TTL_SECONDS, CATEGORY_TERMS, DEFAULT_LIMIT, METHODS, TRUSTED_SOURCES, TrustedSource


PACKAGE_ROOT = Path(__file__).resolve().parent
DEFAULT_CACHE_PATH = PACKAGE_ROOT / "data" / "cyber_news_cache.json"
USER_AGENT = "PhisLens/1.0 (+academic cybersecurity news aggregator)"
MAX_SUMMARY_LENGTH = 420


def clean_text(value: str | None, limit: int = MAX_SUMMARY_LENGTH) -> str:
    """Elimina HTML y limita texto remoto antes de devolverlo al frontend."""
    text = BeautifulSoup(value or "", "html.parser").get_text(" ", strip=True)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1].rsplit(" ", 1)[0] + "…"


def parse_datetime(entry: Any) -> datetime | None:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if not parsed:
        return None
    try:
        return datetime(*parsed[:6], tzinfo=UTC)
    except (TypeError, ValueError):
        return None


def safe_link(url: str, source: TrustedSource) -> str | None:
    """Acepta sólo HTTPS y dominios declarados para impedir enlaces inyectados en un feed."""
    try:
        parsed = urlparse(url.strip())
    except (AttributeError, ValueError):
        return None
    if parsed.scheme != "https" or (parsed.hostname or "").lower() not in source.allowed_hosts:
        return None
    return parsed.geturl()


def extract_image(entry: Any, source: TrustedSource) -> str | None:
    candidates: list[str] = []
    for media in entry.get("media_content", []):
        if media.get("url"):
            candidates.append(media["url"])
    for media in entry.get("media_thumbnail", []):
        if media.get("url"):
            candidates.append(media["url"])
    for enclosure in entry.get("enclosures", []):
        if str(enclosure.get("type", "")).startswith("image/") and enclosure.get("href"):
            candidates.append(enclosure["href"])
    # Las imágenes pueden vivir en CDN del editor. Para no ampliar la lista de confianza,
    # sólo se aceptan las alojadas en el mismo dominio oficial.
    for candidate in candidates:
        validated = safe_link(candidate, source)
        if validated:
            return validated
    return None


def classify(title: str, summary: str) -> tuple[list[str], float]:
    title_lower = title.casefold()
    summary_lower = summary.casefold()
    categories: list[str] = []
    score = 0.0
    for category, terms in CATEGORY_TERMS.items():
        title_hits = sum(term.casefold() in title_lower for term in terms)
        summary_hits = sum(term.casefold() in summary_lower for term in terms)
        if title_hits or summary_hits:
            categories.append(category)
            score += title_hits * 5.0 + summary_hits * 1.5
    return categories, score


def classify_methods(title: str, summary: str) -> list[str]:
    combined = f"{title} {summary}".casefold()
    return [
        method_id
        for method_id, data in METHODS.items()
        if any(str(term).casefold() in combined for term in data["terms"])
    ]


def normalize_entry(entry: Any, source: TrustedSource) -> dict[str, Any] | None:
    title = clean_text(entry.get("title"), limit=220)
    summary = clean_text(entry.get("summary") or entry.get("description"))
    link = safe_link(entry.get("link", ""), source)
    if not title or not link:
        return None
    categories, relevance = classify(title, summary)
    methods = list(dict.fromkeys([*classify_methods(title, summary), *source.default_methods]))
    if not categories and not methods:
        return None
    published = parse_datetime(entry)
    digest = hashlib.sha256(link.encode("utf-8")).hexdigest()[:20]
    return {
        "id": digest,
        "title": title,
        "summary": summary or "La fuente no proporcionó un resumen.",
        "url": link,
        "image_url": extract_image(entry, source),
        "published_at": published.isoformat() if published else None,
        "source": source.name,
        "source_key": source.key,
        "source_type": source.source_type,
        "source_website": source.website,
        "language": source.language,
        "categories": categories,
        "methods": methods,
        "relevance_score": relevance,
    }


class NewsService:
    """Obtiene, filtra, deduplica y almacena temporalmente noticias confiables."""

    def __init__(self, cache_path: Path = DEFAULT_CACHE_PATH, timeout: float = 12.0) -> None:
        self.cache_path = cache_path
        self.timeout = timeout
        self._lock = threading.Lock()

    def _fetch_source(self, source: TrustedSource) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        try:
            response = requests.get(
                source.feed_url,
                headers={"User-Agent": USER_AGENT, "Accept": "application/rss+xml, application/atom+xml, text/xml"},
                timeout=self.timeout,
            )
            response.raise_for_status()
            parsed = feedparser.parse(response.content)
            if parsed.bozo and not parsed.entries:
                raise ValueError(f"RSS inválido: {parsed.bozo_exception}")
            items = [item for entry in parsed.entries if (item := normalize_entry(entry, source))]
            return items, {"source": source.name, "source_key": source.key, "ok": True, "items_read": len(parsed.entries)}
        except (requests.RequestException, ValueError) as exc:
            return [], {
                "source": source.name,
                "source_key": source.key,
                "ok": False,
                "items_read": 0,
                "error": str(exc)[:240],
            }

    @staticmethod
    def _sort_key(item: dict[str, Any]) -> tuple[datetime, float]:
        raw_date = item.get("published_at")
        try:
            date = datetime.fromisoformat(raw_date) if raw_date else datetime.min.replace(tzinfo=UTC)
        except ValueError:
            date = datetime.min.replace(tzinfo=UTC)
        return date, float(item.get("relevance_score", 0))

    @classmethod
    def select_items(cls, items: list[dict[str, Any]], limit: int = DEFAULT_LIMIT) -> list[dict[str, Any]]:
        """Prioriza actualidad y diversidad, con un máximo inicial de tres notas por fuente."""
        unique: dict[str, dict[str, Any]] = {}
        for item in items:
            url = item["url"]
            if url not in unique:
                unique[url] = dict(item)
                continue
            current = unique[url]
            current["categories"] = list(dict.fromkeys([*current.get("categories", []), *item.get("categories", [])]))
            current["methods"] = list(dict.fromkeys([*current.get("methods", []), *item.get("methods", [])]))
            current["relevance_score"] = max(
                float(current.get("relevance_score", 0)),
                float(item.get("relevance_score", 0)),
            )
        ordered = sorted(unique.values(), key=cls._sort_key, reverse=True)
        selected: list[dict[str, Any]] = []
        per_source: dict[str, int] = {}
        for item in ordered:
            source = item["source"]
            if per_source.get(source, 0) >= 3:
                continue
            selected.append(item)
            per_source[source] = per_source.get(source, 0) + 1
            if len(selected) == limit:
                return selected
        for item in ordered:
            if item not in selected:
                selected.append(item)
                if len(selected) == limit:
                    break
        return selected

    def _read_cache(self) -> dict[str, Any] | None:
        try:
            return json.loads(self.cache_path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            return None

    def _write_cache(self, payload: dict[str, Any]) -> None:
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.cache_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(self.cache_path)

    @staticmethod
    def _cache_age_seconds(payload: dict[str, Any]) -> float:
        try:
            generated = datetime.fromisoformat(payload["generated_at"])
            return (datetime.now(UTC) - generated).total_seconds()
        except (KeyError, TypeError, ValueError):
            return float("inf")

    @classmethod
    def filter_items(
        cls,
        items: list[dict[str, Any]],
        method: str | None,
        language: str | None,
    ) -> list[dict[str, Any]]:
        filtered = items
        if method:
            filtered = [item for item in filtered if method in item.get("methods", [])]
        if language:
            filtered = [item for item in filtered if item.get("language") == language]
        return filtered

    @classmethod
    def _response(
        cls,
        payload: dict[str, Any],
        limit: int,
        method: str | None,
        language: str | None,
        cache_status: str,
        stale: bool,
    ) -> dict[str, Any]:
        matching = cls.filter_items(payload.get("items", []), method, language)
        selected = cls.select_items(matching, limit)
        return {
            **payload,
            "items": selected,
            "count": len(selected),
            "cache_status": cache_status,
            "stale": stale,
            "selected_method": method,
            "selected_language": language,
            "requested_count": limit,
            "available_count": len(matching),
            "partial": len(selected) < limit,
        }

    def get_news(
        self,
        limit: int = DEFAULT_LIMIT,
        refresh: bool = False,
        method: str | None = None,
        language: str | None = "es",
    ) -> dict[str, Any]:
        cache = self._read_cache()
        if cache and not refresh and self._cache_age_seconds(cache) < CACHE_TTL_SECONDS:
            return self._response(cache, limit, method, language, "fresh", False)

        with self._lock:
            # Otro hilo pudo actualizar mientras éste esperaba el bloqueo.
            cache = self._read_cache()
            if cache and not refresh and self._cache_age_seconds(cache) < CACHE_TTL_SECONDS:
                return self._response(cache, limit, method, language, "fresh", False)

            all_items: list[dict[str, Any]] = []
            statuses: list[dict[str, Any]] = []
            with ThreadPoolExecutor(max_workers=5, thread_name_prefix="news-feed") as executor:
                results = executor.map(self._fetch_source, TRUSTED_SOURCES)
            for items, status in results:
                all_items.extend(items)
                statuses.append(status)

            failed_keys = {status["source_key"] for status in statuses if not status["ok"]}
            if cache and failed_keys:
                all_items.extend(
                    item for item in cache.get("items", []) if item.get("source_key") in failed_keys
                )

            selected = self.select_items(all_items, 200)
            if selected:
                payload = {
                    "items": selected,
                    "count": len(selected),
                    "generated_at": datetime.now(UTC).isoformat(),
                    "cache_status": "refreshed",
                    "stale": False,
                    "sources": statuses,
                }
                self._write_cache(payload)
                return self._response(payload, limit, method, language, "refreshed", False)

            if cache and cache.get("items"):
                fallback_payload = {**cache, "sources": statuses}
                return self._response(fallback_payload, limit, method, language, "stale_fallback", True)
            return {
                "items": [],
                "count": 0,
                "generated_at": datetime.now(UTC).isoformat(),
                "cache_status": "unavailable",
                "stale": False,
                "selected_method": method,
                "selected_language": language,
                "requested_count": limit,
                "available_count": 0,
                "partial": True,
                "sources": statuses,
            }
