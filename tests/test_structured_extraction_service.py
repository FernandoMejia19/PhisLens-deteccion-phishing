from backend.app.services.structured_extraction_service import extract_structured_information


def test_email_contract_preserves_urls_and_marks_missing_fields():
    text = "Asunto: Actualiza tu cuenta\nDe: Soporte <no-reply@example.com>\nPara: persona@example.org\nCuerpo del correo:\nVerifica en https://example.com/a?x=1. Código: 847201"
    result = extract_structured_information(raw_text=text, document_type="email", ocr={"mean_confidence": .91})
    assert result["content_type"] == "email"
    assert result["general_information"]["sender_email"] == "no-reply@example.com"
    assert result["general_information"]["recipient_emails"] == ["persona@example.org"]
    assert result["links"] == [{"original_url": "https://example.com/a?x=1.", "domain": "example.com"}]
    assert "date" in result["unavailable_fields"]
    assert result["traceability"]["source"] == "local_rules_and_regex"


def test_sms_with_phone_code_and_money_has_no_invented_sender():
    result = extract_structured_information(raw_text="Código OTP: 482911. Paga $25,00 al +593 99 123 4567.", document_type="sms")
    assert result["content_type"] == "sms"
    assert result["general_information"]["sender_name"] is None
    assert result["identified_data"]["verification_codes"] == ["482911"]
    assert result["identified_data"]["monetary_amounts"] == ["$25,00"]
    assert result["identified_data"]["phone_numbers"]


def test_unknown_text_is_not_called_email_because_of_an_email_address():
    result = extract_structured_information(raw_text="Escribe a persona@example.com para coordinar.", document_type="unknown")
    assert result["content_type"] == "sms"
    assert result["general_information"]["sender_email"] is None


def test_empty_text_reports_no_text_and_unavailable_fields():
    result = extract_structured_information(raw_text="", document_type="unknown")
    assert result["extraction_status"] == "no_text"
    assert result["unavailable_fields"]
