from backend.app.services.structured_extraction_service import extract_structured_information


def test_email_contract_preserves_urls_and_marks_missing_fields():
    text = "Asunto: Actualiza tu cuenta\nDe: Soporte <no-reply@example.com>\nPara: persona@example.org\nCuerpo del correo:\nVerifica en https://example.com/a?x=1. Código: 847201"
    result = extract_structured_information(raw_text=text, document_type="email", ocr={"mean_confidence": .91})
    assert result["content_type"] == "email"
    assert result["general_information"]["sender_email"] == "no-reply@example.com"
    assert result["general_information"]["recipient_emails"] == ["persona@example.org"]
    assert result["links"][0]["original_url"] == "https://example.com/a?x=1"
    assert result["links"][0]["normalized_url"] == "https://example.com/a?x=1"
    assert result["links"][0]["domain"] == "example.com"
    assert "date" in result["unavailable_fields"]
    assert result["traceability"]["source"] == "local_rules_and_regex"


def test_sms_with_phone_code_and_money_has_no_invented_sender():
    result = extract_structured_information(raw_text="Código OTP: 482911. Paga $25,00 al +593 99 123 4567.", document_type="sms")
    assert result["content_type"] == "sms"
    assert result["general_information"]["sender_name"] is None
    assert result["identified_data"]["verification_codes"] == ["482911"]
    assert result["identified_data"]["monetary_amounts"] == []
    assert result["identified_data"]["phone_numbers"]


def test_url_repair_only_removes_ocr_whitespace_and_preserves_source():
    result = extract_structured_information(
        raw_text="Abra https: //portal.ejemplo.edu.ec/ruta?id=3&ref=a-b, luego cierre.",
        document_type="email",
    )
    link = result["links"][0]
    assert link["original_url"] == "https: //portal.ejemplo.edu.ec/ruta?id=3&ref=a-b"
    assert link["normalized_url"] == "https://portal.ejemplo.edu.ec/ruta?id=3&ref=a-b"
    assert link["domain"] == "portal.ejemplo.edu.ec"
    assert result["evidence"][0]["source_text"] == link["original_url"]


def test_multiple_urls_keep_subdomains_and_mark_ambiguous_spacing():
    result = extract_structured_information(
        raw_text="Visita https://login.ejemplo.com/a?x=1 y www.otro-ejemplo.net/revision ahora.",
        document_type="email",
    )
    assert [link["domain"] for link in result["links"]] == ["login.ejemplo.com", "otro-ejemplo.net"]
    assert result["links"][0]["normalized_url"] == "https://login.ejemplo.com/a?x=1"
    assert result["links"][1]["normalized_url"] == "www.otro-ejemplo.net/revision"


def test_sender_email_is_not_taken_from_body_and_subject_continuation_is_joined():
    text = (
        "De: Soporte Académico\nCorreo: avisos@universidad.edu.ec\n"
        "Para: alumno@correo.ec\nAsunto: URGENTE: cuenta\nsuspendida\n"
        "Mensaje:\nEscribe a otra.persona@ejemplo.com para consultar."
    )
    result = extract_structured_information(raw_text=text, document_type="email")
    general = result["general_information"]
    assert general["sender_name"] == "Soporte Académico"
    assert general["sender_email"] == "avisos@universidad.edu.ec"
    assert general["recipient_emails"] == ["alumno@correo.ec"]
    assert general["subject"] == "URGENTE: cuenta suspendida"
    assert "otra.persona@ejemplo.com" in result["identified_data"]["email_addresses"]


def test_ambiguous_sender_and_unlabeled_body_are_not_invented():
    result = extract_structured_information(
        raw_text="Mensaje reenviado de soporte@ejemplo.com; escriba a ayuda@ejemplo.com.",
        document_type="email",
    )
    assert result["general_information"]["sender_name"] is None
    assert result["general_information"]["sender_email"] is None
    assert result["general_information"]["recipient"] is None


def test_phone_requires_phone_context_and_code_requires_explicit_label():
    result = extract_structured_information(
        raw_text="Pedido 0104973789001; fecha 16/11/2026; total 50; código OTP: 482911.",
        document_type="whatsapp",
    )
    assert result["identified_data"]["phone_numbers"] == []
    assert result["identified_data"]["verification_codes"] == ["482911"]
    assert result["identified_data"]["reference_numbers"] == []
    assert result["identified_data"]["identification_numbers"] == []


def test_whatsapp_messages_sort_by_coordinates_and_preserve_uncertainty():
    regions = [
        {"text": "10.35 a. m.", "confidence": .8, "x_min": 700, "x_max": 760, "y_min": 200, "y_max": 220},
        {"text": "Respuesta de salida", "confidence": .9, "x_min": 500, "x_max": 760, "y_min": 200, "y_max": 240},
        {"text": "Consulta entrante", "confidence": .9, "x_min": 40, "x_max": 300, "y_min": 140, "y_max": 180},
        {"text": "Centro ambiguo", "confidence": .4, "x_min": 280, "x_max": 500, "y_min": 260, "y_max": 300},
    ]
    result = extract_structured_information(
        raw_text="Consulta entrante\nRespuesta de salida\nCentro ambiguo",
        document_type="whatsapp", regions=regions, ocr={"mean_confidence": .75},
    )
    messages = result["whatsapp"]["messages"]
    assert [message["text"] for message in messages] == ["Consulta entrante", "Respuesta de salida", "Centro ambiguo"]
    assert messages[0]["direction"] == "incoming"
    assert messages[1]["direction"] == "outgoing"
    assert messages[1]["time"] == "10:35"
    assert messages[2]["direction"] == "unknown"
    assert result["whatsapp"]["order_uncertain"] is True


def test_unknown_text_is_not_called_email_because_of_an_email_address():
    result = extract_structured_information(raw_text="Escribe a persona@example.com para coordinar.", document_type="unknown")
    assert result["content_type"] == "sms"
    assert result["general_information"]["sender_email"] is None


def test_empty_text_reports_no_text_and_unavailable_fields():
    result = extract_structured_information(raw_text="", document_type="unknown")
    assert result["extraction_status"] == "no_text"
    assert result["unavailable_fields"]
