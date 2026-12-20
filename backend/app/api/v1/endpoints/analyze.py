from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File, UploadFile
from fastapi.concurrency import run_in_threadpool

from backend.app.core.config import settings
from backend.app.core.exceptions import PhisLensError
from backend.app.schemas.analysis import AnalysisResponse, ImageConfirmationRequest, OcrResponse, TextAnalysisRequest
from backend.app.services.ocr_workflow_service import complete_pending, consume_pending, extract_ocr, validate_image
from backend.app.services.prediction_service import analyze_text


router = APIRouter(prefix="/analyze", tags=["analysis"])


@router.post("/text", response_model=AnalysisResponse)
async def analyze_text_endpoint(payload: TextAnalysisRequest) -> dict[str, object]:
    return await run_in_threadpool(analyze_text, payload.subject, payload.message, payload.source_type)


@router.post("/image", response_model=OcrResponse)
async def analyze_image_endpoint(image: Annotated[UploadFile, File(description="Captura PNG, JPG o WEBP")]) -> dict[str, object]:
    content_type = (image.content_type or "").lower()
    filename = image.filename or "captura"
    content = await image.read(settings.max_image_bytes + 1)
    await image.close()
    suffix = validate_image(content, content_type, filename, settings.max_image_bytes)
    try:
        return await run_in_threadpool(extract_ocr, content, filename, suffix)
    except PhisLensError:
        raise
    except (FileNotFoundError, ValueError) as exc:
        raise PhisLensError("No se pudo leer la imagen enviada.", status_code=422, code="image_processing_error") from exc
    except RuntimeError as exc:
        raise PhisLensError("El motor OCR no está disponible temporalmente.", status_code=503, code="ocr_unavailable") from exc
    except Exception as exc:
        raise PhisLensError("No se pudo completar el OCR. Intenta nuevamente.", status_code=503, code="ocr_unavailable") from exc


@router.post("/image/confirm", response_model=AnalysisResponse)
async def confirm_image_endpoint(payload: ImageConfirmationRequest) -> dict[str, object]:
    pending = consume_pending(payload.analysis_id)
    source_type = "email" if pending.get("document_type") == "email" else "whatsapp" if pending.get("document_type") == "whatsapp" else "general"
    result = await run_in_threadpool(analyze_text, payload.subject, payload.confirmed_text, source_type)
    result.update(analysis_id=payload.analysis_id, input_type="image",
                  ocr={"status": "confirmed", **pending.get("ocr", {})})
    result["structured_extraction"] = pending.get("structured_extraction", {})
    result["warnings"] = [*pending.get("warnings", []), *result.get("warnings", [])]
    result["processing_ms"] = round(float(result.get("processing_ms", 0)) + float(pending.get("processing_ms", 0)), 3)
    complete_pending(payload.analysis_id)
    return result
