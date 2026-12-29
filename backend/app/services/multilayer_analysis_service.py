"""Orquesta extracción disponible y RF-012 sin mezclar metadatos con el texto del modelo."""
from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any
from urllib.parse import urlsplit

from backend.app.services.prediction_service import analyze_text
from backend.app.services.structured_extraction_service import extract_structured_information
from backend.app.services.sender_checks import email_checks, phone_checks
from backend.app.services.url_reputation_service import inspect_text


def _content_parts(subject: str, message: str, source_type: str) -> tuple[str, str, str]:
    if source_type == "email":
        if not subject:
            match = re.search(r"(?im)^\s*(?:asunto|subject)\s*:\s*(.+)$", message)
            subject = match.group(1).strip() if match else ""
        body_match = re.search(r"(?is)(?:^|\n)\s*(?:mensaje|cuerpo(?: del correo)?|email body)\s*:\s*(.*)$", message)
        body = body_match.group(1).strip() if body_match else message.strip()
        return subject, body, "\n".join(part for part in (subject, body) if part)
    return "", message.strip(), message.strip()


EMAIL_HEADER = re.compile(
    r"(?i)[ \t]*(de|from|remitente|correo|email|para|to|destinatario|asunto|subject|"
    r"fecha|date|sent on|enviado el|cc|bcc|reply-to)[ \t]*:[ \t]*([^\r\n]*)"
)
SENDER_LABELS = {"de", "from", "remitente", "correo", "email"}
CONTACT_EMAIL = re.compile(r"[\w.!#$%&'*+/=?^\x60{|}~-]+@[\w-]+(?:\.[\w-]+)+")
NAMED_MAILBOX = re.compile(r'(?P<name>[^<>,;@]+?)[ \t]*<(?P<address>[^<>@]+@[^<>@]+)>')
BARE_MAILBOX = re.compile(r'(?:(?P<name>[^<>,;@]+?)[ \t]+)?(?P<address>[^<>\s@]+@[^<>\s@]+)')


@dataclass
class HeaderField:
    label: str
    value: str
    start: int
    value_start: int
    end: int


def email_header(text: str) -> list[HeaderField]:
    """Read only the initial header block, keeping offsets in the supplied text."""
    fields = []
    offset = 0
    for line in text.splitlines(keepends=True):
        literal = line.rstrip("\r\n")
        match = EMAIL_HEADER.fullmatch(literal)
        if match:
            fields.append(HeaderField(match[1].lower(), match[2], offset, offset + match.start(2), offset + len(line)))
        elif fields and fields[-1].label in {"subject", "asunto"} and literal[:1] in {" ", "\t"} and literal.strip():
            fields[-1].end = offset + len(line)
        elif fields or literal.strip():
            break
        offset += len(line)
    return fields


def _email_sender(structured, message):
    fields = [field for field in email_header(message) if field.label in SENDER_LABELS]
    declarations = []
    for field in fields:
        value = field.value.rstrip()
        match = NAMED_MAILBOX.fullmatch(value) or BARE_MAILBOX.fullmatch(value)
        if match:
            address = match["address"]
            name = match["name"]
            address_span = tuple(field.value_start + p for p in match.span("address"))
            name_span = tuple(field.value_start + p for p in match.span("name")) if name else None
            declarations.append((address, name, address_span, name_span))
        elif value and '@' in value.split()[0] and value.count('@') == 1 and not any(c in value for c in "<>,;"):
            # Preserve a malformed bare OCR address as declared, without repairing it.
            declarations.append((value, None, (field.value_start, field.value_start + len(value)), None))
        else:
            for token in CONTACT_EMAIL.finditer(value):
                declarations.append((token[0], None, tuple(field.value_start + p for p in token.span()), None))

    addresses = {item[0].casefold() for item in declarations}
    if len(addresses) > 1:
        return {**email_checks(None), "kind": "email", "display_name": None, "attribution": "ambiguous",
                "email_candidates": [{"value": item[0], "span": item[2]} for item in declarations]}
    if declarations:
        address, _, address_span, _ = declarations[0]
        names = {item[1] for item in declarations if item[1]}
        named = next((item for item in declarations if item[1]), None) if len(names) == 1 else None
        return {**email_checks(address), "kind": "email", "display_name": named[1] if named else None,
                "email_span": named[2] if named else address_span, "name_span": named[3] if named else None,
                "name_attribution": "ambiguous" if len(names) > 1 else "header"}
    # Only the structured OCR parser's own paired declaration can serve as a fallback.
    specific = (structured.get("specific_ocr_extraction") or {}).get("email", {}).get("sender", {})
    address = specific.get("email") if not fields and not specific.get("inferred") else None
    return {**email_checks(address), "kind": "email",
            "display_name": specific.get("display_name") if address else None}


def _sender_layer(structured: dict[str, Any], source_type: str, message: str = '') -> dict[str, Any]:
    if source_type == 'email':
        return _email_sender(structured, message)
    if source_type not in ('whatsapp', 'sms'):
        return {'status': 'not_applicable', 'identity_or_reputation': 'unknown'}
    whatsapp_data = (structured.get('specific_ocr_extraction') or {}).get('whatsapp') or {}
    number = whatsapp_data.get('phone_raw') or whatsapp_data.get('phone_e164')
    provenance = 'ocr_header' if number else None
    display_name = whatsapp_data.get("chat_name") if provenance and source_type == "whatsapp" else None
    candidates = []
    unverified = []
    if not number:
        for chat in whatsapp_data.get('chats', []):
            value = chat.get('phone_raw') or chat.get('phone_e164')
            if value and not str(value).strip().startswith('+'):
                unverified.append(value)
            elif value and value not in candidates:
                candidates.append(value)
        if candidates:
            provenance = 'chat_list'
        else:
            # Explicit header only; never attribute a number mentioned in a body.
            header = re.split(r'(?im)^\s*(?:mensaje|cuerpo)\s*:', message, maxsplit=1)[0]
            if source_type == "whatsapp":
                paired = re.match(r'(?i)\s*(?:remitente|de|from)[ \t]*:[ \t]*([^<>\r\n]+?)[ \t]*<(\+?[\d ()-]+)>[ \t]*(?:\r?\n|$)', header)
                if paired:
                    display_name = paired[1].strip()
                    candidates = [paired[2].strip()]
                    provenance = "labeled_header"
            if not candidates:
                match = re.search(r'(?im)^\s*(?:remitente|de|from|número|numero|teléfono|telefono)\s*:\s*(\+?[\d ()-]+)\s*$', header)
                if match:
                    candidates = [match.group(1).strip()]
                    provenance = 'labeled_header'
        if len(candidates) == 1:
            number = candidates[0]
    result = {**phone_checks(number), 'kind': source_type, 'source': provenance}
    if display_name:
        result["display_name"] = display_name
    if unverified:
        result['unverified_numeric_values'] = unverified
        result['warnings'].append('La lista OCR contiene valores numéricos sin prefijo ni atribución fiable. No se consideran teléfonos del remitente: ' + ', '.join(unverified))
    if provenance == 'chat_list':
        result['warnings'].append('Número de una lista de chats; no confirma quién envió el contenido analizado.')
    if len(candidates) > 1:
        result['candidates'] = [phone_checks(value) for value in candidates]
        result['warnings'].append('Hay varios números: no se puede atribuir un remitente único.')
    return result


def _links_layer(structured: dict[str, Any]) -> dict[str, Any]:
    links = []
    for item in structured.get("links", []):
        original = item.get("original_url") if isinstance(item, dict) else str(item)
        domain = item.get("domain") if isinstance(item, dict) else None
        if not domain:
            try:
                domain = urlsplit(original if "://" in original else "https://" + original).hostname
            except ValueError:
                domain = None
        links.append({"original_url": original, "domain": domain, "reputation": "unavailable",
                      "status": "unavailable", "reason": "No se configuró un proveedor externo."})
    return {"status": "not_applicable" if not links else "unavailable", "items": links}


def analyze_multilayer(subject: str, message: str, source_type: str,
                       *, structured: dict[str, Any] | None = None,
                       ocr: dict[str, Any] | None = None) -> dict[str, Any]:
    subject_for_model, body, model_text = _content_parts(subject, message, source_type)
    return analyze_effective(subject_for_model or None, body or model_text, source_type,
                             message=message, structured=structured)


def predictor_inputs(subject: str | None, body: str) -> tuple[str, str]:
    """Adapt an effective subject and body to the frozen predictor signature."""
    return subject or "", body


def analyze_effective(subject: str | None, body: str, source_type: str, *,
                      message: str, structured: dict[str, Any] | None = None,
                      url_text: str | None = None, extraction_text: str | None = None) -> dict[str, Any]:
    # The empty subject exists only at the boundary of the frozen predictor.
    if source_type != "email" and subject is not None:
        raise ValueError("El asunto solo aplica a email.")
    if structured is None:
        structured = extract_structured_information(
            raw_text=message if extraction_text is None else extraction_text, document_type=source_type
        )
    model_text = "\n".join(part for part in (subject, body) if part)
    result = analyze_text(*predictor_inputs(subject, body), source_type)
    result["original_text"] = message
    result["multilayer"] = {
        "status": "completed",
        "sender": _sender_layer(structured, source_type, message),
        "content": {"status": "completed", "kind": source_type,
                    "subject": subject, "text": body,
                    "model_input": model_text},
        "rf012": {"status": "completed", "prediction": result["prediction"],
                  "explanation": result["explanation"], "indicators": result["indicators"]},
        "urls": inspect_text(url_text if url_text is not None else "\n".join(part for part in (subject, message) if part)),
        "evidence": [{"kind": item.get("field"), "source_text": item.get("source_text"),
                      "value": item.get("value"), "normalized_value": item.get("normalized_value"),
                      "ocr_confidence": item.get("ocr_confidence")} for item in structured.get("evidence", [])],
        "warnings": list(structured.get("unavailable_fields", [])),
    }
    return result
