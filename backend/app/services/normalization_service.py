"""Normalize supported inputs and project them to the existing analysis services."""
from __future__ import annotations

from datetime import datetime, timezone
import re
from uuid import uuid4

from pydantic import ValidationError

from backend.app.core.exceptions import PhisLensError
from backend.app.schemas import normalized as n
from backend.app.services.multilayer_analysis_service import CONTACT_EMAIL, analyze_effective, email_header


QUOTED_NAME = re.compile(
    r"(?m)(?:^|[.!?][ \t]+)[ \t]*(?:(?:de|from|remitente):[ \t]*)?"
    r"([^<>@.!?\r\n]+?)[ \t]+<" + CONTACT_EMAIL.pattern + r">", re.I
)
BODY = re.compile(r"(?im)^[ \t]*(?:mensaje|cuerpo(?: del correo)?|email body)[ \t]*:[ \t]*")
LEGACY_SUBJECT_WARNING = "El asunto separado se omitió porque no corresponde a un email confirmado."


def source(artifact, path="text", *, span=None):
    locator = n.FieldLocation(path=path)
    if span is not None:
        locator = n.TextLocation(path=path, start=span[0], end=span[1])
    return n.SourceRef(**artifact.model_dump(), locator=locator)


def provenance(artifact, origin, path="text", *, method=None, span=None):
    return n.Provenance(origin=origin, method=method, sources=[source(artifact, path, span=span)])


def validate_subject(subject: str, channel: n.Channel) -> None:
    if channel != "email" and subject.strip():
        raise PhisLensError("El asunto solo corresponde al canal email.", status_code=422,
                            code="subject_not_applicable")


def email_parts(text: str):
    fields = email_header(text)
    subject = next((field for field in fields if field.label in {"asunto", "subject"}), None)
    rest = text[fields[-1].end if fields else 0:].lstrip()
    body_marker = BODY.match(rest)
    return (rest[body_marker.end():] if body_marker else rest).strip(), subject


def without_subject_headers(text):
    parts = []
    cursor = 0
    for field in email_header(text):
        if field.label in {"asunto", "subject"}:
            parts.append(text[cursor:field.start])
            cursor = field.end
    parts.append(text[cursor:])
    return "".join(parts)


def normalize_content(text, channel, subject, subject_sent, artifact, origin, *, original=None):
    validate_subject(subject, channel)
    body = text.strip()
    effective_subject = n.NotApplicable(reason="channel_without_subject")
    if channel == "email":
        body, header = email_parts(text)
        if subject.strip():
            effective_subject = n.Available(value=subject.strip(), provenance=provenance(artifact, origin, "subject"))
        elif subject_sent:
            effective_subject = n.NotProvided(reason="cleared", provenance=provenance(artifact, origin, "subject"))
        elif header and header.value.strip():
            value = header.value.strip()
            start = header.value_start
            effective_subject = n.Available(value=value, provenance=provenance(
                artifact, "parser_extraction", method="email_subject_header", span=(start, start + len(value))))
        else:
            effective_subject = n.NotProvided(reason="omitted" if origin == "user_input" else "not_detected")
    if not body:
        raise PhisLensError("El cuerpo del mensaje no puede estar vacío.", status_code=422, code="invalid_text")
    text_field = n.Available(value=text, provenance=provenance(artifact, origin))
    return n.Content(subject=effective_subject, body=n.Available(value=body, provenance=text_field.provenance),
                     original_text=original if original is not None else text_field,
                     confirmed_text=text_field if original is not None else n.NotApplicable(reason="input_without_ocr"),
                     language=n.NotProvided(reason="not_attempted"))


def _subject_value(content: n.Content) -> str | None:
    if isinstance(content.subject, n.Available):
        return content.subject.value
    return None


def build_draft(analysis_id, extracted, details, document_type, suggested_subject, warnings, width, height,
                *, created_at: datetime, version: int, previous: n.OcrDraft | None):
    attempt_source = n.ArtifactRef(artifact_id=uuid4().hex, content_version=version)
    original = previous.original if previous else attempt_source
    text_provenance = provenance(attempt_source, "ocr_original")
    regions_source = provenance(attempt_source, "ocr_original", "regions")
    confidence_source = provenance(attempt_source, "ocr_original", "confidence")
    regions = n.NotProvided(reason="not_detected")
    if isinstance(details.get("regions"), list):
        try:
            values = [n.Region(id=uuid4().hex, **region) for region in details["regions"]]
            if any(region.x_max > width or region.y_max > height for region in values):
                raise ValueError("Región fuera de la captura.")
            regions = n.Available(value=values, provenance=regions_source)
        except (ValidationError, TypeError, ValueError):
            regions = n.ExtractionFailed(reason="ocr_failed", provenance=regions_source)
    confidence = n.NotProvided(reason="not_detected")
    if (value := details.get("mean_confidence")) is not None:
        confidence = n.Available(value=value, provenance=confidence_source)
    detected = (n.Available(value=document_type, provenance=text_provenance)
                if document_type in {"email", "whatsapp", "sms"} else n.NotProvided(reason="not_detected"))
    suggestion = (n.Available(value=suggested_subject, provenance=provenance(
        attempt_source, "parser_extraction", method="ocr_email_subject"))
        if document_type == "email" and suggested_subject.strip() else n.NotProvided(reason="not_detected"))
    return n.OcrDraft(analysis_id=analysis_id, created_at=created_at, content_version=version,
                      original=original, content=n.DraftContent(
                          original_text=n.Available(value=extracted, provenance=text_provenance),
                          confirmed_text=n.NotProvided(reason="not_confirmed")),
                      ocr=n.OcrCapture(session_id=uuid4().hex, attempt_id=uuid4().hex,
                                       attempt=previous.ocr.attempt + 1 if previous else 1, draft_version=version,
                                       detected_channel=detected, suggested_subject=suggestion, confidence=confidence,
                                       regions=regions, width=width, height=height, warnings=warnings))


def _identity(sender, channel, artifact):
    checked = provenance(artifact, "parser_extraction", method="labeled_sender")
    domain_source = provenance(artifact, "parser_extraction", method="email_domain")
    na = n.NotApplicable(reason="channel_without_sender_field")

    def extracted(value, origin=checked):
        if value and str(value).strip():
            return n.Available(value=str(value), provenance=origin)
        return n.NotProvided(reason="not_detected", provenance=origin)

    if channel == "email":
        address = sender.get("email")
        email_source = provenance(artifact, "parser_extraction", method="labeled_sender", span=sender.get("email_span"))
        name_source = provenance(artifact, "parser_extraction", method="labeled_sender", span=sender.get("name_span"))
        if sender.get("attribution") == "ambiguous":
            absent = n.NotProvided(reason="ambiguous_attribution", provenance=checked)
            return n.Identity(email=absent, display_name=absent, phone=na, domain=absent)
        display_name = extracted(sender.get("display_name") if address else None, name_source)
        if sender.get("name_attribution") == "ambiguous":
            display_name = n.NotProvided(reason="ambiguous_attribution", provenance=checked)
        return n.Identity(email=extracted(address, email_source), display_name=display_name,
                          phone=na, domain=extracted(sender.get("domain"), domain_source))
    if channel in {"sms", "whatsapp"}:
        return n.Identity(email=na, display_name=extracted(sender.get("display_name")) if channel == "whatsapp" else na,
                          phone=extracted(sender.get("original_number")), domain=na)
    return n.Identity(email=na, display_name=na, phone=na, domain=na)


def _observations(items, content, text, artifact):
    observations = []
    evidence = []
    body = content.body.value
    body_start = text.rfind(body)
    inspected = provenance(artifact, "parser_extraction", method="url_inspection")
    for item in items:
        literal = item["original_url"]
        subject = _subject_value(content)
        if subject and literal in subject:
            parent = content.subject.provenance.sources[0].locator
            start = subject.index(literal)
            span = (parent.start + start, parent.start + start + len(literal)) if isinstance(parent, n.TextLocation) else None
            found = provenance(artifact, "parser_extraction", parent.path, method="url_inspection", span=span)
        else:
            offset = body.find(literal)
            span = None
            if body_start >= 0 and offset >= 0:
                start = body_start + offset
                span = (start, start + len(literal))
            found = provenance(artifact, "parser_extraction", method="url_inspection", span=span)
        normalized = item.get("query_url") if item.get("eligible") else None
        normalized_value = (n.Available(value=normalized, provenance=found) if normalized else
                            n.ExtractionFailed(reason="ambiguous_normalization", provenance=found))
        observation = n.UrlObservation(id=uuid4().hex, content_version=artifact.content_version,
                                       original=literal, normalized=normalized_value, provenance=found,
                                       extraction="extracted" if normalized else "ambiguous")
        observations.append(observation)
        evidence.append(n.Evidence(id=uuid4().hex, content_version=artifact.content_version,
                                   kind="url", target=observation.id, provenance=found))
    return (n.Available(value=observations, provenance=inspected),
            n.Available(value=evidence, provenance=inspected))


def _contact_evidence(sender, body, text, artifact):
    def evidence(field, value, span, method):
        return n.SenderEvidence(id=uuid4().hex, content_version=artifact.content_version,
                                field=field, value=value, provenance=provenance(
                                    artifact, "parser_extraction", method=method, span=span))

    for candidate in sender.get("email_candidates", []):
        yield evidence("email", candidate["value"], candidate["span"], "ambiguous_header_candidate")

    start = text.rfind(body)
    for field, pattern, group in (("email", CONTACT_EMAIL, 0), ("display_name", QUOTED_NAME, 1)):
        for match in pattern.finditer(body):
            literal = match[group]
            value = literal.strip()
            if value:
                offset = start + match.start(group) + len(literal) - len(literal.lstrip())
                span = (offset, offset + len(value)) if start >= 0 else None
                yield evidence(field, value, span, "cited_contact")


def _run(content, text, channel):
    subject = _subject_value(content)
    extraction_text = without_subject_headers(text) if channel == "email" else text
    return analyze_effective(subject, content.body.value, channel, message=text,
                             url_text="\n".join(part for part in (subject, content.body.value) if part),
                             extraction_text=extraction_text)


def _snapshot_fields(result, content, request_text, channel, artifact, origin, original):
    urls, evidence = _observations(result["multilayer"]["urls"]["items"], content, request_text, artifact)
    sender = result["multilayer"]["sender"]
    if channel == "email":
        evidence.value.extend(_contact_evidence(sender, content.body.value, request_text, artifact))
    results = n.Results(**{key: result[key] for key in n.Results.model_fields})
    return dict(content_version=artifact.content_version, original=original, content=content,
                channel=n.Available(value=channel, provenance=provenance(artifact, origin, "channel")),
                urls=urls, evidence=evidence, results=results,
                identity=_identity(sender, channel, artifact))


def analyze_normalized_text(payload):
    artifact = n.ArtifactRef(artifact_id=uuid4().hex, content_version=1)
    content = normalize_content(payload.message, payload.source_type, payload.subject,
                                "subject" in payload.model_fields_set, artifact, "user_input")
    result = _run(content, payload.message, payload.source_type)
    return n.TextSnapshot(analysis_id=result["analysis_id"], created_at=datetime.now(timezone.utc),
                          **_snapshot_fields(result, content, payload.message, payload.source_type,
                                             artifact, "user_input", artifact))


def confirm_normalized_image(payload, draft):
    artifact = n.ArtifactRef(artifact_id=uuid4().hex, content_version=payload.expected_content_version + 1)
    content = normalize_content(payload.confirmed_text, payload.confirmed_channel, payload.subject,
                                "subject" in payload.model_fields_set, artifact, "ocr_confirmed",
                                original=draft.content.original_text)
    result = _run(content, payload.confirmed_text, payload.confirmed_channel)
    result["warnings"] = [*draft.ocr.warnings, *result["warnings"]]
    return n.ImageSnapshot(analysis_id=draft.analysis_id, created_at=draft.created_at,
                           ocr=n.ConfirmedOcr(**draft.ocr.model_dump(), confirmed_version=artifact.content_version,
                                              confirmed_at=datetime.now(timezone.utc)),
                           **_snapshot_fields(result, content, payload.confirmed_text, payload.confirmed_channel,
                                              artifact, "ocr_confirmed", draft.original))
