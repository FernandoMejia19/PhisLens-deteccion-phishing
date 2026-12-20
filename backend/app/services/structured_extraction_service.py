"""Extracción local, determinista y trazable sobre texto OCR ya reconocido."""
from __future__ import annotations

import re
import unicodedata
from typing import Any
from urllib.parse import urlsplit

EMAIL = re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
URL = re.compile(r"(?i)(?<![\w@])(?:https?://|www\.)[^\s<>\]\[)]+")
PHONE = re.compile(r"(?<!\w)(?:\+\d{1,3}[\s.-]*)?(?:\(?\d{2,4}\)?[\s.-]*){2,4}\d{2,4}(?!\w)")
MONEY = re.compile(r"(?i)(?:[$€£]\s?\d[\d.,]*|\d[\d.,]*\s?(?:USD|EUR| dólares?|euros?))")
CODE = re.compile(r"(?i)\b(?:c[oó]digo|codigo|OTP|PIN|clave|token|verificaci[oó]n)\s*[:#-]?\s*([A-Z0-9][A-Z0-9 -]{3,15})\b")
REFERENCE = re.compile(r"(?i)\b(?:referencia|folio|ticket|n[uú]mero de pedido|orden|ID)\s*[:#-]?\s*([A-Z0-9][A-Z0-9-]{3,})\b")
ID_NUMBER = re.compile(r"(?i)\b(?:c[eé]dula|DNI|identificaci[oó]n|RUC|NIT)\s*[:#-]?\s*([A-Z0-9.-]{5,})\b")
DATE = re.compile(r"(?i)\b(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{1,2}\s+de\s+[a-záéíóú]+(?:\s+de\s+\d{4})?)\b")
TIME = re.compile(r"\b(?:[01]?\d|2[0-3])[:.]\d{2}\b")


def unique(values: list[str]) -> list[str]:
    return list(dict.fromkeys(v.strip() for v in values if v and v.strip()))


def normalized_text(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).split())


def _label(text: str, labels: tuple[str, ...]) -> str | None:
    for line in text.splitlines():
        for label in labels:
            match = re.match(rf"(?i)^\s*{re.escape(label)}\s*[:\-]\s*(.+?)\s*$", line)
            if match:
                return match.group(1).strip()
    return None


def _content_type(text: str, document_type: str | None) -> tuple[str, str]:
    lowered = text.casefold()
    if document_type in {"email", "whatsapp"}:
        return document_type, "ocr_classification"
    if any(x in lowered for x in ("asunto:", "subject:", "de:", "para:", "email body", "cuerpo del correo")):
        return "email", "header_labels"
    if any(x in lowered for x in ("whatsapp", "en línea", "en linea", "chats", "últ. vez")):
        return "whatsapp", "messaging_markers"
    return ("sms", "short_message_fallback") if len(text) <= 500 else ("unknown", "no_structural_markers")


def _items(pattern: re.Pattern[str], text: str, group: int = 0) -> list[str]:
    return unique([m.group(group) if m.lastindex and group else m.group(0) for m in pattern.finditer(text)])


def extract_structured_information(*, raw_text: str, document_type: str | None = None,
                                   ocr: dict[str, Any] | None = None,
                                   regions: list[dict[str, Any]] | None = None,
                                   specific: dict[str, Any] | None = None) -> dict[str, Any]:
    """Organiza evidencias visibles; no corrige URLs, correos ni identificadores."""
    text = raw_text or ""
    detected = _content_type(text, document_type)
    content_type = detected[0]
    emails = _items(EMAIL, text)
    phones = _items(PHONE, text)
    urls = _items(URL, text)
    dates = _items(DATE, text)
    times = _items(TIME, text)
    sender_label = _label(text, ("From", "De", "Remitente"))
    recipient_label = _label(text, ("To", "Para", "Destinatario"))
    subject = _label(text, ("Subject", "Asunto"))
    sender_email = EMAIL.search(sender_label or "")
    sender_name = EMAIL.sub("", sender_label or "").strip(" <>-") or None
    body_match = re.search(r"(?is)(?:email body|cuerpo del correo|mensaje)\s*:?\s*(.+)", text)
    body = body_match.group(1).strip() if body_match else None
    greetings = re.findall(r"(?im)^\s*((?:hola|buen(?:os|as)|estimad[oa]|dear)\b[^\n]*)", text)
    closings = re.findall(r"(?im)^\s*((?:saludos|atentamente|gracias|cordialmente)[^\n]*)", text)
    warnings = re.findall(r"(?im)^([^\n]*(?:bloquead|suspend|urgente|amenaza|advertencia|venc|inmediat)[^\n]*)", text)
    actions = re.findall(r"(?im)^([^\n]*(?:verifica|confirma|ingresa|haz clic|env[ií]a|paga|transfiere|actualiza)[^\n]*)", text)
    signatures = re.findall(r"(?im)^\s*(?:Atentamente,?|Saludos,?)\s*\n?([^\n]+)", text)
    people = []
    if sender_name and not re.search(r"(?i)(soporte|no-reply|noreply|servicio|banco|ministerio)", sender_name):
        people.append(sender_name)
    institutions = [x for x in re.findall(r"(?i)\b(?:Ministerio de [A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑ-]+|Banco [A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑ-]+|[A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑ-]+ (?:S\.A\.|Inc\.|Bank))\b", text)]
    unavailable = []
    general = {
        "content_type": content_type,
        "classification_method": detected[1],
        "sender_name": sender_name,
        "sender_email": sender_email.group(0) if sender_email else None,
        "recipient": recipient_label,
        "recipient_emails": _items(EMAIL, recipient_label or ""),
        "subject": subject,
        "date": dates[0] if dates else None,
        "time": times[0] if times else None,
    }
    identified = {
        "people": unique(people), "institutions": unique(institutions),
        "phone_numbers": phones, "email_addresses": emails,
        "identification_numbers": _items(ID_NUMBER, text, 1),
        "monetary_amounts": _items(MONEY, text), "verification_codes": _items(CODE, text, 1),
        "reference_numbers": _items(REFERENCE, text, 1), "other": [],
    }
    message = {
        "greeting": greetings[0] if greetings else None,
        "body": body or (text if content_type in {"sms", "unknown"} else None),
        "requested_actions": unique(actions), "warnings": unique(warnings),
        "closing": closings[0] if closings else None,
        "signature": signatures[0] if signatures else None,
    }
    links = [{"original_url": u, "domain": (urlsplit(u if not u.lower().startswith("www.") else "https://" + u).hostname or "")} for u in urls]
    attachments = []
    for match in re.finditer(r"(?i)(?:adjunto|archivo|documento)\s*[:]?\s*([\w ._-]+\.(?:pdf|docx?|xlsx?|zip|jpg|png))", text):
        attachments.append({"filename": match.group(1).strip()})
    for field, value in general.items():
        if field in {"classification_method", "content_type"}:
            continue
        if value is None:
            unavailable.append(field)
    if message["body"] is None:
        unavailable.append("message.body")
    evidence = [{"field": "links", "source_text": u, "method": "url_regex", "ocr_confidence": ocr.get("mean_confidence") if ocr else None} for u in urls]
    return {
        "schema_version": "1.0", "extraction_status": "completed" if text else "no_text",
        "content_type": content_type, "normalized_text": normalized_text(text),
        "general_information": general, "identified_data": identified, "message": message,
        "links": links, "attachments": attachments, "unavailable_fields": unique(unavailable),
        "evidence": evidence, "traceability": {"ocr_region_count": len(regions or []), "ocr_mean_confidence": (ocr or {}).get("mean_confidence"), "source": "local_rules_and_regex"},
        "specific_ocr_extraction": specific or {},
    }
