from __future__ import annotations

from datetime import datetime, timezone
import logging
import threading
import time
from io import BytesIO
from pathlib import Path
from typing import Any
from uuid import uuid4

from PIL import Image, UnidentifiedImageError

from backend.app.core.exceptions import PhisLensError
from backend.app.schemas.normalized import OcrDraft
from backend.app.services.normalization_service import build_draft, confirm_normalized_image
from backend.app.services.ocr_store import Reservation, TTL_SECONDS, get_ocr_store
from backend.ocr_service import analyze_image_bytes, analyze_image_memory


ALLOWED_IMAGE_TYPES = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}
_pending: dict[str, tuple[float, dict[str, Any]]] = {}
_lock = threading.Lock()
logger = logging.getLogger("phislens")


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
    original_text = str(result.get("raw_text") or "")
    extracted = original_text.strip()
    if not extracted:
        raise PhisLensError("No se pudo extraer texto legible. Usa una imagen más nítida o pega el texto manualmente.", status_code=422, code="ocr_text_not_found")
    analysis_id = uuid4().hex
    email = result.get("email") or {}
    pending = {"document_type": result.get("document_type", "text"), "ocr": result.get("ocr") or {},
               "warnings": list(result.get("warnings") or []),
               "processing_ms": round((time.perf_counter() - started) * 1000, 3)}
    with _lock:
        now = time.monotonic()
        for key, (created, _) in list(_pending.items()):
            if now - created > TTL_SECONDS:
                _pending.pop(key, None)
        _pending[analysis_id] = (now, pending)
    return {"analysis_id": analysis_id, "processing_ms": round((time.perf_counter() - started) * 1000, 3), "original_filename": Path(filename).name, "extracted_text": extracted, "normalized_text": result.get("normalized_text") or extracted, "suggested_subject": str(email.get("subject") or ""), "document_type": str(result.get("document_type") or "text"), "ocr": result.get("ocr") or {}, "structured_data": result.get("structured_extraction") or {}, "warnings": list(result.get("warnings") or []), "privacy_notice": "La imagen temporal se eliminó. Sólo se conserva el estado OCR en memoria durante 30 minutos."}


def _release_after_failure(store, ticket):
    try:
        store.release(ticket)
    except PhisLensError:
        logger.warning("No se pudo liberar la reserva OCR; expirará automáticamente.")


def extract_normalized_ocr(content: bytes, filename: str, *,
                           previous: tuple[str, str, int] | None = None) -> OcrDraft:
    store = get_ocr_store()
    ticket = store.reserve_retry(*previous, content) if previous is not None else None
    if ticket is None:
        store.purge()
    try:
        result = analyze_image_memory(content, Path(filename).name)
        original = str(result.get("raw_text") or "")
        if not original.strip():
            raise PhisLensError("No se pudo extraer texto legible. Usa una imagen más nítida o pega el texto manualmente.",
                                status_code=422, code="ocr_text_not_found")
        size = result.get("image_size")
        if size is None:
            with Image.open(BytesIO(content)) as image:
                size = image.size
        draft = build_draft(
            ticket.analysis_id if ticket else uuid4().hex, original, result.get("ocr") or {},
            result.get("document_type", "text"), str((result.get("email") or {}).get("subject") or ""),
            list(result.get("warnings") or []), *size,
            created_at=ticket.draft.created_at if ticket else datetime.fromtimestamp(store.clock(), timezone.utc),
            version=ticket.base_version + 1 if ticket else 1, previous=ticket.draft if ticket else None,
        )
        if ticket is None:
            store.save_initial(draft, content)
        else:
            store.publish_retry(ticket, draft)
        return draft
    except Exception:
        if ticket is not None:
            _release_after_failure(store, ticket)
        raise


def confirm_persisted_ocr(payload):
    with _lock:
        legacy = _pending.get(payload.analysis_id)
        if legacy is not None and time.monotonic() - legacy[0] <= TTL_SECONDS:
            raise PhisLensError("La sesión corresponde a otro contrato.", status_code=409,
                                code="ocr_contract_mismatch")
    store = get_ocr_store()
    decision = store.reserve_confirmation(payload)
    if not isinstance(decision, Reservation):
        return decision
    try:
        snapshot = confirm_normalized_image(payload, decision.draft)
        store.publish_confirmation(decision, snapshot)
        return snapshot
    except Exception:
        _release_after_failure(store, decision)
        raise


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
