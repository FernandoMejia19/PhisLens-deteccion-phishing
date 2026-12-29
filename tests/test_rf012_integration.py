"""Functional checks only: no dataset test split, fitting or scientific evaluation."""
from io import BytesIO
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend.main import app
from backend.app.ml import model_loader as loading
from backend.app.services import prediction_service as prediction
from backend.app.services import ocr_workflow_service as ocr
from backend.app.services.preprocessing_service import prepare_input
from backend.app.core.exceptions import PhisLensError


def image_bytes():
    stream = BytesIO()
    Image.new("RGB", (40, 40), "white").save(stream, format="PNG")
    return stream.getvalue()


def test_startup_loads_real_rf012_once():
    with TestClient(app) as client:
        first = loading.model_loader.get()
        assert loading.model_loader.get() is first
        status = client.get("/api/v1/model/status").json()
        assert status["loaded"] and status["model_id"] == "RF-012"
        assert status["sha256"] == "f28b2be17ae2dcb3f162dddcc99e4d1bbabe41a19cfa2e2f05606e7029bf2ba3"
        assert status["threshold"] == 0.5 and not status["externally_validated"]
        assert list(first.classes_) == [0, 1]


def test_hash_mismatch_blocks_deserialization(monkeypatch):
    monkeypatch.setattr(loading, "file_sha256", lambda _: "changed")
    monkeypatch.setattr(loading.joblib, "load", lambda _: pytest.fail("Must not deserialize"))
    with pytest.raises(PhisLensError, match="integridad"):
        loading.ModelLoader("RF-012").get()


def test_b3_remains_loadable_and_does_not_change_default():
    assert list(loading.ModelLoader("B3").get().classes_) == [0, 1]
    assert loading.model_loader.model_id == "RF-012"


def test_invalid_model_configuration():
    with pytest.raises(PhisLensError):
        loading.ModelLoader("unknown").get()


def test_loading_and_prediction_never_fit(monkeypatch):
    from sklearn.pipeline import Pipeline
    monkeypatch.setattr(Pipeline, "fit", lambda *_args, **_kwargs: pytest.fail("Inference must never fit"))
    model = loading.ModelLoader("RF-012").get()
    assert model.predict_proba(prepare_input("", "Mensaje funcional")).shape == (1, 2)


def test_image_content_must_match_declared_format():
    stream = BytesIO()
    Image.new("RGB", (40, 40), "white").save(stream, format="JPEG")
    response = TestClient(app).post("/api/v1/analyze/image", files={"image": ("fake.png", stream.getvalue(), "image/png")})
    assert response.status_code == 415
    assert response.json()["error"]["code"] == "image_format_mismatch"


def test_runtime_mismatch(monkeypatch):
    monkeypatch.setattr(loading.importlib.metadata, "version", lambda _: "0.0")
    with pytest.raises(PhisLensError) as error:
        loading.ModelLoader("RF-012").get()
    assert error.value.code == "model_runtime_incompatible"


@pytest.mark.parametrize("subject,message", [
    ("Reunión de proyecto", "La reunión del proyecto será mañana a las diez en el aula habitual."),
    ("Urgente: cuenta suspendida", "Su cuenta bancaria ha sido bloqueada. Verifica tu contraseña y código de seguridad inmediatamente en https://acceso.example.com para evitar la suspensión."),
])
def test_real_api_matches_original_pipeline(subject, message):
    # The intended legitimate fixture may be a false positive; never hide it.
    frame = prepare_input(subject, message)
    from experiments.random_forest.original import inputs
    pd.testing.assert_frame_equal(frame, inputs(frame))
    model = loading.model_loader.get()
    expected = float(model.predict_proba(frame)[0, list(model.classes_).index(1)])
    with TestClient(app) as client:
        response = client.post("/api/v1/analyze/text", json={"source_type": "email", "subject": subject, "message": message})
    assert response.status_code == 200
    result = response.json()
    assert result["prediction"]["phishing_score"] == round(expected, 6)
    assert result["prediction"]["predicted_class"] == int(expected >= 0.5)
    assert result["model"]["model_id"] == "RF-012"
    assert result["processing_ms"] >= 0 and result["input_type"] == "text"
    assert result["ocr"]["status"] == "not_applicable"
    assert result["warnings"]


@pytest.mark.parametrize("payload", [{}, {"message": ""}, {"message": "  "}, {"message": None}, {"message": 123}, {"message": "x", "source_type": "invalid"}])
def test_bad_text(payload):
    assert TestClient(app).post("/api/v1/analyze/text", json=payload).status_code == 422


def test_class_order_is_not_assumed(monkeypatch):
    model = SimpleNamespace(named_steps={"classifier": SimpleNamespace(classes_=[1, 0])},
                            predict_proba=lambda _: np.array([[0.8, 0.2]]))
    monkeypatch.setattr(prediction.model_loader, "get", lambda: model)
    monkeypatch.setattr(prediction.model_loader, "metadata", lambda: {"model_id": "fixture"})
    assert prediction.analyze_text("", "Mensaje", "general")["prediction"]["phishing_score"] == 0.8


def test_inference_failure_is_safe(monkeypatch):
    def fail(_):
        raise RuntimeError("private internal detail")
    model = SimpleNamespace(named_steps={"classifier": SimpleNamespace(classes_=[0, 1])}, predict_proba=fail)
    monkeypatch.setattr(prediction.model_loader, "get", lambda: model)
    response = TestClient(app).post("/api/v1/analyze/text", json={"message": "Mensaje"})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "inference_error"
    assert "private" not in response.text


@pytest.mark.parametrize("failure,code,status", [
    ("empty", "ocr_text_not_found", 422), ("exception", "ocr_unavailable", 503),
])
def test_ocr_failures(monkeypatch, failure, code, status):
    def extract(*_):
        if failure == "exception":
            raise RuntimeError("private")
        return {"raw_text": ""}
    monkeypatch.setattr(ocr, "analyze_image_bytes", extract)
    response = TestClient(app).post("/api/v1/analyze/image", files={"image": ("blank.png", image_bytes(), "image/png")})
    assert response.status_code == status
    assert response.json()["error"]["code"] == code
    assert "private" not in response.text


def test_ocr_confirmation_metadata_and_retry(monkeypatch):
    monkeypatch.setattr(ocr, "analyze_image_bytes", lambda *_: {
        "raw_text": "Texto OCR", "document_type": "email", "ocr": {"mean_confidence": .8},
        "warnings": ["Revisar texto pequeño"]})
    client = TestClient(app)
    extracted = client.post("/api/v1/analyze/image", files={"image": ("mail.png", image_bytes(), "image/png")}).json()
    payload = {"analysis_id": extracted["analysis_id"], "confirmed_text": "Texto corregido"}
    from backend.app.services import multilayer_analysis_service
    with monkeypatch.context() as patched:
        def fail(*_):
            raise PhisLensError("Temporal", status_code=503)
        patched.setattr(multilayer_analysis_service, "analyze_text", fail)
        assert client.post("/api/v1/analyze/image/confirm", json=payload).status_code == 503
    response = client.post("/api/v1/analyze/image/confirm", json=payload)
    assert response.status_code == 200
    result = response.json()
    assert result["analysis_id"] == payload["analysis_id"]
    assert result["original_text"] == "Texto corregido"
    assert result["input_type"] == "image" and result["ocr"]["status"] == "confirmed"
    assert "Revisar texto pequeño" in result["warnings"]
    assert client.post("/api/v1/analyze/image/confirm", json=payload).status_code == 404
