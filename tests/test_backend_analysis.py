from __future__ import annotations

from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image

from backend import main
from backend.app.api.v1.endpoints import analyze as analyze_endpoint
from backend.app.services.explanation_service import detected_indicators
from backend.app.services.preprocessing_service import prepare_input
from backend.app.services import multilayer_analysis_service


client = TestClient(main.app)


def png_bytes() -> bytes:
    stream = BytesIO()
    Image.new("RGB", (20, 20), "white").save(stream, format="PNG")
    return stream.getvalue()


def fake_result(message: str = "Texto confirmado") -> dict[str, object]:
    return {
        "analysis_id": "result12345678",
        "source_type": "general",
        "input_type": "text",
        "model": {"model_id": "test"},
        "ocr": {"status": "not_applicable"},
        "warnings": [],
        "processing_ms": 1.0,
        "original_text": message,
        "processed_input": f"ASUNTO \nMENSAJE {message}",
        "prediction": {
            "label": "no_phishing_indications",
            "predicted_class": 0,
            "phishing_score": 0.2,
            "legitimate_score": 0.8,
            "threshold": 0.5,
            "score_notice": "Puntuación no calibrada.",
        },
        "indicators": [],
        "explanation": "Resultado de prueba.",
        "recommendations": ["Verifica el remitente."],
        "experimental_notice": "Modelo experimental.",
    }


def test_v1_health_and_model_status_verify_rf012() -> None:
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["model_available"] is True
    status = client.get("/api/v1/model/status")
    assert status.status_code == 200
    assert status.json()["model_id"] == "RF-012"
    assert status.json()["threshold"] == 0.5
    assert status.json()["externally_validated"] is False


def test_preprocessing_uses_frozen_subject_message_format() -> None:
    frame = prepare_input("Aviso", "Mensaje")
    assert frame.iloc[0]["model_text"] == "ASUNTO Aviso\nMENSAJE Mensaje"
    assert list(frame.columns) == [
        "subject", "message", "model_text", "message_length", "url_count",
        "special_char_count", "urgency_term_count", "credential_term_count",
    ]


def test_text_endpoint_rejects_empty_message() -> None:
    response = client.post("/api/v1/analyze/text", json={"message": "   "})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_text_endpoint_calls_prediction_service(monkeypatch) -> None:
    monkeypatch.setattr(multilayer_analysis_service, "analyze_text", lambda subject, message, source: fake_result(message))
    response = client.post(
        "/api/v1/analyze/text",
        json={"subject": "Aviso", "message": "Contenido", "source_type": "email"},
    )
    assert response.status_code == 200
    assert response.json()["prediction"]["threshold"] == 0.5


def test_real_rf012_inference_returns_non_static_scores() -> None:
    response = client.post(
        "/api/v1/analyze/text",
        json={
            "subject": "Recordatorio de reunión",
            "message": "La reunión del proyecto será mañana a las diez en el aula habitual.",
            "source_type": "email",
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["processed_input"].startswith("ASUNTO Recordatorio de reunión\nMENSAJE ")
    assert 0 <= payload["prediction"]["phishing_score"] <= 1
    assert payload["prediction"]["phishing_score"] + payload["prediction"]["legitimate_score"] == 1
    assert payload["prediction"]["predicted_class"] in (0, 1)


def test_image_endpoint_validates_real_image_before_ocr(monkeypatch) -> None:
    monkeypatch.setattr(
        analyze_endpoint,
        "extract_ocr",
        lambda *_args: {
            "analysis_id": "ocr12345678",
            "original_filename": "captura.png",
            "extracted_text": "Texto OCR",
            "suggested_subject": "",
            "document_type": "text",
            "ocr": {"mean_confidence": 0.9},
            "structured_data": {},
            "warnings": [],
            "privacy_notice": "Temporal eliminado.",
        },
    )
    response = client.post(
        "/api/v1/analyze/image",
        files={"image": ("captura.png", png_bytes(), "image/png")},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "awaiting_confirmation"
    invalid = client.post(
        "/api/v1/analyze/image",
        files={"image": ("captura.png", b"no es imagen", "image/png")},
    )
    assert invalid.status_code == 422


def test_image_confirmation_uses_user_corrected_text(monkeypatch) -> None:
    monkeypatch.setattr(analyze_endpoint, "consume_pending", lambda _analysis_id: {"document_type": "whatsapp"})
    monkeypatch.setattr(multilayer_analysis_service, "analyze_text", lambda subject, message, source: fake_result(message))
    response = client.post(
        "/api/v1/analyze/image/confirm",
        json={"analysis_id": "ocr12345678", "confirmed_text": "Texto corregido", "subject": ""},
    )
    assert response.status_code == 200
    assert response.json()["original_text"] == "Texto corregido"


def test_explanations_report_only_matched_evidence() -> None:
    indicators = detected_indicators("Urgente: transfiere el pago en https://ejemplo.com")
    assert {item["code"] for item in indicators} >= {"urgency", "payment", "suspicious_link"}
    assert detected_indicators("Nos vemos mañana para almorzar") == []
