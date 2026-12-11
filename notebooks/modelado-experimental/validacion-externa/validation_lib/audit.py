from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re

import pandas as pd

from .preprocessing import content_hashes
from .schema import IMAGE_CAPTURE_TYPES, ValidationResult, validate_external_corpus


ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = ROOT.parents[2]
MASTER_PATH = PROJECT_ROOT / "notebooks" / "dataset-maestro" / "processed" / "phishing_master_binary_es.csv"
EMAIL_RE = re.compile(r"[\w.+-]+@[\w.-]+")
PRIVATE_URL_RE = re.compile(r"(?i)https?://\S+(?:token|key|auth|session|signature|sig)=")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def duplicate_audit(frame: pd.DataFrame) -> pd.DataFrame:
    master = pd.read_csv(MASTER_PATH, usecols=["exact_group_id", "related_group_id"], low_memory=False)
    exact_counts = master["exact_group_id"].value_counts()
    related_counts = master["related_group_id"].value_counts()
    rows: list[dict[str, object]] = []
    for row in frame.itertuples(index=False):
        capture_type = str(row.capture_type).strip().casefold()
        if capture_type in IMAGE_CAPTURE_TYPES:
            variants = [("reference_transcription", row.subject_original, row.reference_transcription)]
        else:
            variants = [("original", row.subject_original, row.text_original)]
        if row.passed_ocr:
            variants.append(("ocr", row.subject_ocr, row.text_ocr))
        for variant, subject, text in variants:
            hashes = content_hashes(subject, text)
            rows.append({
                "record_id": row.record_id,
                "text_variant": variant,
                **hashes,
                "internal_exact_duplicate": False,
                "internal_related_duplicate": False,
                "master_exact_matches": int(exact_counts.get(hashes["exact_group_id"], 0)),
                "master_related_matches": int(related_counts.get(hashes["related_group_id"], 0)),
            })
    output = pd.DataFrame(rows)
    if output.empty:
        return output
    output["internal_exact_duplicate"] = output.groupby("exact_group_id")["record_id"].transform("nunique").gt(1)
    output["internal_related_duplicate"] = output.groupby("related_group_id")["record_id"].transform("nunique").gt(1)
    output["blocks_independent_evaluation"] = (
        output["internal_exact_duplicate"]
        | output["internal_related_duplicate"]
        | output["master_exact_matches"].gt(0)
        | output["master_related_matches"].gt(0)
    )
    return output


def integrity_audit(frame: pd.DataFrame, evidence_root: Path | None = None) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    root = evidence_root.resolve() if evidence_root else None

    def add(record_id: str, severity: str, code: str, detail: str) -> None:
        rows.append({"record_id": record_id, "severity": severity, "code": code, "detail": detail})

    for row in frame.itertuples(index=False):
        record_id = str(row.record_id)
        references = {
            "source_reference": str(row.source_reference),
            "label_evidence_reference": str(row.label_evidence_reference),
            "capture_reference": str(row.capture_reference),
        }
        for field, value in references.items():
            if EMAIL_RE.search(value) or PRIVATE_URL_RE.search(value):
                add(record_id, "error", "sensitive_reference", f"{field} parece contener datos personales o un URL privado")

        if str(row.capture_type).strip().casefold() not in IMAGE_CAPTURE_TYPES:
            continue
        reference = Path(str(row.capture_reference).strip())
        if reference.is_absolute() or ".." in reference.parts or reference.drive:
            add(record_id, "error", "unsafe_capture_reference", "capture_reference debe ser una ruta relativa bajo el almacén privado")
            continue
        if root is None:
            add(record_id, "warning", "capture_hash_not_checked", "Proporcione --evidence-root para comprobar el archivo y su SHA-256")
            continue
        target = (root / reference).resolve()
        try:
            target.relative_to(root)
        except ValueError:
            add(record_id, "error", "capture_outside_evidence_root", "La referencia sale del almacén privado")
            continue
        if not target.is_file():
            add(record_id, "error", "capture_not_found", "No se encontró la captura bajo evidence-root")
            continue
        if sha256(target).casefold() != str(row.capture_sha256).strip().casefold():
            add(record_id, "error", "capture_hash_mismatch", "El SHA-256 no coincide con la captura")
        else:
            add(record_id, "info", "capture_hash_verified", "La captura existe y su SHA-256 coincide")
    return pd.DataFrame(rows, columns=["record_id", "severity", "code", "detail"])


def write_empty_duplicate_audit(path: Path) -> None:
    pd.DataFrame(columns=[
        "record_id", "text_variant", "exact_group_id", "related_group_id", "text_sha256",
        "internal_exact_duplicate", "internal_related_duplicate", "master_exact_matches",
        "master_related_matches", "blocks_independent_evaluation",
    ]).to_csv(path, index=False, encoding="utf-8")


def audit_external_corpus(
    frame: pd.DataFrame,
    output_dir: Path,
    evidence_root: Path | None = None,
) -> dict[str, object]:
    output_dir.mkdir(parents=True, exist_ok=True)
    validation: ValidationResult = validate_external_corpus(frame, require_both_classes=False)
    validation.issues.to_csv(output_dir / "auditoria_esquema.csv", index=False, encoding="utf-8")

    if validation.status in {"pending", "invalid"}:
        write_empty_duplicate_audit(output_dir / "auditoria_duplicados.csv")
        pd.DataFrame(columns=["record_id", "severity", "code", "detail"]).to_csv(
            output_dir / "auditoria_integridad.csv", index=False, encoding="utf-8"
        )
        status = {
            "status": validation.status,
            "audit_completed": validation.status == "invalid",
            "model_loaded": False,
            "predictions_calculated": False,
            "metrics_calculated": False,
            "reason": "No hay registros" if validation.status == "pending" else "El corpus no supera el esquema",
        }
    else:
        duplicates = duplicate_audit(validation.normalized)
        duplicates.to_csv(output_dir / "auditoria_duplicados.csv", index=False, encoding="utf-8")
        integrity = integrity_audit(validation.normalized, evidence_root=evidence_root)
        integrity.to_csv(output_dir / "auditoria_integridad.csv", index=False, encoding="utf-8")
        duplicate_block = bool(duplicates["blocks_independent_evaluation"].any()) if not duplicates.empty else False
        integrity_error = bool(integrity["severity"].eq("error").any()) if not integrity.empty else False
        needs_review = bool(integrity["severity"].eq("warning").any()) if not integrity.empty else False
        status_name = "blocked" if duplicate_block or integrity_error else "review_required" if needs_review else "passed"
        states = validation.normalized["label_verification_status"].astype(str).str.casefold().value_counts()
        status = {
            "status": status_name,
            "audit_completed": True,
            "records": int(len(validation.normalized)),
            "verified_records": int(states.get("verified", 0)),
            "pending_records": int(states.get("pending", 0)),
            "ambiguous_records": int(states.get("ambiguous", 0)),
            "rejected_records": int(states.get("rejected", 0)),
            "evaluation_eligible_records": int(validation.normalized["evaluation_eligible"].sum()),
            "duplicate_or_master_match": duplicate_block,
            "model_loaded": False,
            "predictions_calculated": False,
            "metrics_calculated": False,
        }
        validation.normalized[[
            "record_id", "label_verification_status", "verification_count", "evaluation_eligible",
        ]].to_csv(output_dir / "resumen_registros.csv", index=False, encoding="utf-8")

    (output_dir / "STATUS_AUDITORIA.json").write_text(
        json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return status
