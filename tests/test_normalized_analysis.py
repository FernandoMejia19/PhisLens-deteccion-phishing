from io import BytesIO
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pydantic import TypeAdapter, ValidationError

from backend.app.ml.model_loader import ModelLoader
from backend.app.schemas import normalized as n
from backend.app.services import normalization_service as normalize
from backend.app.services import ocr_workflow_service as ocr
from backend.app.services import prediction_service as prediction
from backend.main import app

QUERY = "?contract=normalized-v1"
TEXT = "/api/v1/analyze/text"
IMAGE = "/api/v1/analyze/image"
CONFIRM = f"{IMAGE}/confirm"
CLIENT = TestClient(app)


@pytest.fixture(autouse=True)
def disable_network_checks(monkeypatch, tmp_path):
    monkeypatch.setenv("PHISLENS_OCR_DB", str(tmp_path / "ocr.sqlite3"))
    monkeypatch.setenv("PHISLENS_DNS_ENABLED", "false")
    monkeypatch.setenv("PHISLENS_SAFE_BROWSING_ENABLED", "false")


@pytest.fixture
def provenance():
    return {"origin": "user_input", "sources": [
        {"artifact_id": "test-artifact", "content_version": 1, "locator": {"kind": "field", "path": "text"}}
    ]}


@pytest.mark.parametrize("state,reason", [
    ("available", None), ("not_provided", "cleared"), ("not_applicable", "channel_without_subject"),
    ("not_visible", "cropped"), ("extraction_failed", "unreadable"),
])
def test_discriminated_availability(state, reason, provenance):
    adapter = TypeAdapter(n.Value[n.Text])
    payload = {"availability": state, "provenance": provenance}
    payload.update({"value": "texto"} if reason is None else {"reason": reason})
    assert adapter.validate_python(payload).availability == state


@pytest.mark.parametrize("payload", [
    {"availability": "not_applicable", "reason": "omitted"},
    {"availability": "not_applicable", "reason": "channel_without_subject", "value": None},
    {"availability": "not_provided", "reason": "cropped"},
    {"availability": "not_visible", "reason": "unreadable"},
    {"availability": "extraction_failed", "reason": "not_detected"},
    {"availability": "available", "value": "  "},
    {"availability": "available", "value": "texto", "reason": "cleared"},
])
def test_availability_rejects_invalid_combination(payload, provenance):
    with pytest.raises(ValidationError):
        TypeAdapter(n.Value[n.Text]).validate_python({**payload, "provenance": provenance})


@pytest.fixture
def draft(monkeypatch):
    png = BytesIO()
    Image.new("RGB", (80, 80), "white").save(png, format="PNG")
    def fixture_image(*_):
        return {
            "raw_text": "De: anterior@example.com\nAsunto: anterior\nMensaje: https://old.example.com",
        "document_type": "email",
        "email": {"subject": "anterior"},
        "ocr": {"mean_confidence": .8, "regions": [
            {"text": "anterior", "confidence": .8, "x_min": 1, "x_max": 30, "y_min": 1, "y_max": 9}
        ]},
        }

    monkeypatch.setattr(ocr, "analyze_image_bytes", fixture_image)
    monkeypatch.setattr(ocr, "analyze_image_memory", fixture_image)
    response = CLIENT.post(IMAGE + QUERY, files={"image": ("sample.png", png.getvalue(), "image/png")})
    assert response.status_code == 200, response.text
    return response.json()


def confirm_payload(draft, channel, **overrides):
    return {
        "analysis_id": draft["analysis_id"], "session_id": draft["ocr"]["session_id"],
        "confirmation_id": "confirmation-test", "expected_content_version": draft["content_version"],
        "confirmed_channel": channel, "confirmed_text": "Mensaje: Verifica la información.",
        **overrides,
    }


def test_draft_has_no_effective_subject(draft):
    assert draft["kind"] == "draft" and draft["contract"] == "normalized-v1"
    assert "subject" not in draft["content"] and "channel" not in draft
    assert draft["ocr"]["suggested_subject"]["value"] == "anterior"
    assert draft["content"]["confirmed_text"]["reason"] == "not_confirmed"


@pytest.mark.parametrize("channel", ["sms", "whatsapp", "general"])
def test_subject_rejected_before_analysis_and_inapplicable_in_both_flows(channel, draft, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Un asunto incompatible no debe llegar a ningún analizador")

    with monkeypatch.context() as patched:
        patched.setattr(normalize, "_run", unexpected)
        text = CLIENT.post(TEXT + QUERY, json={"subject": "https://no.example.com",
                                              "source_type": channel, "message": "Mensaje."})
        image = CLIENT.post(CONFIRM + QUERY, json=confirm_payload(draft, channel, subject="No aplica"))
    for response in (text, image):
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "subject_not_applicable"

    text = CLIENT.post(TEXT + QUERY, json={"source_type": channel, "message": "Asunto: texto del cuerpo"})
    image = CLIENT.post(CONFIRM + QUERY, json=confirm_payload(draft, channel))
    for response in (text, image):
        assert response.status_code == 200, response.text
        value = response.json()["content"]["subject"]
        assert value["availability"] == "not_applicable" and "value" not in value
    assert text.json()["content"]["body"]["value"] == "Asunto: texto del cuerpo"
    assert image.json()["kind"] == "snapshot"


@pytest.mark.parametrize("subject,expected", [("Asunto actualizado", "Asunto actualizado"), ("", None)])
def test_ocr_recomputes_evidence_and_uses_edit_or_explicit_clear(draft, subject, expected):
    payload = confirm_payload(draft, "email", subject=subject, confirmed_text=(
        "De: nuevo@example.org\nAsunto: anterior\nMensaje: Revisa https://new.example.org/ruta"
    ))
    response = CLIENT.post(CONFIRM + QUERY, json=payload)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["content_version"] == 2
    actual = result["content"]["subject"]
    if expected:
        assert actual["value"] == expected
        assert actual["provenance"]["origin"] == "ocr_confirmed"
    else:
        assert actual["availability"] == "not_provided" and actual["reason"] == "cleared"
    assert result["identity"]["email"]["value"] == "nuevo@example.org"
    assert [item["original"] for item in result["urls"]["value"]] == ["https://new.example.org/ruta"]
    assert all(item["content_version"] == 2 for item in result["evidence"]["value"])
    assert "old.example.com" in result["content"]["original_text"]["value"]
    assert "old.example.com" not in result["content"]["confirmed_text"]["value"]


@pytest.mark.parametrize(("message", "address", "name", "missing"), [
    ("From: Agente <remitente@example.org>\nMensaje: Hola", "remitente@example.org", "Agente", None),
    ("From: remitente@example.org\nMensaje: Hola", "remitente@example.org", None, "not_detected"),
    ("From: remitente@example.org\n\nMensaje reenviado. Persona citada <citado@example.net>",
     "remitente@example.org", None, "not_detected"),
    ("Correo: remitente@example.org\nMensaje:\nDe: Persona citada <citado@example.net>",
     "remitente@example.org", None, "not_detected"),
    ("From: Agente <remitente@example.org>\nFrom: contacto@example.net\nMensaje: Hola",
     None, None, "ambiguous_attribution"),
])
def test_email_sender_comes_from_same_declaration(message, address, name, missing):
    response = CLIENT.post(TEXT + QUERY, json={"source_type": "email", "message": message})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["identity"]["email"].get("value") == address
    display = result["identity"]["display_name"]
    assert display.get("value") == name
    if missing:
        assert display["reason"] == missing
    else:
        for field in ("email", "display_name"):
            item = result["identity"][field]
            location = item["provenance"]["sources"][0]["locator"]
            assert message[location["start"]:location["end"]] == item["value"]
    if "citado@example.net" in message:
        cited = {(item["field"], item["value"]): item for item in result["evidence"]["value"]}
        for pair in (("email", "citado@example.net"), ("display_name", "Persona citada")):
            location = cited[pair]["provenance"]["sources"][0]["locator"]
            assert message[location["start"]:location["end"]] == pair[1]


def test_confirmed_sender_name_can_be_removed_without_reusing_ocr(draft):
    response = CLIENT.post(CONFIRM + QUERY, json=confirm_payload(
        draft, "email", confirmed_text="From: <corregido@example.org>\nMensaje: Hola."
    ))
    assert response.status_code == 200, response.text
    identity = response.json()["identity"]
    assert identity["email"]["value"] == "corregido@example.org"
    assert identity["display_name"]["availability"] == "not_provided"


def test_whatsapp_identity_has_own_declaration():
    response = CLIENT.post(TEXT + QUERY, json={"source_type": "whatsapp", "message":
        "Remitente: Contacto <+593991234567>\nMensaje: Habla con Persona citada."})
    assert response.status_code == 200, response.text
    identity = response.json()["identity"]
    assert identity["phone"]["value"] == "+593991234567"
    assert identity["display_name"]["value"] == "Contacto"


@pytest.mark.parametrize(("subject_fields", "state", "expected"), [
    ({}, "available", {"https://former.example.org", "https://body.example.org"}),
    ({"subject": ""}, "not_provided", {"https://body.example.org"}),
    ({"subject": "Actualizado https://new.example.org"}, "available",
     {"https://new.example.org", "https://body.example.org"}),
])
def test_confirmed_subject_precedence_at_extractor_and_inspector(draft, monkeypatch, subject_fields, state, expected):
    from backend.app.services import multilayer_analysis_service as layers

    original_extraction = layers.extract_structured_information
    extracted = []

    def observe_extraction(**kwargs):
        result = original_extraction(**kwargs)
        extracted.extend(link["original_url"] for link in result["links"])
        return result

    monkeypatch.setattr(layers, "extract_structured_information", observe_extraction)
    text = "From: nuevo@example.org\nSubject: https://former.example.org\n \thttps://folded.example.org\n\nAsunto: https://body.example.org"
    response = CLIENT.post(CONFIRM + QUERY, json=confirm_payload(draft, "email", confirmed_text=text, **subject_fields))
    assert response.status_code == 200, response.text
    snapshot = response.json()
    assert snapshot["content"]["subject"]["availability"] == state
    assert snapshot["content"]["body"]["value"] == "Asunto: https://body.example.org"
    assert snapshot["content"]["confirmed_text"]["value"] == text
    assert "anterior" in snapshot["content"]["original_text"]["value"]
    assert set(extracted) == {"https://body.example.org"}
    assert {item["original"] for item in snapshot["urls"]["value"]} == expected


def test_v1_ocr_cleared_subject_cannot_supply_signals(draft):
    png = BytesIO()
    Image.new("RGB", (80, 80), "white").save(png, format="PNG")
    loaded = CLIENT.post(IMAGE, files={"image": ("sample.png", png.getvalue(), "image/png")})
    assert loaded.status_code == 200, loaded.text
    response = CLIENT.post(CONFIRM, json={
        "analysis_id": loaded.json()["analysis_id"], "subject": "",
        "confirmed_text": "Subject: https://former.example.org\n\nAsunto: https://body.example.org",
    })
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["structured_extraction"]["general_information"]["subject"] is None
    assert set(link["original_url"] for link in result["structured_extraction"]["links"]) == {
        "https://body.example.org"
    }
    assert [item["original_url"] for item in result["multilayer"]["urls"]["items"]] == ["https://body.example.org"]
    assert "former.example.org" not in result["processed_input"]
    assert "former.example.org" in result["original_text"]


def test_draft_suggestion_is_not_used_when_confirmed_text_omits_subject(draft):
    assert draft["ocr"]["suggested_subject"]["value"] == "anterior"
    response = CLIENT.post(CONFIRM + QUERY, json=confirm_payload(draft, "email"))
    assert response.status_code == 200, response.text
    assert response.json()["content"]["subject"]["reason"] == "not_detected"


def test_openapi_describes_v1_and_normalized_requests_and_responses():
    response = CLIENT.get("/openapi.json")
    assert response.status_code == 200
    spec = response.json()
    schemas = spec["components"]["schemas"]
    operations = spec["paths"]

    def alternatives(schema):
        return {item["$ref"].rsplit("/", 1)[-1] for item in schema["anyOf"]}

    for route, requests, responses in [
        (TEXT, {"TextAnalysisRequest", "NormalizedTextRequest"}, {"AnalysisResponse", "TextSnapshot"}),
        (CONFIRM, {"ImageConfirmationRequest", "NormalizedConfirmationRequest"}, {"AnalysisResponse", "ImageSnapshot"}),
    ]:
        operation = operations[route]["post"]
        assert alternatives(operation["requestBody"]["content"]["application/json"]["schema"]) == requests
        assert alternatives(operation["responses"]["200"]["content"]["application/json"]["schema"]) == responses
    upload = operations[IMAGE]["post"]
    body = upload["requestBody"]["content"]["multipart/form-data"]["schema"]["$ref"].rsplit("/", 1)[-1]
    assert schemas[body]["required"] == ["image"]
    assert alternatives(upload["responses"]["200"]["content"]["application/json"]["schema"]) == {"OcrResponse", "OcrDraft"}
    assert schemas["OcrDraft"]["properties"]["kind"]["const"] == "draft"
    assert schemas["ImageSnapshot"]["properties"]["kind"]["const"] == "snapshot"
    assert set(schemas["NormalizedConfirmationRequest"]["required"]) == {
        "analysis_id", "session_id", "confirmation_id", "expected_content_version", "confirmed_channel", "confirmed_text"
    }
    assert "subject" in schemas["NormalizedConfirmationRequest"]["properties"]
    confirmation = operations[CONFIRM]["post"]
    assert {"404", "409", "422"} <= confirmation["responses"].keys()
    pending = confirmation["responses"]["202"]["content"]["application/json"]["schema"]["$ref"].rsplit("/", 1)[-1]
    assert schemas[pending]["properties"]["kind"]["const"] == "confirmation_pending"
    for route in (TEXT, IMAGE, CONFIRM):
        assert any(param["name"] == "contract" for param in operations[route]["post"]["parameters"])


def test_manual_email_subject_unicode_and_reference_validation():
    response = CLIENT.post(TEXT + QUERY, json={"source_type": "email",
        "message": "\nAsunto: 📩 https://subject.example.org\nMensaje: Hola."})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["content"]["subject"]["value"] == "📩 https://subject.example.org"
    loc = result["urls"]["value"][0]["provenance"]["sources"][0]["locator"]
    literal = result["content"]["original_text"]["value"][loc["start"]:loc["end"]]
    assert literal == "https://subject.example.org"
    loc["end"] = 999
    with pytest.raises(ValidationError, match="fuera del texto"):
        n.TextSnapshot.model_validate(result)


def test_v1_shape_excludes_inapplicable_subject_from_url_inspection():
    request = {"subject": "https://excluded.example.org", "source_type": "general",
               "message": "Visita https://included.example.org"}
    response = CLIENT.post(TEXT, json=request)
    assert response.status_code == 200, response.text
    keys = {"analysis_id", "status", "source_type", "input_type", "model", "ocr", "structured_extraction",
            "multilayer", "warnings", "processing_ms", "original_text", "processed_input", "prediction",
            "indicators", "explanation", "recommendations", "experimental_notice"}
    result = response.json()
    assert result.keys() == keys
    assert isinstance(result["prediction"]["phishing_score"], float)
    assert [item["original_url"] for item in result["multilayer"]["urls"]["items"]] == [
        "https://included.example.org"]
    assert "excluded.example.org" not in response.text
    assert normalize.LEGACY_SUBJECT_WARNING in result["warnings"]


@pytest.mark.parametrize("model_id", ["RF-012", "B3"])
def test_adapter_full_frame_and_unrounded_real_scores(model_id, monkeypatch):
    model_loader = ModelLoader(model_id)
    model = model_loader.get()
    real_predict = model.predict_proba
    monkeypatch.setattr(prediction, "model_loader", model_loader)
    import validation_lib.preprocessing as frozen_preprocessing

    calls = []

    def record_prediction(frame):
        scores = real_predict(frame)
        calls.append((frame.copy(), scores.copy()))
        return scores

    monkeypatch.setattr(model, "predict_proba", record_prediction)
    for payload, subject, body in [
        ({"source_type": "email", "subject": "Aviso", "message": "Mensaje: Revisa https://example.org"}, "Aviso", "Revisa https://example.org"),
        ({"source_type": "email", "subject": "", "message": "Asunto: Anterior\nMensaje: Cuerpo"}, "", "Cuerpo"),
        ({"source_type": "general", "message": "Confirma esta reunión 📩"}, "", "Confirma esta reunión 📩"),
    ]:
        direct = frozen_preprocessing.prepare_model_frame(
            pd.DataFrame([{"evaluation_subject": subject, "evaluation_text": body}]))
        baseline = real_predict(direct)
        response = CLIENT.post(TEXT + QUERY, json=payload)
        assert response.status_code == 200, response.text
        frame, scores = calls[-1]
        assert frame.shape == (1, 8)
        pd.testing.assert_frame_equal(frame, direct, check_dtype=True, check_exact=True)
        index = list(model.classes_).index(1)
        expected = float(baseline[0, index])
        assert scores[0, index] == pytest.approx(expected, abs=1e-12, rel=0)
        result = response.json()["results"]
        assert result["model"]["model_id"] == model_id
        assert result["prediction"]["phishing_score"] == round(expected, 6)
        assert result["prediction"]["threshold"] == 0.5
        assert result["prediction"]["predicted_class"] == int(expected >= 0.5)


def test_canonical_ocr_with_real_cached_weights(monkeypatch):
    from backend import ocr_service

    weights = Path.home() / ".EasyOCR" / "model"
    if not all((weights / name).is_file() for name in ("craft_mlt_25k.pth", "latin_g2.pth")):
        pytest.skip("Los pesos de EasyOCR no están en la caché local.")
    reader = ocr_service.OCR.easyocr.Reader(["es", "en"], gpu=False, download_enabled=False)
    monkeypatch.setattr(ocr_service, "_READER", reader)
    fixtures = Path(__file__).resolve().parents[1] / "ocr-phishing" / "data"
    for filename, media, channel in (
        ("ejcorreo.png", "image/png", "email"), ("ejwpp.jpg", "image/jpeg", "whatsapp"),
    ):
        extracted = CLIENT.post(IMAGE + QUERY, files={
            "image": (filename, (fixtures / filename).read_bytes(), media)
        })
        assert extracted.status_code == 200, extracted.text
        draft = extracted.json()
        assert draft["content"]["original_text"]["value"].strip()
        assert draft["ocr"]["regions"]["value"]
        assert "subject" not in draft["content"]
        subject = {}
        transcript = draft["content"]["original_text"]["value"]
        if channel == "email":
            subject = {"subject": ""}
            transcript = ("From: remitente@example.org\nSubject: https://former.example.org\nMensaje:\n" + transcript)
        payload = confirm_payload(draft, channel, confirmed_text=transcript, **subject)
        confirmed = CLIENT.post(CONFIRM + QUERY, json=payload)
        assert confirmed.status_code == 200, confirmed.text
        snapshot = confirmed.json()
        replay = CLIENT.post(CONFIRM + QUERY, json=payload)
        assert replay.status_code == 200 and replay.json() == snapshot
        assert snapshot["results"]["model"]["model_id"] == "RF-012"
        expected = "not_provided" if channel == "email" else "not_applicable"
        assert snapshot["content"]["subject"]["availability"] == expected
        if channel == "email":
            assert snapshot["content"]["subject"]["reason"] == "cleared"
            assert snapshot["identity"]["email"]["value"] == "remitente@example.org"
            assert all(item["original"] != "https://former.example.org" for item in snapshot["urls"]["value"])
