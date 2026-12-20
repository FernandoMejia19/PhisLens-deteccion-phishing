"""Orquesta extracción disponible y RF-012 sin mezclar metadatos con el texto del modelo."""
from __future__ import annotations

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


def _sender_layer(structured: dict[str, Any], source_type: str, message: str = '') -> dict[str, Any]:
    general = structured.get("general_information") or {}
    if source_type == 'email':
        # Only labeled header data can identify a sender; body contacts cannot.
        header = re.split(r'(?im)^\s*(?:mensaje|cuerpo(?: del correo)?|email body)\s*:', message, maxsplit=1)[0]
        header = header.split('\n\n', 1)[0]
        matches = re.findall(r'(?im)^[ \t]*(?:de|from|remitente|correo|email)[ \t]*:[ \t]*([^\r\n]+)$', header)
        address = None
        for value in matches:
            if not value.strip():
                continue
            # Preserve malformed labeled addresses for review; do not silently
            # truncate an OCR suffix or invent a missing dot.
            if '@' in value.split()[0] and '<' not in value:
                address = value.strip()
                break
            candidate = re.search(r'<([^<>]+)>|([^\s<>]+@[^\s<>]+)', value)
            if candidate:
                address = candidate.group(1) or candidate.group(2)
                break
        if not message:
            address = general.get('sender_email')
        if not address and not matches:
            specific_sender = (structured.get('specific_ocr_extraction') or {}).get('email', {}).get('sender', {})
            if not specific_sender.get('inferred'):
                address = specific_sender.get('email')
        return {**email_checks(address), 'kind': 'email',
                'display_name': general.get('sender_name')}
    if source_type not in ('whatsapp', 'sms'):
        return {'status': 'not_applicable', 'identity_or_reputation': 'unknown'}
    whatsapp_data = (structured.get('specific_ocr_extraction') or {}).get('whatsapp') or {}
    number = whatsapp_data.get('phone_raw') or whatsapp_data.get('phone_e164')
    provenance = 'ocr_header' if number else None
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
            match = re.search(r'(?im)^\s*(?:remitente|de|from|número|numero|teléfono|telefono)\s*:\s*(\+?[\d ()-]+)\s*$', header)
            if match:
                candidates = [match.group(1).strip()]
                provenance = 'labeled_header'
        if len(candidates) == 1:
            number = candidates[0]
    result = {**phone_checks(number), 'kind': source_type, 'source': provenance}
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
    structured = structured or extract_structured_information(raw_text=message, document_type=source_type)
    result = analyze_text(subject_for_model, body or model_text, source_type)
    result["original_text"] = message
    result["multilayer"] = {
        "status": "completed",
        "sender": _sender_layer(structured, source_type, message),
        "content": {"status": "completed", "kind": source_type,
                    "subject": subject_for_model or None, "text": body,
                    "model_input": model_text},
        "rf012": {"status": "completed", "prediction": result["prediction"],
                  "explanation": result["explanation"], "indicators": result["indicators"]},
        "urls": inspect_text(subject + '\n' + message),
        "evidence": [{"kind": item.get("field"), "source_text": item.get("source_text"),
                      "value": item.get("value"), "normalized_value": item.get("normalized_value"),
                      "ocr_confidence": item.get("ocr_confidence")} for item in structured.get("evidence", [])],
        "warnings": list(structured.get("unavailable_fields", [])),
    }
    return result
