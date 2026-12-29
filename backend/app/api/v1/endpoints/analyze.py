from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Body, File, Form, Query, Request, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, SkipValidation, ValidationError

from backend.app.core.config import settings
from backend.app.core.exceptions import PhisLensError
from backend.app.schemas.analysis import AnalysisResponse, ImageConfirmationRequest, OcrResponse, TextAnalysisRequest
from backend.app.schemas.normalized import (
    ConfirmationPendingResponse, ImageSnapshot, NormalizedConfirmationRequest,
    NormalizedTextRequest, OcrDraft, TextSnapshot,
)
from backend.app.services.multilayer_analysis_service import _content_parts, analyze_effective, analyze_multilayer
from backend.app.services.normalization_service import (
    LEGACY_SUBJECT_WARNING, analyze_normalized_text, email_parts,
    validate_subject, without_subject_headers,
)
from backend.app.services.ocr_store import ConfirmationPending
from backend.app.services.ocr_workflow_service import (
    complete_pending, confirm_persisted_ocr, consume_pending, extract_normalized_ocr, extract_ocr, validate_image,
)
from backend.app.services.structured_extraction_service import extract_structured_information
from backend.app.services.url_reputation_service import lookup_urls

router = APIRouter(prefix="/analyze", tags=["analysis"])
Contract = Annotated[Literal["normalized-v1"] | None, Query(
    description="Usa el contrato canónico con normalized-v1. Si se omite, se usa v1."
)]
TextRequest = Annotated[TextAnalysisRequest | NormalizedTextRequest, Body(
    description="TextAnalysisRequest para v1; NormalizedTextRequest con ?contract=normalized-v1."
)]
ConfirmationRequest = Annotated[ImageConfirmationRequest | NormalizedConfirmationRequest, Body(
    description="ImageConfirmationRequest para v1; NormalizedConfirmationRequest con ?contract=normalized-v1. "
                "En modo canónico, los campos de sesión, canal y versión son obligatorios."
)]


class AnalysisErrorDetail(BaseModel):
    code: str
    message: str
    details: list[dict[str, object]] | None = None


class AnalysisErrorResponse(BaseModel):
    error: AnalysisErrorDetail


class UrlLookupRequest(BaseModel):
    urls: list[Annotated[str, Field(max_length=2048)]] = Field(max_length=20)
    consent: bool = False


class OcrRetryFields(BaseModel):
    analysis_id: str | None = None
    session_id: str | None = None
    expected_content_version: Annotated[int, Field(gt=0)] | None = None


def _validate_body(schema, data):
    try:
        return schema.model_validate(data)
    except ValidationError as exc:
        errors = [{**error, "loc": ("body", *error["loc"])} for error in exc.errors(include_input=False)]
        raise RequestValidationError(errors) from exc


async def _canonical_request(request, schema):
    return _validate_body(schema, await request.json())


@router.post("/urls")
async def url_lookup(payload: UrlLookupRequest):
    return await run_in_threadpool(lookup_urls, payload.urls, payload.consent)


@router.post("/text", response_model=AnalysisResponse | TextSnapshot, responses={
    422: {"model": AnalysisErrorResponse, "description": "Entrada, canal, asunto o selector inválido."},
})
async def analyze_text_endpoint(payload: TextRequest, request: Request, response: Response,
                                contract: Contract = None):
    if contract:
        normalized = await _canonical_request(request, NormalizedTextRequest)
        response.headers["Cache-Control"] = "no-store"
        return await run_in_threadpool(analyze_normalized_text, normalized)

    if isinstance(payload, NormalizedTextRequest):
        payload = TextAnalysisRequest.model_validate(payload.model_dump())
    subject = payload.subject if payload.source_type == "email" else ""
    result = await run_in_threadpool(analyze_multilayer, subject, payload.message, payload.source_type)
    if payload.subject and not subject:
        result["warnings"].append(LEGACY_SUBJECT_WARNING)
    return result


@router.post("/image", response_model=OcrResponse | OcrDraft, responses={
    404: {"model": AnalysisErrorResponse, "description": "Sesión OCR desconocida o vencida durante el reintento."},
    409: {"model": AnalysisErrorResponse, "description": "Conflicto de versión, captura u operación simultánea."},
    422: {"model": AnalysisErrorResponse, "description": "Imagen inválida, sin texto legible o reintento incompleto."},
})
async def analyze_image_endpoint(
    image: Annotated[UploadFile, File(description="Captura PNG, JPG o WEBP")],
    response: Response,
    contract: Contract = None,
    analysis_id: Annotated[SkipValidation[str | None], Form(description="ID del análisis; sólo para un reintento canónico.")] = None,
    session_id: Annotated[SkipValidation[str | None], Form(description="Sesión previa; necesaria para un reintento canónico.")] = None,
    expected_content_version: Annotated[
        SkipValidation[Annotated[int, Field(gt=0)] | None],
        Form(description="Versión vigente para reintentar OCR."),
    ] = None,
):
    content_type = (image.content_type or "").lower()
    filename = image.filename or "captura"
    content = await image.read(settings.max_image_bytes + 1)
    await image.close()
    suffix = validate_image(content, content_type, filename, settings.max_image_bytes)
    previous = None
    if contract:
        response.headers["Cache-Control"] = "no-store"
        # FastAPI receives these parts unchecked so v1 can ignore them as it did before.
        fields = _validate_body(OcrRetryFields, {
            "analysis_id": analysis_id,
            "session_id": session_id,
            "expected_content_version": expected_content_version,
        })
        retry = (fields.analysis_id, fields.session_id, fields.expected_content_version)
        if any(value is not None for value in retry):
            if not all(retry):
                raise PhisLensError("Indica el análisis, la sesión y la versión para reintentar OCR.",
                                    status_code=422, code="ocr_retry_incomplete")
            previous = retry
    try:
        if contract:
            return await run_in_threadpool(extract_normalized_ocr, content, filename, previous=previous)
        return await run_in_threadpool(extract_ocr, content, filename, suffix)
    except PhisLensError:
        raise
    except (FileNotFoundError, ValueError) as exc:
        raise PhisLensError("No se pudo leer la imagen enviada.", status_code=422, code="image_processing_error") from exc
    except Exception as exc:
        raise PhisLensError("No se pudo completar el OCR. Intenta nuevamente.", status_code=503, code="ocr_unavailable") from exc


def _legacy_ocr(payload, pending):
    document_type = pending.get("document_type")
    channel = document_type if document_type in {"email", "whatsapp"} else "general"
    message = payload.confirmed_text
    _, body, _ = _content_parts("", message, channel)
    analysis_text = message
    cleared = channel == "email" and "subject" in payload.model_fields_set and not payload.subject
    if cleared:
        body, _ = email_parts(message)
        analysis_text = without_subject_headers(message)
    # A v1 confirmation has no explicit channel. The OCR hypothesis cannot supply an effective subject.
    structured = extract_structured_information(raw_text=analysis_text, document_type=channel)
    structured["general_information"]["subject"] = None
    result = analyze_effective(None, body or analysis_text, channel, message=message,
                               structured=structured, url_text=analysis_text)
    if channel == "email":
        sender = result["multilayer"]["sender"]
        for field, key in (("sender_name", "display_name"), ("sender_email", "email")):
            structured["general_information"][field] = sender.get(key)
            unavailable = structured["unavailable_fields"]
            if sender.get(key):
                if field in unavailable:
                    unavailable.remove(field)
            elif field not in unavailable:
                unavailable.append(field)
    ocr_details = pending.get("ocr", {})
    result.update(analysis_id=payload.analysis_id, input_type="image",
                  ocr={**ocr_details, "status": "confirmed", "source": "ocr_original"},
                  structured_extraction=structured)
    result["warnings"] = [*pending.get("warnings", []), *result["warnings"]]
    if payload.subject:
        result["warnings"].append(LEGACY_SUBJECT_WARNING)
    result["processing_ms"] = round(result["processing_ms"] + pending.get("processing_ms", 0), 3)
    return result


@router.post("/image/confirm", response_model=AnalysisResponse | ImageSnapshot, responses={
    202: {"model": ConfirmationPendingResponse, "description": "La misma confirmación sigue en curso."},
    404: {"model": AnalysisErrorResponse, "description": "Sesión inexistente, vencida o con identificador incorrecto."},
    409: {"model": AnalysisErrorResponse, "description": "Conflicto de contrato, versión, operación simultánea o clave de confirmación."},
    422: {"model": AnalysisErrorResponse, "description": "Confirmación inválida o asunto incompatible con el canal."},
    500: {"model": AnalysisErrorResponse, "description": "La confirmación guardada no se puede reconstruir."},
})
async def confirm_image_endpoint(payload: ConfirmationRequest, request: Request, response: Response,
                                 contract: Contract = None):
    """Publica o recupera un snapshot. Si la misma operación sigue en curso devuelve 202."""
    if contract:
        normalized = await _canonical_request(request, NormalizedConfirmationRequest)
        validate_subject(normalized.subject, normalized.confirmed_channel)
        response.headers["Cache-Control"] = "no-store"
        result = await run_in_threadpool(confirm_persisted_ocr, normalized)
        if isinstance(result, ConfirmationPending):
            body = ConfirmationPendingResponse(analysis_id=normalized.analysis_id,
                                               retry_after_seconds=result.retry_after_seconds)
            return JSONResponse(status_code=202, content=body.model_dump(mode="json"),
                                headers={"Cache-Control": "no-store", "Retry-After": str(result.retry_after_seconds)})
        return result

    if isinstance(payload, NormalizedConfirmationRequest):
        payload = ImageConfirmationRequest.model_validate(payload.model_dump(exclude_unset=True))
    pending = consume_pending(payload.analysis_id)
    result = await run_in_threadpool(_legacy_ocr, payload, pending)
    complete_pending(payload.analysis_id)
    return result
