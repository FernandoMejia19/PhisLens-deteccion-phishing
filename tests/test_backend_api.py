from fastapi.testclient import TestClient

from backend import main
from backend.ocr_service import phone_details


client = TestClient(main.app)


def test_phone_details_adds_country_and_location() -> None:
    details = phone_details("+1 (707) 744-5834")
    assert details is not None
    assert details["e164"] == "+17077445834"
    assert details["country_code"] == "US"
    assert details["country"]


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "phislens"}


def test_rejects_unsupported_upload() -> None:
    response = client.post(
        "/api/v1/analyze-image",
        files={"image": ("captura.txt", b"texto", "text/plain")},
    )
    assert response.status_code == 415


def test_analyze_image_contract(monkeypatch) -> None:
    expected = {
        "document_type": "text",
        "subtype": "plain_text",
        "raw_text": "Mensaje de prueba",
        "ocr": {"region_count": 1, "mean_confidence": 0.95},
        "entities": {"emails": [], "phones": [], "urls": []},
    }
    monkeypatch.setattr(main, "analyze_image_bytes", lambda *_args: expected)
    response = client.post(
        "/api/v1/analyze-image",
        files={"image": ("captura.png", b"imagen-ficticia", "image/png")},
    )
    assert response.status_code == 200
    assert response.json() == {"ok": True, "analysis": expected}


def test_news_endpoint_is_limited_to_six(monkeypatch) -> None:
    monkeypatch.setattr(
        main.news_service,
        "get_news",
        lambda limit, refresh, method, language: {"items": [], "count": 0, "requested_count": limit},
    )
    response = client.get("/api/v1/cyber-news?limit=6")
    assert response.status_code == 200
    assert response.json()["requested_count"] == 6
    assert client.get("/api/v1/cyber-news?limit=7").status_code == 422

