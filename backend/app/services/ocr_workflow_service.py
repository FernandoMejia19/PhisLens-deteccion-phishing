from __future__ import annotations

import threading
import time
from io import BytesIO
from pathlib import Path
from typing import Any
from uuid import uuid4

from PIL import Image, UnidentifiedImageError

from backend.app.core.exceptions import PhisLensError
from backend.ocr_service import analyze_image_bytes


ALLOWED_IMAGE_TYPES = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}
_pending: dict[str, tuple[float, dict[str, Any]]] = {}
_lock = threading.Lock()
TTL_SECONDS = 30 * 60


def validate_image(content: bytes, content_type: str, filename: str, max_bytes: int) -> str:
    if content_type not in ALLOWED_IMAGE_TYPES:
        raise PhisLensError("Formato no compatible. Usa PNG, JPG o WEBP.", status_code=415, code="unsupported_image")
    suffix = Path(filename).suffix.lower()
    accepted = {ALLOWED_IMAGE_TYPES[content_type], ".jpeg"} if content_type == "image/jpeg" else {ALLOWED_IMAGE_TYPES[content_type]}
    if suffix not in accepted:
        raise PhisLensError("La extensión no coincide con el tipo de imagen.", status_code=415, code="extension_mismatch")
    if not content:
        raise PhisLensError("La imagen está vacía.", code="empty_image")
    if len(content) > max_bytes:
        raise PhisLensError("La imagen supera el límite de 10 MB.", status_code=413, code="image_too_large")
    try:
        with Image.open(BytesIO(content)) as image:
            if image.format != {"image/png": "PNG", "image/jpeg": "JPEG", "image/webp": "WEBP"}[content_type]:
                raise PhisLensError("El contenido de la imagen no coincide con el formato declarado.", status_code=415, code="image_format_mismatch")
            image.verify()
    except (UnidentifiedImageError, OSError) as exc:
        raise PhisLensError("El archivo no contiene una imagen válida.", status_code=422, code="invalid_image") from exc
    return ALLOWED_IMAGE_TYPES[content_type]


def extract_ocr(content: bytes, filename: str, suffix: str) -> dict[str, Any]:
    started = time.perf_counter()
    result = analyze_image_bytes(content, Path(filename).name, suffix)
    extracted = str(result.get("raw_text") or "").strip()
    if not extracted:
        raise PhisLensError("No se pudo extraer texto legible. Usa una imagen más nítida o pega el texto manualmente.", status_code=422, code="ocr_text_not_found")
    analysis_id = uuid4().hex
    with _lock:
        cutoff = time.monotonic() - TTL_SECONDS
        for key, (created, _) in list(_pending.items()):
            if created < cutoff:
                _pending.pop(key, None)
    _pending[analysis_id] = (time.monotonic(), {"document_type": result.get("document_type", "text"),
            "ocr": result.get("ocr") or {}, "warnings": list(result.get("warnings") or []),
            "structured_extraction": result.get("structured_extraction") or {},
            "normalized_text": result.get("normalized_text") or extracted,
            "processing_ms": round((time.perf_counter() - started) * 1000, 3)})
    email = result.get("email") or {}
    return {"analysis_id": analysis_id, "processing_ms": round((time.perf_counter() - started) * 1000, 3), "original_filename": Path(filename).name, "extracted_text": extracted, "normalized_text": result.get("normalized_text") or extracted, "suggested_subject": str(email.get("subject") or ""), "document_type": str(result.get("document_type") or "text"), "ocr": result.get("ocr") or {}, "structured_data": result.get("structured_extraction") or {}, "warnings": list(result.get("warnings") or []), "privacy_notice": "La imagen temporal se eliminó. Sólo se conserva el estado OCR en memoria durante 30 minutos."}


def consume_pending(analysis_id: str) -> dict[str, Any]:
    with _lock:
        value = _pending.get(analysis_id)
    if value is None or time.monotonic() - value[0] > TTL_SECONDS:
        complete_pending(analysis_id)
        raise PhisLensError("La transcripción no existe o expiró. Vuelve a subir la imagen.", status_code=404, code="ocr_session_not_found")
    return value[1]


def complete_pending(analysis_id: str) -> None:
    with _lock:
        _pending.pop(analysis_id, None)
