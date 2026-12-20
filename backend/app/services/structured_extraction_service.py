"""Extracción conservadora y trazable sobre texto OCR ya reconocido."""
from __future__ import annotations

import re
import unicodedata
from typing import Any
from urllib.parse import urlsplit

EMAIL = re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
URL = re.compile(r"(?i)(?<![\w@])(?:https?\s*:\s*/\s*/\s*|www\s*\.)[^\s<>]+")
PHONE = re.compile(r"(?<!\w)(?:\+\s*\d{1,3}[\s.-]*)?(?:\(?\d{2,4}\)?[\s.-]*){2,4}\d{2,4}(?!\w)")
DATE = re.compile(r"(?i)\b(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{1,2}\s+de\s+[a-záéíóú]+(?:\s+de\s+\d{4})?)\b")
TIME = re.compile(r"(?<!\d)(?:[01]?\d|2[0-3])[:.]([0-5]\d)(?!\d)")
CODE = re.compile(r"(?i)\b(?:c[oó]digo|OTP|PIN|token|verificaci[oó]n)\s*[:#-]?\s*([A-Z0-9][A-Z0-9-]{3,15})\b")
REFERENCE = re.compile(r"(?i)\b(?:referencia|folio|ticket|n[uú]mero de pedido|orden|ID)\s*[:#-]?\s*([A-Z0-9][A-Z0-9-]{3,})\b")
ID_NUMBER = re.compile(r"(?i)\b(?:c[eé]dula|DNI|identificaci[oó]n|RUC|NIT)\s*[:#-]?\s*([A-Z0-9.-]{5,})\b")
LABEL = re.compile(r"(?i)^\s*(from|de|remitente|to|para|destinatario|subject|asunto|correo|email|date|fecha|sent on|enviado el)\s*:\s*(.*?)\s*$")
TRAILING_URL_PUNCT = ".,;:!?)]}>\"'”’"


def _unique(values: list[str]) -> list[str]:
    return list(dict.fromkeys(v.strip() for v in values if v and v.strip()))


def _email_candidates(text: str) -> list[str]:
    return _unique(EMAIL.findall(text))


def _urls(text: str) -> list[dict[str, Any]]:
    """Only repair OCR whitespace around URL punctuation; never guess missing characters."""
    urls: list[dict[str, Any]] = []
    for match in URL.finditer(text):
        original = match.group(0).rstrip(TRAILING_URL_PUNCT)
        if not original:
            continue
        normalized = re.sub(r"\s*:\s*", ":", original)
        normalized = re.sub(r"(?i)^https?\s*:\s*/\s*/\s*", lambda m: re.sub(r"\s+", "", m.group(0)), normalized)
        normalized = re.sub(r"\s*([./?&#=])\s*", r"\1", normalized)
        normalized = re.sub(r"(?i)^www\s*\.", "www.", normalized)
        if re.search(r"\s", normalized):
            normalized_value = None
        else:
            normalized_value = normalized
        candidate = normalized_value or original
        parsed = urlsplit(candidate if not candidate.lower().startswith("www.") else "https://" + candidate)
        urls.append({"original_url": original, "normalized_url": normalized_value,
                     "domain": parsed.hostname or None, "source_text": match.group(0),
                     "confidence": None, "status": "identified" if normalized_value else "ambiguous"})
    return urls


def _find_label(lines: list[str], names: set[str]) -> tuple[str | None, int | None]:
    for i, line in enumerate(lines):
        m = LABEL.match(line)
        if m and m.group(1).casefold() in names and m.group(2):
            return m.group(2).strip(), i
    return None, None


def _region_records(regions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    records = []
    for region in regions:
        try:
            records.append({"text": str(region["text"]).strip(), "confidence": float(region.get("confidence")),
                            "x_min": float(region.get("x_min", 0)), "x_max": float(region.get("x_max", 0)),
                            "y_min": float(region.get("y_min", 0)), "y_max": float(region.get("y_max", 0))})
        except (TypeError, ValueError, KeyError):
            continue
    return sorted(records, key=lambda r: ((r["y_min"] + r["y_max"]) / 2, r["x_min"]))


def _whatsapp_messages(records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], bool]:
    messages: list[dict[str, Any]] = []
    uncertain = False
    for region in records:
        text = region["text"]
        if re.fullmatch(r"\s*(?:\d{1,2}[:.]\d{2}\s*(?:a\.?m\.?|p\.?m\.?)?|[✓✔]{1,2})\s*", text, re.I):
            if messages and TIME.search(text):
                messages[-1]["time"] = TIME.search(text).group(0).replace(".", ":")
            continue
        time_match = TIME.search(text)
        body = TIME.sub("", text).strip(" ·:.-")
        if not body:
            continue
        xmid = (region["x_min"] + region["x_max"]) / 2
        width = max([r["x_max"] for r in records] or [1])
        # Bubble side is only inferred from geometry; report uncertainty for near-center regions.
        side = "outgoing" if xmid > width * .56 else "incoming" if xmid < width * .44 else "unknown"
        uncertain = uncertain or side == "unknown" or region["confidence"] < .55
        messages.append({"text": body, "time": time_match.group(0).replace(".", ":") if time_match else None,
                         "direction": side, "ocr_confidence": region["confidence"],
                         "source_region": {k: region[k] for k in ("x_min", "x_max", "y_min", "y_max")},
                         "urls": _urls(body), "emails": _email_candidates(body)})
    return messages, uncertain


def extract_structured_information(*, raw_text: str, document_type: str | None = None,
                                   ocr: dict[str, Any] | None = None,
                                   regions: list[dict[str, Any]] | None = None,
                                   specific: dict[str, Any] | None = None) -> dict[str, Any]:
    text = raw_text or ""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    record_regions = _region_records(regions or [])
    content_type = document_type if document_type in {"email", "whatsapp"} else (
        "email" if any(LABEL.match(line) and LABEL.match(line).group(1).casefold() in {"de", "from", "asunto", "subject"} for line in lines)
        else "whatsapp" if re.search(r"(?i)whatsapp|en línea|en linea|chats|últ\. vez", text)
        else "sms" if len(text) <= 500 else "unknown")
    sender_line, _ = _find_label(lines, {"from", "de", "remitente"})
    email_line, email_idx = _find_label(lines, {"correo", "email"})
    recipient, _ = _find_label(lines, {"to", "para", "destinatario"})
    subject, subject_idx = _find_label(lines, {"subject", "asunto"})
    # Join visually adjacent subject continuation regions/lines until another labeled header.
    if subject_idx is not None:
        continuation = []
        for line in lines[subject_idx + 1:]:
            if LABEL.match(line) or re.match(r"(?i)^(mensaje|cuerpo del correo)\s*:", line):
                break
            if re.search(r"(?i)^(suspendida|bloqueada|deshabilitada)\s*$", line):
                continuation.append(line)
            else:
                break
        if continuation:
            subject = " ".join([subject, *continuation])
    sender_email = (_email_candidates(sender_line or "") or _email_candidates(email_line or ""))
    sender_name = EMAIL.sub("", sender_line or "").strip(" <>-") or None
    all_emails = _email_candidates(text)
    recipient_emails = _email_candidates(recipient or "")
    sender_emails = sender_email
    body_start = next((i for i, line in enumerate(lines) if re.match(r"(?i)^(mensaje|cuerpo del correo|email body)\s*:?", line)), None)
    body = "\n".join(lines[body_start + 1:]) if body_start is not None else None
    if content_type == "whatsapp":
        body = None
    urls = _urls(text)
    # Only classify phone candidates that parse as possible Ecuadorian/international numbers.
    phones: list[str] = []
    for candidate in PHONE.findall(text):
        digits = re.sub(r"\D", "", candidate)
        if 7 <= len(digits) <= 15 and not DATE.fullmatch(candidate) and not TIME.fullmatch(candidate):
            context = text[max(0, text.find(candidate) - 35):text.find(candidate) + len(candidate) + 35]
            if re.search(r"(?i)tel[eé]fono|celular|whatsapp|llamar|\+\d", context):
                phones.append(candidate)
    codes = _unique([m.group(1) for m in CODE.finditer(text)])
    references = _unique([m.group(1) for m in REFERENCE.finditer(text)])
    ids = _unique([m.group(1) for m in ID_NUMBER.finditer(text)])
    dates = DATE.findall(text)
    times = [m.group(0).replace(".", ":") for m in TIME.finditer(text)]
    messages, order_uncertain = _whatsapp_messages(record_regions) if content_type == "whatsapp" else ([], False)
    extracted = {
        "general_information": {"content_type": content_type, "classification_method": "document_type" if document_type in {"email", "whatsapp"} else "local_rules",
            "sender_name": sender_name, "sender_email": sender_emails[0] if sender_emails else None,
            "recipient": recipient, "recipient_emails": recipient_emails, "subject": subject,
            "date": dates[0] if dates else None, "time": times[0] if times and content_type != "whatsapp" else None},
        "identified_data": {"people": [], "institutions": [], "phone_numbers": _unique(phones),
            "email_addresses": all_emails, "identification_numbers": ids, "monetary_amounts": [],
            "verification_codes": codes, "reference_numbers": references, "other": []},
        "message": {"greeting": None, "body": body,
            "requested_actions": _unique(re.findall(r"(?im)^([^\n]*(?:verifica|confirma|ingresa|haz clic|env[ií]a|paga|transfiere|actualiza)[^\n]*)", text)),
            "warnings": _unique(re.findall(r"(?im)^([^\n]*(?:bloquead|suspend|urgente|amenaza|advertencia|venc|inmediat)[^\n]*)", text)),
            "closing": None, "signature": None},
        "links": urls,
        "attachments": [],
        "whatsapp": {"messages": messages, "order_uncertain": order_uncertain} if content_type == "whatsapp" else None,
        "unavailable_fields": [],
        "evidence": [{"field": "links", "source_text": item["source_text"], "value": item["original_url"],
                      "normalized_value": item["normalized_url"], "method": "url_regex_ocr_whitespace_repair",
                      "ocr_confidence": None} for item in urls],
        "traceability": {"ocr_region_count": len(record_regions), "ocr_mean_confidence": (ocr or {}).get("mean_confidence"),
                         "source": "local_rules_and_regex"},
    }
    gen = extracted["general_information"]
    for field in ("sender_name", "sender_email", "recipient", "subject", "date", "time"):
        if gen[field] is None:
            extracted["unavailable_fields"].append(field)
    if content_type != "whatsapp" and body is None:
        extracted["unavailable_fields"].append("message.body")
    if content_type == "whatsapp" and order_uncertain:
        extracted["unavailable_fields"].append("whatsapp.order_uncertain")
    extracted["extraction_status"] = "completed" if text else "no_text"
    extracted["schema_version"] = "1.1"
    extracted["normalized_text"] = " ".join(unicodedata.normalize("NFKC", text).split())
    extracted["content_type"] = content_type
    extracted["specific_ocr_extraction"] = specific or {}
    return extracted
