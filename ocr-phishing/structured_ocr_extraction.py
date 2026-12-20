"""Clasifica capturas y extrae estructuras específicas de email o WhatsApp."""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import cv2
import easyocr
import phonenumbers


ROOT = Path(__file__).resolve().parent
DEFAULT_IMAGES = (ROOT / "data" / "ejcorreo.png", ROOT / "data" / "ejwpp.jpg", ROOT / "data" / "ejnumeros.png")
DEFAULT_OUTPUT = ROOT / "results" / "structured_ocr_analysis.json"

EMAIL_PATTERN = re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
URL_PATTERN = re.compile(r"(?i)\b(?:https?://|www\.)[^\s<>]+")
PHONE_PATTERN = re.compile(r"(?<!\w)(?:\+\s*\d{1,3}[\s.-]*)?(?:\(?\d{2,4}\)?[\s.-]*){2,4}\d{2,4}(?!\w)")
TIME_PATTERN = re.compile(r"(?<!\d)(?:[01]?\d|2[0-3])[:.]([0-5]\d)(?!\d)")
DATE_SEPARATOR_PATTERN = re.compile(
    r"(?i)\b(?:\d{1,2}\s+DE\s+)?(?:ENERO|FEBRERO|MARZO|ABRIL|MAYO|JUNIO|JULIO|AGOSTO|"
    r"SEPTIEMBRE|OCTUBRE|NOVIEMBRE|DICIEMBRE)(?:\s+DE\s+\d{4})?\b"
)


@dataclass(slots=True)
class OCRRegion:
    text: str
    confidence: float
    x_min: float
    x_max: float
    y_min: float
    y_max: float

    @property
    def x_center(self) -> float:
        return (self.x_min + self.x_max) / 2

    @property
    def y_center(self) -> float:
        return (self.y_min + self.y_max) / 2

    @property
    def height(self) -> float:
        return self.y_max - self.y_min


def unique(values: Iterable[str | None]) -> list[str]:
    return list(dict.fromkeys(value for value in values if value))


def region_from_easyocr(item: list[Any]) -> OCRRegion:
    bbox, text, confidence = item
    xs = [float(point[0]) for point in bbox]
    ys = [float(point[1]) for point in bbox]
    return OCRRegion(
        text=str(text).strip(),
        confidence=round(float(confidence), 4),
        x_min=min(xs),
        x_max=max(xs),
        y_min=min(ys),
        y_max=max(ys),
    )


def reading_order(regions: list[OCRRegion]) -> list[OCRRegion]:
    """Agrupa regiones próximas verticalmente y ordena cada línea de izquierda a derecha."""
    lines: list[list[OCRRegion]] = []
    for region in sorted(regions, key=lambda item: item.y_center):
        if not lines:
            lines.append([region])
            continue
        current_y = sum(item.y_center for item in lines[-1]) / len(lines[-1])
        tolerance = max(12.0, 0.55 * max([region.height, *(item.height for item in lines[-1])]))
        if abs(region.y_center - current_y) <= tolerance:
            lines[-1].append(region)
        else:
            lines.append([region])
    return [item for line in lines for item in sorted(line, key=lambda item: item.x_min)]


def normalize_time(value: str) -> str | None:
    match = TIME_PATTERN.search(value)
    if not match:
        return None
    return match.group(0).replace(".", ":")


def phone_candidates(value: str) -> list[str]:
    candidates: list[str] = []
    for match in PHONE_PATTERN.finditer(value):
        candidate = match.group(0).strip()
        digits = re.sub(r"\D", "", candidate)
        if 7 <= len(digits) <= 15 and not TIME_PATTERN.fullmatch(candidate):
            candidates.append(candidate)
    return candidates


def normalize_phone(value: str, default_region: str = "EC") -> str | None:
    try:
        parsed = phonenumbers.parse(value, None if value.strip().startswith("+") else default_region)
        if not phonenumbers.is_possible_number(parsed):
            return None
        return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    except phonenumbers.NumberParseException:
        return None


def classify_capture(regions: list[OCRRegion]) -> dict[str, Any]:
    text = "\n".join(region.text for region in regions)
    lowered = text.casefold()
    phones = unique(candidate for region in regions for candidate in phone_candidates(region.text))
    times = [region for region in regions if normalize_time(region.text)]

    email_markers = {
        "email body": 4,
        "cuerpo del correo": 4,
        "subject:": 3,
        "asunto:": 3,
        "from:": 3,
        "de:": 2,
        "sent on": 2,
        "enviado": 2,
        "email tracking": 3,
        "via web form": 2,
    }
    whatsapp_markers = {
        "whatsapp": 5,
        "chats": 3,
        "updates": 2,
        "calls": 2,
        "en línea": 3,
        "en linea": 3,
        "escribiendo": 3,
        "últ. vez": 3,
        "ult. vez": 3,
    }
    email_score = sum(weight for marker, weight in email_markers.items() if marker in lowered)
    whatsapp_score = sum(weight for marker, weight in whatsapp_markers.items() if marker in lowered)
    email_score += min(3, len(EMAIL_PATTERN.findall(text)))
    whatsapp_score += min(6, len(phones) * 2)
    whatsapp_score += min(3, len(times) // 2)
    whatsapp_score += 3 if DATE_SEPARATOR_PATTERN.search(text) else 0

    if email_score == whatsapp_score == 0:
        document_type = "unknown"
    elif email_score >= whatsapp_score:
        document_type = "email"
    else:
        document_type = "whatsapp"
    total = email_score + whatsapp_score
    confidence = round(max(email_score, whatsapp_score) / total, 3) if total else 0.0
    return {
        "document_type": document_type,
        "classification_confidence": confidence,
        "classification_scores": {"email": email_score, "whatsapp": whatsapp_score},
    }


def extract_labeled_value(text_lines: list[str], labels: tuple[str, ...]) -> str | None:
    for line in text_lines:
        for label in labels:
            match = re.match(rf"(?i)^\s*{re.escape(label)}\s*[:\-]?\s*(.+)$", line)
            if match and match.group(1).strip():
                return match.group(1).strip()
    return None


def extract_email(regions: list[OCRRegion]) -> dict[str, Any]:
    ordered = reading_order(regions)
    lines = [region.text for region in ordered if region.text]
    full_text = "\n".join(lines)
    emails = unique(EMAIL_PATTERN.findall(full_text))
    urls = unique(URL_PATTERN.findall(full_text))

    explicit_sender = extract_labeled_value(lines, ("From", "De", "Remitente"))
    explicit_recipient = extract_labeled_value(lines, ("To", "Para", "Destinatario"))
    subject = extract_labeled_value(lines, ("Subject", "Asunto"))

    body_index = next(
        (index for index, line in enumerate(lines) if re.search(r"(?i)\b(email body|cuerpo del correo|mensaje)\s*:?$", line)),
        None,
    )
    body_lines = lines[body_index + 1 :] if body_index is not None else []
    body = " ".join(body_lines).strip() or None

    sender_email = None
    sender_name = None
    if explicit_sender:
        sender_matches = EMAIL_PATTERN.findall(explicit_sender)
        sender_email = sender_matches[0] if sender_matches else None
        sender_name = EMAIL_PATTERN.sub("", explicit_sender).strip(" <>-") or None

    if subject is None and lines:
        excluded = re.compile(r"(?i)^(from|de|to|para|sent|enviado|email body|cuerpo del correo)\b")
        subject = next((line for line in lines[:4] if not excluded.search(line) and not EMAIL_PATTERN.fullmatch(line)), None)

    # Algunas interfaces muestran un agente/contacto sin la etiqueta From. Se conserva como
    # nombre visible, pero se advierte que no equivale necesariamente al remitente SMTP.
    inferred_sender = False
    if sender_name is None:
        candidates = [
            line for line in lines[:8]
            if re.fullmatch(r"[\wÀ-ÿ .'-]{2,60}", line)
            and not re.search(r"(?i)email|tracking|agent internal|assign|minute|web form", line)
        ]
        if "Agent" in lines:
            sender_name = "Agent"
            inferred_sender = True
        elif candidates:
            sender_name = candidates[0]
            inferred_sender = True

    recipients = EMAIL_PATTERN.findall(explicit_recipient or "")
    sent_at = extract_labeled_value(lines, ("Sent on", "Enviado el", "Date", "Fecha", "Sent", "Enviado"))
    warnings: list[str] = []
    if inferred_sender:
        warnings.append("El nombre del emisor fue inferido de la interfaz y puede ser un agente, no el remitente SMTP real.")
    if not sender_email:
        warnings.append("La captura no muestra de forma verificable el correo del emisor.")
    if body is None:
        warnings.append("No se encontró una etiqueta explícita para delimitar el cuerpo del correo.")

    return {
        "subtype": "email_message",
        "email": {
            "subject": subject,
            "sender": {"display_name": sender_name, "email": sender_email, "inferred": inferred_sender},
            "recipients": unique(recipients),
            "sent_at_visible": sent_at,
            "body": body,
            "emails_mentioned": emails,
            "urls": urls,
        },
        "warnings": warnings,
    }


def strip_message_time(value: str) -> tuple[str, str | None]:
    time_value = normalize_time(value)
    cleaned = TIME_PATTERN.sub("", value).strip(" -·")
    return cleaned, time_value


def extract_whatsapp_conversation(regions: list[OCRRegion], image_width: int) -> dict[str, Any]:
    ordered = reading_order(regions)
    date_regions = [region for region in ordered if DATE_SEPARATOR_PATTERN.search(region.text)]
    date_y = min((region.y_center for region in date_regions), default=0)
    header_regions = [region for region in ordered if region.y_center < (date_y or image_width * 0.08)]
    content_regions = [region for region in ordered if region.y_center > date_y and region not in date_regions]

    status_terms = re.compile(r"(?i)^(en línea|en linea|escribiendo|últ\.? vez|ult\.? vez)")
    header_texts = [region.text for region in header_regions]
    chat_name = next((text for text in header_texts if not status_terms.search(text) and not phone_candidates(text)), None)
    header_phone = next((phone for text in header_texts for phone in phone_candidates(text)), None)

    messages: list[dict[str, Any]] = []
    pending_time: str | None = None
    for region in content_regions:
        text, embedded_time = strip_message_time(region.text)
        if not text and embedded_time:
            if messages:
                messages[-1]["time"] = messages[-1]["time"] or embedded_time
            else:
                pending_time = embedded_time
            continue
        if not text or text in {"✓", "✓✓"}:
            continue
        direction = "outgoing" if region.x_center > image_width * 0.5 else "incoming"
        messages.append(
            {
                "text": text,
                "time": embedded_time or pending_time,
                "direction": direction,
                "ocr_confidence": region.confidence,
                "urls": unique(URL_PATTERN.findall(text)),
                "emails": unique(EMAIL_PATTERN.findall(text)),
            }
        )
        pending_time = None

    warnings: list[str] = []
    if not header_phone:
        warnings.append("La conversación muestra un nombre de contacto, pero no un número verificable.")
    return {
        "subtype": "conversation",
        "whatsapp": {
            "chat_name": chat_name,
            "phone_raw": header_phone,
            "phone_e164": normalize_phone(header_phone) if header_phone else None,
            "status_visible": next((text for text in header_texts if status_terms.search(text)), None),
            "date_separator": date_regions[0].text if date_regions else None,
            "messages": messages,
        },
        "warnings": warnings,
    }


def extract_whatsapp_chat_list(regions: list[OCRRegion]) -> dict[str, Any]:
    phone_regions: list[tuple[OCRRegion, str]] = []
    for region in regions:
        phone_regions.extend((region, phone) for phone in phone_candidates(region.text))
    phone_regions.sort(key=lambda pair: pair[0].y_center)
    rows: list[dict[str, Any]] = []
    for position, (phone_region, phone_raw) in enumerate(phone_regions):
        previous_y = phone_regions[position - 1][0].y_center if position else float("-inf")
        next_y = phone_regions[position + 1][0].y_center if position + 1 < len(phone_regions) else float("inf")
        lower = (previous_y + phone_region.y_center) / 2
        upper = (phone_region.y_center + next_y) / 2
        same_row = [region for region in regions if lower < region.y_center < upper and region is not phone_region]
        times = [normalize_time(region.text) for region in same_row if normalize_time(region.text)]
        message_regions = [
            region for region in same_row
            if region.y_center > phone_region.y_center + 8
            and not normalize_time(region.text)
            and not phone_candidates(region.text)
            and region.text != "1"
        ]
        message = " ".join(region.text for region in reading_order(message_regions)).strip() or None
        rows.append(
            {
                "chat_name": None,
                "phone_raw": phone_raw,
                "phone_e164": normalize_phone(phone_raw),
                "message_preview": message,
                "time": times[0] if times else None,
                "urls": unique(URL_PATTERN.findall(message or "")),
                "ocr_confidence": phone_region.confidence,
            }
        )
    return {
        "subtype": "chat_list",
        "whatsapp": {"chats": rows},
        "warnings": [
            "Las vistas previas pueden estar truncadas por la interfaz de WhatsApp.",
            "Un número visible no demuestra la identidad real del titular.",
        ],
    }


def extract_whatsapp(regions: list[OCRRegion], image_width: int) -> dict[str, Any]:
    phones = [candidate for region in regions for candidate in phone_candidates(region.text)]
    if len(phones) >= 2:
        return extract_whatsapp_chat_list(regions)
    return extract_whatsapp_conversation(regions, image_width)


def analyze_regions(regions: list[OCRRegion], image_path: Path, image_shape: tuple[int, ...]) -> dict[str, Any]:
    classification = classify_capture(regions)
    ordered = reading_order(regions)
    common = {
        "schema_version": "1.0",
        "source_image": str(image_path),
        **classification,
        "raw_text": "\n".join(region.text for region in ordered),
        "ocr": {
            "engine": "EasyOCR",
            "languages": ["es", "en"],
            "region_count": len(regions),
            "mean_confidence": round(sum(region.confidence for region in regions) / len(regions), 4) if regions else 0.0,
            "regions": [{"text": r.text, "confidence": r.confidence, "x_min": r.x_min, "x_max": r.x_max, "y_min": r.y_min, "y_max": r.y_max} for r in ordered],
        },
        "entities": {
            "emails": unique(email for region in regions for email in EMAIL_PATTERN.findall(region.text)),
            "phones": unique(phone for region in regions for phone in phone_candidates(region.text)),
            "urls": unique(url for region in regions for url in URL_PATTERN.findall(region.text)),
        },
    }
    if classification["document_type"] == "email":
        specific = extract_email(regions)
    elif classification["document_type"] == "whatsapp":
        specific = extract_whatsapp(regions, int(image_shape[1]))
    else:
        specific = {"subtype": "unknown", "warnings": ["No fue posible clasificar la captura con suficiente evidencia."]}
    return {**common, **specific}


def analyze_screenshot(image_path: str | Path, reader: easyocr.Reader | None = None) -> dict[str, Any]:
    path = Path(image_path).resolve()
    image = cv2.imread(str(path))
    if image is None:
        raise FileNotFoundError(f"No se pudo leer la imagen: {path}")
    active_reader = reader or easyocr.Reader(["es", "en"], gpu=False)
    raw = active_reader.readtext(image, detail=1, paragraph=False)
    regions = [region_from_easyocr(item) for item in raw]
    return analyze_regions(regions, path, image.shape)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("images", nargs="*", type=Path, default=list(DEFAULT_IMAGES))
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    reader = easyocr.Reader(["es", "en"], gpu=False)
    analyses = [analyze_screenshot(path, reader=reader) for path in args.images]
    payload = {"schema_version": "1.0", "analyses": analyses}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Generado: {args.output} ({len(analyses)} capturas)")


if __name__ == "__main__":
    main()
