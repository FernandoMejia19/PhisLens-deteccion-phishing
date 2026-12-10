from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

import pandas as pd


REQUIRED_COLUMNS = [
    "record_id",
    "subject_original",
    "text_original",
    "verified_label",
    "channel",
    "source_name",
    "language",
    "capture_type",
    "passed_ocr",
    "subject_ocr",
    "text_ocr",
    "ocr_engine",
    "ocr_engine_version",
    "transformations_applied",
    "label_verification_status",
    "label_verification_method",
    "label_verifier_id",
    "label_verified_at",
    "source_reference",
    "collection_date",
    "message_length_reported",
    "notes",
]

CAPTURE_TYPES = {
    "pasted_text", "email_screenshot", "sms_screenshot",
    "whatsapp_screenshot", "other_screenshot", "other",
}
CHANNELS = {"email", "sms", "whatsapp", "text", "other"}
TRUE_VALUES = {"true", "1", "yes", "si", "sí"}
FALSE_VALUES = {"false", "0", "no"}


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


def validate_external_corpus(frame: pd.DataFrame, require_both_classes: bool = True) -> ValidationResult:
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

    for index, row in work.iterrows():
        record_id = row["record_id"] or f"row:{index + 2}"
        if not row["record_id"]:
            add(record_id, "error", "missing_value", "record_id", "Identificador interno obligatorio")
        if not str(row["text_original"]).strip():
            add(record_id, "error", "missing_value", "text_original", "Texto original obligatorio")
        if str(row["verified_label"]).strip() not in {"0", "1"}:
            add(record_id, "error", "invalid_label", "verified_label", "La etiqueta debe ser 0 o 1")
        if str(row["label_verification_status"]).strip().casefold() != "verified":
            add(record_id, "error", "unverified_label", "label_verification_status", "Se requiere estado verified")
        for column in (
            "channel", "source_name", "language", "capture_type", "transformations_applied",
            "label_verification_method", "label_verifier_id", "label_verified_at", "source_reference",
        ):
            if not str(row[column]).strip():
                add(record_id, "error", "missing_value", column, "Valor obligatorio")
        if str(row["channel"]).strip().casefold() not in CHANNELS:
            add(record_id, "error", "invalid_enum", "channel", f"Valores permitidos: {sorted(CHANNELS)}")
        if str(row["capture_type"]).strip().casefold() not in CAPTURE_TYPES:
            add(record_id, "error", "invalid_enum", "capture_type", f"Valores permitidos: {sorted(CAPTURE_TYPES)}")
        passed_ocr = parse_bool(row["passed_ocr"])
        if passed_ocr is None:
            add(record_id, "error", "invalid_boolean", "passed_ocr", "Use true o false")
        elif passed_ocr:
            for column in ("text_ocr", "ocr_engine", "ocr_engine_version"):
                if not str(row[column]).strip():
                    add(record_id, "error", "missing_ocr_value", column, "Obligatorio cuando passed_ocr=true")
        reported = str(row["message_length_reported"]).strip()
        if reported:
            try:
                if int(float(reported)) < 0:
                    raise ValueError
            except ValueError:
                add(record_id, "error", "invalid_length", "message_length_reported", "Debe ser entero no negativo o vacío")
        verified_at = str(row["label_verified_at"]).strip()
        if verified_at:
            try:
                datetime.fromisoformat(verified_at.replace("Z", "+00:00"))
            except ValueError:
                add(record_id, "error", "invalid_datetime", "label_verified_at", "Use fecha y hora ISO 8601")

    duplicated = work["record_id"].duplicated(keep=False)
    for record_id in work.loc[duplicated, "record_id"].unique():
        add(record_id, "error", "duplicate_id", "record_id", "Identificador repetido")

    parsed_labels = pd.to_numeric(work["verified_label"], errors="coerce")
    if require_both_classes and set(parsed_labels.dropna().astype(int)) != {0, 1}:
        add("*", "error", "missing_class", "verified_label", "La evaluación completa requiere clases 0 y 1")

    passed_values = work["passed_ocr"].map(parse_bool)
    work["passed_ocr"] = passed_values
    work["verified_label"] = parsed_labels.astype("Int64")
    work["evaluated_text_source"] = passed_values.map({True: "ocr", False: "original"})
    work["evaluation_subject"] = work["subject_original"]
    work.loc[passed_values.eq(True), "evaluation_subject"] = work.loc[passed_values.eq(True), "subject_ocr"]
    work["evaluation_text"] = work["text_original"]
    work.loc[passed_values.eq(True), "evaluation_text"] = work.loc[passed_values.eq(True), "text_ocr"]

    issues_frame = pd.DataFrame(issues, columns=["record_id", "severity", "code", "column", "detail"])
    status = "invalid" if (issues_frame.get("severity", pd.Series(dtype=str)) == "error").any() else "valid"
    return ValidationResult(status, work, issues_frame)

