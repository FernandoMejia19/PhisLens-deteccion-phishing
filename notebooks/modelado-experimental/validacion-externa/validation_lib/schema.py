from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
import re

import pandas as pd


REQUIRED_COLUMNS = [
    "record_id", "subject_original", "text_original", "reference_transcription",
    "verified_label", "channel", "capture_type", "attack_type", "language",
    "source_name", "provenance_type", "passed_ocr", "subject_ocr", "text_ocr",
    "ocr_engine", "ocr_engine_version", "transformations_applied",
    "label_verification_status", "label_verification_method", "label_evidence_type",
    "label_evidence_reference", "verifier_1_id", "verifier_1_label",
    "verifier_1_reviewed_at", "verifier_2_id", "verifier_2_label",
    "verifier_2_reviewed_at", "label_verified_at", "source_reference",
    "collection_date", "capture_reference", "capture_sha256", "notes",
]

CHANNELS = {"email", "sms", "whatsapp", "other", "unknown"}
CAPTURE_TYPES = {"native_text", "pasted_text", "screenshot", "photo", "image_file", "other"}
IMAGE_CAPTURE_TYPES = {"screenshot", "photo", "image_file"}
ATTACK_TYPES = {
    "credential_phishing", "payment_fraud", "account_takeover", "malware_delivery",
    "impersonation", "other", "unknown",
}
PROVENANCE_TYPES = {
    "recipient_submission", "institutional_incident", "public_report",
    "organization_confirmation", "other", "unknown",
}
EVIDENCE_TYPES = {
    "official_confirmation", "security_report", "header_analysis", "domain_analysis",
    "incident_documentation", "other", "unknown",
}
VERIFICATION_STATES = {"pending", "verified", "ambiguous", "rejected"}
TRUE_VALUES = {"true", "1", "yes", "si", "sí"}
FALSE_VALUES = {"false", "0", "no"}
MODEL_EVIDENCE_TOKENS = {
    "b3", "modelo", "model", "prediccion", "predicción", "prediction",
    "score", "inferencia", "inference",
}
SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")
DATETIME_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$"
)


@dataclass
class ValidationResult:
    status: str
    normalized: pd.DataFrame
    issues: pd.DataFrame

    @property
    def valid(self) -> bool:
        return self.status == "valid"


def parse_bool(value: object) -> bool | None:
    normalized = str(value).strip().casefold()
    if normalized in TRUE_VALUES:
        return True
    if normalized in FALSE_VALUES:
        return False
    return None


def parse_optional_label(value: object) -> int | None:
    normalized = str(value).strip()
    if not normalized:
        return None
    if normalized in {"0", "1"}:
        return int(normalized)
    return None


def valid_datetime(value: object) -> bool:
    raw = str(value).strip()
    if not DATETIME_RE.fullmatch(raw):
        return False
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return parsed.tzinfo is not None and parsed.utcoffset() is not None
    except ValueError:
        return False


def validate_external_corpus(frame: pd.DataFrame, require_both_classes: bool = False) -> ValidationResult:
    issues: list[dict[str, object]] = []

    def add(record_id: object, severity: str, code: str, column: str, detail: str) -> None:
        issues.append({
            "record_id": "" if record_id is None else str(record_id),
            "severity": severity,
            "code": code,
            "column": column,
            "detail": detail,
        })

    missing_columns = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    for column in missing_columns:
        add("*", "error", "missing_column", column, "Columna obligatoria ausente")
    if missing_columns:
        return ValidationResult("invalid", frame.copy(), pd.DataFrame(issues))
    if frame.empty:
        add("*", "pending", "empty_corpus", "*", "No se proporcionaron registros externos")
        return ValidationResult("pending", frame.copy(), pd.DataFrame(issues))

    work = frame.copy()
    for column in REQUIRED_COLUMNS:
        work[column] = work[column].fillna("")
    work["record_id"] = work["record_id"].astype(str).str.strip()

    parsed_labels: list[int | None] = []
    verifier_1_labels: list[int | None] = []
    verifier_2_labels: list[int | None] = []
    passed_ocr_values: list[bool | None] = []
    input_ready_values: list[bool] = []

    for index, row in work.iterrows():
        record_id = row["record_id"] or f"row:{index + 2}"
        state = str(row["label_verification_status"]).strip().casefold()
        channel = str(row["channel"]).strip().casefold()
        capture_type = str(row["capture_type"]).strip().casefold()
        attack_type = str(row["attack_type"]).strip().casefold()
        provenance_type = str(row["provenance_type"]).strip().casefold()
        evidence_type = str(row["label_evidence_type"]).strip().casefold()
        label = parse_optional_label(row["verified_label"])
        verifier_1_label = parse_optional_label(row["verifier_1_label"])
        verifier_2_label = parse_optional_label(row["verifier_2_label"])
        passed_ocr = parse_bool(row["passed_ocr"])
        parsed_labels.append(label)
        verifier_1_labels.append(verifier_1_label)
        verifier_2_labels.append(verifier_2_label)
        passed_ocr_values.append(passed_ocr)

        if not row["record_id"]:
            add(record_id, "error", "missing_value", "record_id", "Identificador interno obligatorio")
        for column in (
            "channel", "capture_type", "attack_type", "language", "source_name", "provenance_type",
            "transformations_applied", "label_verification_status", "source_reference", "collection_date",
        ):
            if not str(row[column]).strip():
                add(record_id, "error", "missing_value", column, "Valor obligatorio")

        enumerations = (
            ("channel", channel, CHANNELS),
            ("capture_type", capture_type, CAPTURE_TYPES),
            ("attack_type", attack_type, ATTACK_TYPES),
            ("provenance_type", provenance_type, PROVENANCE_TYPES),
            ("label_verification_status", state, VERIFICATION_STATES),
        )
        for column, value, allowed in enumerations:
            if value not in allowed:
                add(record_id, "error", "invalid_enum", column, f"Valores permitidos: {sorted(allowed)}")
        if evidence_type and evidence_type not in EVIDENCE_TYPES:
            add(record_id, "error", "invalid_enum", "label_evidence_type", f"Valores permitidos: {sorted(EVIDENCE_TYPES)}")

        raw_label = str(row["verified_label"]).strip()
        if raw_label and label is None:
            add(record_id, "error", "invalid_label", "verified_label", "Use 0, 1 o vacío")
        for column, raw_value, parsed in (
            ("verifier_1_label", row["verifier_1_label"], verifier_1_label),
            ("verifier_2_label", row["verifier_2_label"], verifier_2_label),
        ):
            if str(raw_value).strip() and parsed is None:
                add(record_id, "error", "invalid_label", column, "Use 0, 1 o vacío")

        if state == "verified":
            if label is None:
                add(record_id, "error", "missing_verified_label", "verified_label", "Un registro verified requiere 0 o 1")
            for column in (
                "label_verification_method", "label_evidence_type", "label_evidence_reference",
                "verifier_1_id", "verifier_1_label", "verifier_1_reviewed_at", "label_verified_at",
            ):
                if not str(row[column]).strip():
                    add(record_id, "error", "missing_verification_value", column, "Obligatorio cuando el estado es verified")
            if evidence_type == "unknown":
                add(record_id, "error", "insufficient_evidence", "label_evidence_type", "Un registro verified no puede usar evidencia unknown")
            if verifier_1_label is not None and label is not None and verifier_1_label != label:
                add(record_id, "error", "verifier_disagrees_with_final", "verifier_1_label", "No coincide con verified_label")
        elif label is not None or raw_label:
            add(record_id, "error", "label_for_unverified_record", "verified_label", "Debe quedar vacío salvo en estado verified")

        verification_text = " ".join([
            str(row["label_verification_method"]), str(row["label_evidence_type"]),
            str(row["label_evidence_reference"]),
        ]).casefold()
        if any(token in verification_text for token in MODEL_EVIDENCE_TOKENS):
            add(record_id, "error", "model_used_as_label_evidence", "label_verification_method", "B3 o sus predicciones no pueden generar la etiqueta")

        verifier_2_values = [
            str(row["verifier_2_id"]).strip(), str(row["verifier_2_label"]).strip(),
            str(row["verifier_2_reviewed_at"]).strip(),
        ]
        if any(verifier_2_values) and not all(verifier_2_values):
            add(record_id, "error", "incomplete_second_review", "verifier_2_id", "La segunda revisión debe incluir ID, etiqueta y fecha")
        if all(verifier_2_values):
            if not str(row["verifier_1_id"]).strip() or verifier_1_label is None:
                add(record_id, "error", "missing_first_review", "verifier_1_id", "No puede existir segunda revisión sin la primera")
            elif verifier_1_label == verifier_2_label:
                if state != "verified" or label != verifier_1_label:
                    add(record_id, "error", "unresolved_agreement", "label_verification_status", "Dos revisores coincidentes requieren estado verified y la misma etiqueta final")
            elif state != "ambiguous":
                add(record_id, "error", "unresolved_disagreement", "label_verification_status", "Dos revisores discrepantes requieren estado ambiguous")

        for column in ("verifier_1_reviewed_at", "verifier_2_reviewed_at", "label_verified_at"):
            value = str(row[column]).strip()
            if value and not valid_datetime(value):
                add(record_id, "error", "invalid_datetime", column, "Use fecha y hora ISO 8601")
        collection_date = str(row["collection_date"]).strip()
        if collection_date:
            try:
                date.fromisoformat(collection_date)
            except ValueError:
                add(record_id, "error", "invalid_date", "collection_date", "Use fecha ISO 8601 YYYY-MM-DD")

        if passed_ocr is None:
            add(record_id, "error", "invalid_boolean", "passed_ocr", "Use true o false")
        image_capture = capture_type in IMAGE_CAPTURE_TYPES
        if image_capture:
            for column in ("capture_reference", "capture_sha256", "reference_transcription"):
                if not str(row[column]).strip():
                    add(record_id, "error", "missing_capture_value", column, "Obligatorio para capturas e imágenes")
            capture_hash = str(row["capture_sha256"]).strip()
            if capture_hash and not SHA256_RE.fullmatch(capture_hash):
                add(record_id, "error", "invalid_sha256", "capture_sha256", "Debe contener 64 caracteres hexadecimales")
        elif not str(row["text_original"]).strip():
            add(record_id, "error", "missing_text", "text_original", "Las entradas textuales requieren el texto original")

        if passed_ocr is True:
            if not image_capture:
                add(record_id, "error", "ocr_without_image", "passed_ocr", "OCR solo corresponde a screenshot, photo o image_file")
            for column in ("text_ocr", "ocr_engine", "ocr_engine_version"):
                if not str(row[column]).strip():
                    add(record_id, "error", "missing_ocr_value", column, "Obligatorio cuando passed_ocr=true")

        input_ready = bool(
            (passed_ocr is True and str(row["text_ocr"]).strip())
            or (not image_capture and str(row["text_original"]).strip())
        )
        input_ready_values.append(input_ready)
        if state == "verified" and not input_ready:
            add(record_id, "warning", "not_ready_for_inference", "passed_ocr", "Registro verificado pero todavía sin entrada reproducible para B3")

    duplicated = work["record_id"].duplicated(keep=False)
    for record_id in work.loc[duplicated, "record_id"].unique():
        add(record_id, "error", "duplicate_id", "record_id", "Identificador repetido")

    work["passed_ocr"] = pd.Series(passed_ocr_values, index=work.index, dtype="boolean")
    work["verified_label"] = pd.Series(parsed_labels, index=work.index, dtype="Int64")
    work["verifier_1_label"] = pd.Series(verifier_1_labels, index=work.index, dtype="Int64")
    work["verifier_2_label"] = pd.Series(verifier_2_labels, index=work.index, dtype="Int64")
    work["evaluated_text_source"] = work["passed_ocr"].map({True: "ocr", False: "original"})
    work["evaluation_subject"] = work["subject_original"]
    work.loc[work["passed_ocr"].eq(True), "evaluation_subject"] = work.loc[work["passed_ocr"].eq(True), "subject_ocr"]
    work["evaluation_text"] = work["text_original"]
    work.loc[work["passed_ocr"].eq(True), "evaluation_text"] = work.loc[work["passed_ocr"].eq(True), "text_ocr"]
    work["verification_count"] = (
        work["verifier_1_id"].astype(str).str.strip().ne("").astype(int)
        + work["verifier_2_id"].astype(str).str.strip().ne("").astype(int)
    )

    issues_frame = pd.DataFrame(issues, columns=["record_id", "severity", "code", "column", "detail"])
    error_ids = set(issues_frame.loc[issues_frame["severity"].eq("error"), "record_id"])
    work["evaluation_eligible"] = [
        str(row["label_verification_status"]).strip().casefold() == "verified"
        and parsed_labels[position] in {0, 1}
        and input_ready_values[position]
        and str(row["record_id"]) not in error_ids
        for position, (_, row) in enumerate(work.iterrows())
    ]

    if require_both_classes:
        eligible_labels = set(work.loc[work["evaluation_eligible"], "verified_label"].dropna().astype(int))
        if eligible_labels != {0, 1}:
            add("*", "error", "missing_class", "verified_label", "La evaluación requiere registros elegibles de clases 0 y 1")
            issues_frame = pd.DataFrame(issues, columns=["record_id", "severity", "code", "column", "detail"])

    status = "invalid" if issues_frame["severity"].eq("error").any() else "valid"
    return ValidationResult(status, work, issues_frame)
