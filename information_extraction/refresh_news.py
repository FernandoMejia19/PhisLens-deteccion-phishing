"""Actualiza manualmente el caché usado por la API."""

from __future__ import annotations

from .service import NewsService


def main() -> None:
    payload = NewsService().get_news(limit=6, refresh=True)
    print(f"Noticias: {payload['count']} | estado: {payload['cache_status']}")
    for status in payload["sources"]:
        print(f"- {status['source']}: {'OK' if status['ok'] else status.get('error', 'error')}")


if __name__ == "__main__":
    main()
