"""Transport types for the opt-in normalized contract."""
from __future__ import annotations

from typing import Annotated, Generic, Literal, TypeVar

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from backend.app.schemas.analysis import PredictionResult, RiskIndicator

Channel = Literal["general", "email", "sms", "whatsapp"]
Origin = Literal["user_input", "ocr_original", "ocr_confirmed", "parser_extraction", "external_provider"]
Positive = Annotated[int, Field(strict=True, gt=0)]
Nonnegative = Annotated[int, Field(strict=True, ge=0)]
Confidence = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
Id = Annotated[str, Field(min_length=8, max_length=64)]


def nonblank(value: str) -> str:
    if not value.strip():
        raise ValueError("El texto no puede estar vacío.")
    return value


Text = Annotated[str, AfterValidator(nonblank)]
T = TypeVar("T")


class ClosedModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ArtifactRef(ClosedModel):
    artifact_id: Id
    content_version: Positive


class FieldLocation(ClosedModel):
    kind: Literal["field"] = "field"
    path: Literal["text", "subject", "channel", "regions", "confidence"]


class TextLocation(ClosedModel):
    kind: Literal["text"] = "text"
    path: Literal["text", "subject"]
    start: Nonnegative
    end: Positive

    @model_validator(mode="after")
    def ordered(self):
        if self.end <= self.start:
            raise ValueError("El rango no puede estar vacío o invertido.")
        return self


class RegionLocation(ClosedModel):
    kind: Literal["ocr_region"] = "ocr_region"
    region_id: Id


class SourceRef(ArtifactRef):
    locator: Annotated[FieldLocation | TextLocation | RegionLocation, Field(discriminator="kind")]


class Provenance(ClosedModel):
    origin: Origin
    sources: Annotated[list[SourceRef], Field(min_length=1)]
    method: Text | None = None

    @model_validator(mode="after")
    def extraction_method(self):
        if self.origin == "parser_extraction" and self.method is None:
            raise ValueError("La extracción requiere un método.")
        return self


class Available(ClosedModel, Generic[T]):
    availability: Literal["available"] = "available"
    value: T
    provenance: Provenance


class NotProvided(ClosedModel):
    availability: Literal["not_provided"] = "not_provided"
    reason: Literal["omitted", "cleared", "not_confirmed", "not_detected", "ambiguous_attribution", "not_attempted"]
    provenance: Provenance | None = None


class NotApplicable(ClosedModel):
    availability: Literal["not_applicable"] = "not_applicable"
    reason: Literal["channel_without_subject", "input_without_ocr", "channel_without_sender_field"]
    provenance: Provenance | None = None


class NotVisible(ClosedModel):
    availability: Literal["not_visible"] = "not_visible"
    reason: Literal["cropped", "not_in_capture"]
    provenance: Provenance


class ExtractionFailed(ClosedModel):
    availability: Literal["extraction_failed"] = "extraction_failed"
    reason: Literal["unreadable", "ocr_failed", "parser_failed", "ambiguous_normalization"]
    provenance: Provenance


type Value[T] = Annotated[Available[T] | NotProvided | NotApplicable | NotVisible | ExtractionFailed, Field(discriminator="availability")]


def _source_references(value):
    if isinstance(value, SourceRef):
        yield value
    elif isinstance(value, BaseModel):
        for name in type(value).model_fields:
            yield from _source_references(getattr(value, name))
    elif isinstance(value, list):
        for item in value:
            yield from _source_references(item)


def _validate_sources(envelope, current: SourceRef, *, capture=None):
    original_text = envelope.content.original_text.value
    text = envelope.content.confirmed_text
    attempt = envelope.content.original_text.provenance.sources[0]
    sources = {(attempt.artifact_id, attempt.content_version): {"text": original_text}}
    original = sources[(attempt.artifact_id, attempt.content_version)]
    if capture is not None:
        original.update(regions=capture.regions, confidence=capture.confidence)
    if isinstance(text, Available):
        if (current.content_version != envelope.content_version
                or current.artifact_id in {envelope.original.artifact_id, attempt.artifact_id}):
            raise ValueError("La transcripción confirmada requiere un artefacto propio y vigente.")
        sources[(current.artifact_id, current.content_version)] = {"text": text.value}
    if isinstance(envelope, Snapshot):
        active = sources[(current.artifact_id, current.content_version)]
        active["channel"] = envelope.channel.value
        subject = envelope.content.subject
        if isinstance(subject, Available) and subject.provenance.origin != "parser_extraction":
            active["subject"] = subject.value
        elif isinstance(subject, NotProvided) and subject.reason == "cleared":
            active["subject"] = ""
    for ref in _source_references(envelope):
        data = sources.get((ref.artifact_id, ref.content_version))
        if data is None:
            raise ValueError("La referencia no pertenece a esta entrada.")
        locator = ref.locator
        if isinstance(locator, RegionLocation):
            regions = data.get("regions")
            if not isinstance(regions, Available) or locator.region_id not in {region.id for region in regions.value}:
                raise ValueError("La región referenciada no existe.")
        elif locator.path not in data:
            raise ValueError("El campo referenciado no existe.")
        elif isinstance(locator, TextLocation) and locator.end > len(data[locator.path]):
            raise ValueError("El rango está fuera del texto de origen.")
    if isinstance(envelope, Snapshot):
        for field in (envelope.content.body, envelope.content.subject, envelope.identity.email,
                      envelope.identity.display_name, envelope.identity.phone, envelope.identity.domain,
                      envelope.urls, envelope.evidence):
            for ref in _source_references(field):
                if ref.content_version != envelope.content_version:
                    raise ValueError("La evidencia activa requiere una fuente vigente.")
        if isinstance(envelope.urls, Available):
            for url in envelope.urls.value:
                for ref in url.provenance.sources:
                    locator = ref.locator
                    if isinstance(locator, TextLocation):
                        literal = sources[(ref.artifact_id, ref.content_version)][locator.path]
                        if literal[locator.start:locator.end] != url.original:
                            raise ValueError("El rango no respalda el literal de la URL.")


class NormalizedTextRequest(ClosedModel):
    source_type: Channel = "general"
    message: Annotated[Text, Field(max_length=50000)]
    subject: Annotated[str, Field(max_length=500)] = ""


class NormalizedConfirmationRequest(ClosedModel):
    analysis_id: Id
    session_id: Id
    confirmation_id: Id
    expected_content_version: Positive
    confirmed_channel: Channel
    confirmed_text: Annotated[Text, Field(max_length=50000)]
    subject: Annotated[str, Field(max_length=500)] = ""


class ConfirmationPendingResponse(ClosedModel):
    contract: Literal["normalized-v1"] = "normalized-v1"
    schema_version: Literal["1.0"] = "1.0"
    kind: Literal["confirmation_pending"] = "confirmation_pending"
    analysis_id: Id
    retry_after_seconds: Positive


class Envelope(ClosedModel):
    contract: Literal["normalized-v1"] = "normalized-v1"
    schema_version: Literal["1.0"] = "1.0"
    analysis_id: Id
    created_at: AwareDatetime
    content_version: Positive
    original: ArtifactRef


class Region(ClosedModel):
    id: Id
    text: Text
    confidence: Confidence
    x_min: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    x_max: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    y_min: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    y_max: Annotated[float, Field(gt=0, allow_inf_nan=False)]

    @model_validator(mode="after")
    def ordered(self):
        if self.x_min >= self.x_max or self.y_min >= self.y_max:
            raise ValueError("La región OCR debe tener área positiva.")
        return self


class OcrCapture(ClosedModel):
    session_id: Id
    attempt_id: Id
    attempt: Positive
    draft_version: Positive
    state: Literal["active"] = "active"
    detected_channel: Value[Channel]
    suggested_subject: Value[Text]
    confidence: Value[Confidence]
    regions: Value[list[Region]]
    width: Positive
    height: Positive
    warnings: list[str]

    @model_validator(mode="after")
    def region_bounds(self):
        if isinstance(self.regions, Available):
            regions = self.regions.value
            if len({item.id for item in regions}) != len(regions):
                raise ValueError("Región OCR duplicada.")
            if any(item.x_max > self.width or item.y_max > self.height for item in regions):
                raise ValueError("Región OCR fuera de la captura.")
        return self


class ConfirmedOcr(OcrCapture):
    confirmed_version: Positive
    confirmed_at: AwareDatetime


class DraftContent(ClosedModel):
    original_text: Available[Text]
    confirmed_text: NotProvided


def _check_attempt_source(original: ArtifactRef, text: Available[Text], capture: OcrCapture):
    source = text.provenance.sources[0]
    if (original.content_version != 1 or source.content_version != capture.draft_version
            or (source.artifact_id == original.artifact_id) != (capture.attempt == 1)
            or (capture.draft_version == 1) != (capture.attempt == 1)):
        raise ValueError("El original y la fuente del intento OCR no coinciden.")


class OcrDraft(Envelope):
    kind: Literal["draft"] = "draft"
    input_type: Literal["image"] = "image"
    content: DraftContent
    ocr: OcrCapture

    @model_validator(mode="after")
    def draft_versions(self):
        if self.content_version != self.ocr.draft_version:
            raise ValueError("La versión del borrador no coincide.")
        _check_attempt_source(self.original, self.content.original_text, self.ocr)
        if self.content.confirmed_text.reason != "not_confirmed":
            raise ValueError("El borrador todavía no está confirmado.")
        _validate_sources(self, self.content.original_text.provenance.sources[0], capture=self.ocr)
        return self


class Content(ClosedModel):
    subject: Value[Text]
    body: Available[Text]
    original_text: Available[Text]
    confirmed_text: Value[Text]
    language: Value[Text]


class Identity(ClosedModel):
    email: Value[Text]
    display_name: Value[Text]
    phone: Value[Text]
    domain: Value[Text]


class Observation(ClosedModel):
    id: Id
    content_version: Positive
    provenance: Provenance


class UrlObservation(Observation):
    original: Text
    normalized: Value[Text]
    extraction: Literal["extracted", "ambiguous"]


class Evidence(Observation):
    kind: Literal["url"] = "url"
    target: Id


class SenderEvidence(Observation):
    kind: Literal["sender_candidate"] = "sender_candidate"
    field: Literal["email", "display_name"]
    value: Text


class Results(ClosedModel):
    prediction: PredictionResult
    model: dict[str, object]
    indicators: list[RiskIndicator]
    explanation: str
    recommendations: list[str]
    warnings: list[str]


class Snapshot(Envelope):
    kind: Literal["snapshot"] = "snapshot"
    channel: Available[Channel]
    content: Content
    identity: Identity
    urls: Value[list[UrlObservation]]
    evidence: Value[list[Annotated[Evidence | SenderEvidence, Field(discriminator="kind")]]]
    results: Results

    @model_validator(mode="after")
    def validate_snapshot(self):
        subject = self.content.subject
        if self.channel.value == "email":
            if isinstance(subject, NotApplicable):
                raise ValueError("El asunto sí aplica a email.")
        elif not isinstance(subject, NotApplicable) or subject.reason != "channel_without_subject":
            raise ValueError("El asunto solo aplica a email.")
        urls = self.urls.value if isinstance(self.urls, Available) else []
        evidence = self.evidence.value if isinstance(self.evidence, Available) else []
        if any(item.content_version != self.content_version for item in [*urls, *evidence]):
            raise ValueError("Las observaciones deben corresponder a la versión vigente.")
        ids = {item.id for item in urls}
        if len(ids) != len(urls) or any(item.kind == "url" and item.target not in ids for item in evidence):
            raise ValueError("Referencia a URL inválida.")
        return self


class TextSnapshot(Snapshot):
    input_type: Literal["text"] = "text"

    @model_validator(mode="after")
    def manual_input(self):
        field = self.content.confirmed_text
        if not isinstance(field, NotApplicable) or field.reason != "input_without_ocr":
            raise ValueError("La confirmación OCR no aplica al texto manual.")
        if self.channel.provenance.origin != "user_input":
            raise ValueError("El canal manual debe ser declarado.")
        source = self.content.original_text.provenance.sources[0]
        if (self.original.content_version != self.content_version or source.content_version != self.content_version
                or source.artifact_id != self.original.artifact_id):
            raise ValueError("La versión de la entrada manual no coincide.")
        _validate_sources(self, self.content.original_text.provenance.sources[0])
        return self


class ImageSnapshot(Snapshot):
    input_type: Literal["image"] = "image"
    ocr: ConfirmedOcr

    @model_validator(mode="after")
    def confirmed_input(self):
        if not isinstance(self.content.confirmed_text, Available) or self.channel.provenance.origin != "ocr_confirmed":
            raise ValueError("La imagen requiere transcripción y canal confirmados.")
        if self.ocr.confirmed_version != self.content_version or self.ocr.draft_version >= self.content_version:
            raise ValueError("Las versiones OCR no coinciden.")
        _check_attempt_source(self.original, self.content.original_text, self.ocr)
        _validate_sources(self, self.content.confirmed_text.provenance.sources[0], capture=self.ocr)
        return self
