from backend.app.services import multilayer_analysis_service as service
import pytest


def _prediction(subject, message, source_type):
    return {
        "analysis_id": "test-id", "source_type": source_type, "input_type": "text",
        "model": {"model_id": "RF-012"}, "ocr": {"status": "not_applicable"},
        "structured_extraction": {}, "warnings": [], "processing_ms": 1.0,
        "original_text": message, "processed_input": f"{subject}\n{message}".strip(),
        "prediction": {"label": "no_phishing_indications", "predicted_class": 0,
                       "phishing_score": .1, "legitimate_score": .9, "threshold": .5,
                       "score_notice": "No calibrada."},
        "indicators": [], "explanation": "Sin indicadores.", "recommendations": [],
        "experimental_notice": "Experimental.",
    }


def test_email_sends_only_subject_and_body_to_rf012(monkeypatch):
    calls = []
    monkeypatch.setattr(service, "analyze_text", lambda s, m, t: (calls.append((s, m, t)) or _prediction(s, m, t)))
    text = "De: Soporte\nCorreo: avisos@ejemplo.ec\nAsunto: Revisión\nMensaje:\nEscribe a otra@ejemplo.ec"
    result = service.analyze_multilayer("", text, "email")
    assert calls == [("Revisión", "Escribe a otra@ejemplo.ec", "email")]
    assert result["multilayer"]["sender"]["email"] == "avisos@ejemplo.ec"
    assert result["multilayer"]["sender"]["domain"] == "ejemplo.ec"


def test_email_without_subject_and_mentioned_email_does_not_invent_sender(monkeypatch):
    calls = []
    monkeypatch.setattr(service, "analyze_text", lambda s, m, t: (calls.append((s, m, t)) or _prediction(s, m, t)))
    text = "Mensaje:\nContacta a persona@ejemplo.ec"
    result = service.analyze_multilayer("", text, "email")
    assert calls == [("", "Contacta a persona@ejemplo.ec", "email")]
    assert result["multilayer"]["sender"]["email"] is None
    assert result["multilayer"]["sender"]["status"] == "partial"


def test_whatsapp_sends_only_message_content(monkeypatch):
    calls = []
    structured = {"specific_ocr_extraction": {"whatsapp": {"phone_e164": "+593991234567"}},
                  "links": [], "evidence": [], "unavailable_fields": []}
    monkeypatch.setattr(service, "analyze_text", lambda s, m, t: (calls.append((s, m, t)) or _prediction(s, m, t)))
    result = service.analyze_multilayer("", "Hola, confirma el pedido.", "whatsapp", structured=structured)
    assert calls == [("", "Hola, confirma el pedido.", "whatsapp")]
    assert result["multilayer"]["sender"]["phone"] == "+593991234567"


def test_urls_are_preserved_and_external_check_is_not_claimed(monkeypatch):
    monkeypatch.setattr(service, "analyze_text", lambda s, m, t: _prediction(s, m, t))
    structured = {"links": [{"original_url": "https://x.example/a", "domain": "x.example"}],
                  "evidence": [], "unavailable_fields": []}
    result = service.analyze_multilayer("", "Ve https://x.example/a", "sms", structured=structured)
    assert result["multilayer"]["urls"]["status"] == "partial"
    assert result["multilayer"]["urls"]["items"][0]["reputation"] == "not_queried"
    assert result["multilayer"]["urls"]["items"][0]["original_url"] == "https://x.example/a"


@pytest.mark.parametrize('text,number', [('Remitente: +593991234567\nMensaje: Hola', '+593991234567'),
    ('Mensaje:\nLlama a +593991234567', None), ('Remitente: 0991234567\nMensaje: Hola', '0991234567')])
def test_phone_header_not_body(text, number):
    assert service._sender_layer({}, 'whatsapp', text)['phone'] == number


def test_chat_list_candidates_are_preserved():
    structured = {'specific_ocr_extraction': {'whatsapp': {'chats': [
        {'phone_raw': '+593991234567'}, {'phone_raw': '+14155552671'}]}}}
    result = service._sender_layer(structured, 'whatsapp')
    assert result['phone'] is None
    assert result['candidates'][0]['country_name'] == 'Ecuador'
    assert len(result['candidates']) == 2


def test_labeled_body_email_is_not_sender():
    structured = {'general_information': {'sender_email': 'body@example.com'}}
    result = service._sender_layer(structured, 'email', 'Mensaje:\nCorreo: body@example.com')
    assert result['email'] is None


def test_sender_survives_response_schema(monkeypatch):
    from backend.app.schemas.analysis import AnalysisResponse
    monkeypatch.setenv('PHISLENS_DNS_ENABLED', 'false')
    monkeypatch.setattr(service, 'analyze_text', _prediction)
    result = service.analyze_multilayer('', 'De: a@example.com\nMensaje: https://example.com', 'email')
    parsed = AnalysisResponse.model_validate(result).model_dump()
    assert parsed['multilayer']['sender']['domain'] == 'example.com'
    assert parsed['multilayer']['rf012']['prediction'] == parsed['prediction']
    assert len(parsed['multilayer']['urls']['items']) == 1


def test_ocr_list_numeric_identifier_does_not_hide_international_phone():
    structured = {'specific_ocr_extraction': {'whatsapp': {'chats': [
        {'phone_raw': '+593 96 309 8289'}, {'phone_raw': '0104973789001'}]}}}
    result = service._sender_layer(structured, 'whatsapp')
    assert result['phone'] == '+593 96 309 8289'
    assert result['country_name'] == 'Ecuador'
    assert result['unverified_numeric_values'] == ['0104973789001']


def test_malformed_ocr_address_is_preserved_not_repaired(monkeypatch):
    monkeypatch.setenv('PHISLENS_DNS_ENABLED', 'false')
    result = service._sender_layer({}, 'email', 'Correo: alertas@example com\nMensaje: Hola')
    assert result['email'] == 'alertas@example com'
    assert result['format_valid'] is False


@pytest.mark.parametrize('text,expected', [('De:   \nMensaje: Hola', None),
    ('De: Soporte <a@example.com>\nMensaje: Hola', 'a@example.com'),
    ('De: Soporte a@example.com\nMensaje: Hola', 'a@example.com')])
def test_empty_and_named_sender_headers(monkeypatch, text, expected):
    monkeypatch.setenv('PHISLENS_DNS_ENABLED', 'false')
    assert service._sender_layer({}, 'email', text)['email'] == expected
