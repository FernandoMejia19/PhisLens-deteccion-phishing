from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import nbformat
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ROOT = PROJECT_ROOT / "notebooks" / "modelado-experimental" / "validacion-externa"
sys.path.insert(0, str(ROOT))

import validation_lib.audit as audit_module  # noqa: E402
from validation_lib.audit import audit_external_corpus  # noqa: E402
from validation_lib.preprocessing import MODEL_INPUT_COLUMNS, content_hashes, prepare_model_frame  # noqa: E402
from validation_lib.schema import REQUIRED_COLUMNS, valid_datetime, validate_external_corpus  # noqa: E402


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def base_row() -> dict[str, object]:
    row = {column: "" for column in REQUIRED_COLUMNS}
    row.update({
        "record_id": "UNIT-TEST-001",
        "text_original": "Mensaje sintético exclusivo para comprobar el esquema.",
        "channel": "sms",
        "capture_type": "pasted_text",
        "attack_type": "unknown",
        "language": "es",
        "source_name": "unit_test_source",
        "provenance_type": "unknown",
        "passed_ocr": "false",
        "transformations_applied": "none",
        "label_verification_status": "pending",
        "source_reference": "SOURCE-UNIT-001",
        "collection_date": "2026-12-10",
    })
    return row


def verified_row(label: int = 1) -> dict[str, object]:
    row = base_row()
    row.update({
        "verified_label": str(label),
        "label_verification_status": "verified",
        "label_verification_method": "manual_evidence_review",
        "label_evidence_type": "security_report",
        "label_evidence_reference": "EVIDENCE-UNIT-001",
        "verifier_1_id": "VERIFIER-UNIT-1",
        "verifier_1_label": str(label),
        "verifier_1_reviewed_at": "2026-12-10T09:00:00-05:00",
        "label_verified_at": "2026-12-10T09:05:00-05:00",
    })
    return row


def image_row(capture_reference: str, capture_sha256: str) -> dict[str, object]:
    row = verified_row()
    row.update({
        "capture_type": "screenshot",
        "text_original": "",
        "reference_transcription": "Transcripción sintética de referencia.",
        "capture_reference": capture_reference,
        "capture_sha256": capture_sha256,
        "passed_ocr": "true",
        "text_ocr": "Transcripcion sintetica de referencia.",
        "ocr_engine": "unit_test_ocr",
        "ocr_engine_version": "1-test",
    })
    return row


def write_synthetic_master(path: Path, subject: str, message: str) -> None:
    hashes = content_hashes(subject, message)
    pd.DataFrame([{
        "exact_group_id": hashes["exact_group_id"],
        "related_group_id": hashes["related_group_id"],
    }]).to_csv(path, index=False)


def test_candidate_is_frozen_and_compatible() -> None:
    candidate = load_module("external_candidate", ROOT / "validation_lib" / "candidate.py")
    lock = json.loads((ROOT / "candidate" / "candidate_lock.json").read_text(encoding="utf-8"))
    assert candidate.sha256(candidate.ARTIFACT_PATH) == lock["artifact_sha256"]
    assert lock["artifact_sha256"] == "7a78487a2ee1e495096001bd8f810e900815b45c6df32defd991f99377545a99"
    assert lock["decision_threshold"] == 0.5
    assert lock["positive_class"] == 1
    checks = pd.read_csv(ROOT / "candidate" / "compatibility_checks.csv")
    assert checks["status"].eq("PASS").all()


def test_template_matches_new_schema_and_removes_reported_length() -> None:
    template = pd.read_csv(ROOT / "esquema" / "corpus_external_template.csv")
    assert template.empty
    assert list(template.columns) == REQUIRED_COLUMNS
    assert "message_length_reported" not in template.columns
    assert {
        "attack_type", "label_evidence_type", "label_evidence_reference", "capture_reference",
        "capture_sha256", "reference_transcription", "provenance_type",
    }.issubset(template.columns)


def test_datetime_requires_time_and_timezone() -> None:
    valid_values = [
        "2026-12-10T09:00:00-05:00",
        "2026-12-10T14:00:00Z",
        "2026-12-10T14:00:00.123456+00:00",
    ]
    invalid_values = [
        "2026-12-10",
        "2026-12-10T09:00:00",
        "2026-12-10 09:00:00-05:00",
        "2026-12-10T25:00:00-05:00",
        "2026-12-10T09:00-05:00",
        "",
    ]
    assert all(valid_datetime(value) for value in valid_values)
    assert not any(valid_datetime(value) for value in invalid_values)


def test_pending_and_ambiguous_records_are_not_eligible() -> None:
    pending = base_row()
    ambiguous = base_row()
    ambiguous.update({
        "record_id": "UNIT-TEST-002",
        "label_verification_status": "ambiguous",
        "verifier_1_id": "VERIFIER-UNIT-1",
        "verifier_1_label": "1",
        "verifier_1_reviewed_at": "2026-12-10T09:00:00-05:00",
        "verifier_2_id": "VERIFIER-UNIT-2",
        "verifier_2_label": "0",
        "verifier_2_reviewed_at": "2026-12-10T09:02:00-05:00",
    })
    result = validate_external_corpus(pd.DataFrame([pending, ambiguous]))
    assert result.status == "valid"
    assert result.normalized["verified_label"].isna().all()
    assert not result.normalized["evaluation_eligible"].any()


def test_verified_record_requires_human_evidence_and_becomes_eligible() -> None:
    result = validate_external_corpus(pd.DataFrame([verified_row()]))
    assert result.status == "valid"
    assert result.normalized.loc[0, "evaluation_eligible"]


def test_prediction_b3_is_rejected_as_labeling_method() -> None:
    model_labeled = verified_row()
    model_labeled["label_verification_method"] = "prediction B3"
    invalid = validate_external_corpus(pd.DataFrame([model_labeled]))
    assert invalid.status == "invalid"
    assert "model_used_as_label_evidence" in set(invalid.issues["code"])


def test_two_reviewers_with_matching_labels_are_verified() -> None:
    agreement = verified_row()
    agreement.update({
        "verifier_2_id": "VERIFIER-UNIT-2",
        "verifier_2_label": "1",
        "verifier_2_reviewed_at": "2026-12-10T09:02:00-05:00",
    })
    result = validate_external_corpus(pd.DataFrame([agreement]))
    assert result.status == "valid"
    assert result.normalized.loc[0, "evaluation_eligible"]


def test_two_reviewers_with_different_labels_require_ambiguous() -> None:
    disagreement = verified_row()
    disagreement.update({
        "verified_label": "",
        "label_verification_status": "ambiguous",
        "verifier_2_id": "VERIFIER-UNIT-2",
        "verifier_2_label": "0",
        "verifier_2_reviewed_at": "2026-12-10T09:02:00-05:00",
        "label_verified_at": "",
    })
    assert validate_external_corpus(pd.DataFrame([disagreement])).status == "valid"
    disagreement["label_verification_status"] = "verified"
    invalid = validate_external_corpus(pd.DataFrame([disagreement]))
    assert invalid.status == "invalid"
    assert "unresolved_disagreement" in set(invalid.issues["code"])


def test_capture_hash_is_checked_without_loading_model(tmp_path: Path, monkeypatch) -> None:
    master = tmp_path / "synthetic-master.csv"
    write_synthetic_master(master, "Asunto maestro sintético", "Contenido maestro sintético")
    monkeypatch.setattr(audit_module, "MASTER_PATH", master)
    evidence_root = tmp_path / "private-evidence"
    capture = evidence_root / "captures" / "unit-test.png"
    capture.parent.mkdir(parents=True)
    capture.write_bytes(b"synthetic image bytes for unit testing")
    row = image_row("captures/unit-test.png", hashlib.sha256(capture.read_bytes()).hexdigest())
    output = tmp_path / "audit-output"
    status = audit_external_corpus(pd.DataFrame([row]), output, evidence_root=evidence_root)
    assert status["model_loaded"] is False
    assert status["predictions_calculated"] is False
    assert status["metrics_calculated"] is False
    integrity = pd.read_csv(output / "auditoria_integridad.csv")
    assert "capture_hash_verified" in set(integrity["code"])
    assert not (output / "metricas.csv").exists()
    assert not (output / "predicciones.csv").exists()


def test_missing_capture_is_blocked(tmp_path: Path, monkeypatch) -> None:
    master = tmp_path / "synthetic-master.csv"
    write_synthetic_master(master, "Asunto maestro sintético", "Contenido maestro sintético")
    monkeypatch.setattr(audit_module, "MASTER_PATH", master)
    row = image_row("captures/missing.png", "0" * 64)
    output = tmp_path / "missing-output"
    status = audit_external_corpus(pd.DataFrame([row]), output, evidence_root=tmp_path / "private-evidence")
    integrity = pd.read_csv(output / "auditoria_integridad.csv")
    assert status["status"] == "blocked"
    assert "capture_not_found" in set(integrity["code"])


def test_incorrect_capture_hash_is_blocked(tmp_path: Path, monkeypatch) -> None:
    master = tmp_path / "synthetic-master.csv"
    write_synthetic_master(master, "Asunto maestro sintético", "Contenido maestro sintético")
    monkeypatch.setattr(audit_module, "MASTER_PATH", master)
    evidence_root = tmp_path / "private-evidence"
    capture = evidence_root / "captures" / "unit-test.png"
    capture.parent.mkdir(parents=True)
    capture.write_bytes(b"synthetic image bytes for mismatch testing")
    row = image_row("captures/unit-test.png", "0" * 64)
    output = tmp_path / "mismatch-output"
    status = audit_external_corpus(pd.DataFrame([row]), output, evidence_root=evidence_root)
    integrity = pd.read_csv(output / "auditoria_integridad.csv")
    assert status["status"] == "blocked"
    assert "capture_hash_mismatch" in set(integrity["code"])


def test_capture_reference_cannot_escape_evidence_root(tmp_path: Path, monkeypatch) -> None:
    master = tmp_path / "synthetic-master.csv"
    write_synthetic_master(master, "Asunto maestro sintético", "Contenido maestro sintético")
    monkeypatch.setattr(audit_module, "MASTER_PATH", master)
    row = image_row("../escape.png", "0" * 64)
    output = tmp_path / "escape-output"
    status = audit_external_corpus(pd.DataFrame([row]), output, evidence_root=tmp_path / "private-evidence")
    integrity = pd.read_csv(output / "auditoria_integridad.csv")
    assert status["status"] == "blocked"
    assert "unsafe_capture_reference" in set(integrity["code"])


def test_duplicate_audit_blocks_repeated_external_messages(tmp_path: Path, monkeypatch) -> None:
    master = tmp_path / "synthetic-master.csv"
    write_synthetic_master(master, "Asunto maestro sintético", "Contenido maestro sintético")
    monkeypatch.setattr(audit_module, "MASTER_PATH", master)
    first = verified_row()
    second = verified_row(label=0)
    second["record_id"] = "UNIT-TEST-002"
    second["verifier_1_label"] = "0"
    second["text_original"] = first["text_original"]
    status = audit_external_corpus(pd.DataFrame([first, second]), tmp_path / "duplicates")
    assert status["status"] == "blocked"
    assert status["duplicate_or_master_match"] is True
    assert status["model_loaded"] is False


def test_normalized_internal_duplicate_is_blocked(tmp_path: Path, monkeypatch) -> None:
    master = tmp_path / "synthetic-master.csv"
    write_synthetic_master(master, "Asunto maestro sintético", "Contenido maestro sintético")
    monkeypatch.setattr(audit_module, "MASTER_PATH", master)
    first = verified_row()
    first["text_original"] = "Visite https://uno.invalid/123 para verificar la cuenta."
    second = verified_row(label=0)
    second.update({
        "record_id": "UNIT-TEST-002",
        "verifier_1_label": "0",
        "text_original": "visite https://dos.invalid/999 para verificar la cuenta.",
    })
    output = tmp_path / "normalized-duplicates"
    status = audit_external_corpus(pd.DataFrame([first, second]), output)
    duplicates = pd.read_csv(output / "auditoria_duplicados.csv")
    assert status["status"] == "blocked"
    assert not duplicates["internal_exact_duplicate"].any()
    assert duplicates["internal_related_duplicate"].all()


def test_exact_match_against_synthetic_master_is_blocked(tmp_path: Path, monkeypatch) -> None:
    subject = "Asunto externo sintético"
    message = "Contenido sintético compartido con el maestro temporal."
    master = tmp_path / "synthetic-master.csv"
    write_synthetic_master(master, subject, message)
    monkeypatch.setattr(audit_module, "MASTER_PATH", master)
    row = verified_row()
    row["subject_original"] = subject
    row["text_original"] = message
    output = tmp_path / "master-match"
    status = audit_external_corpus(pd.DataFrame([row]), output)
    duplicates = pd.read_csv(output / "auditoria_duplicados.csv")
    assert status["status"] == "blocked"
    assert duplicates["master_exact_matches"].max() == 1
    assert duplicates["master_related_matches"].max() == 1


def test_new_metadata_never_enters_model_frame() -> None:
    result = validate_external_corpus(pd.DataFrame([verified_row()]))
    prepared = prepare_model_frame(result.normalized)
    assert list(prepared.columns) == MODEL_INPUT_COLUMNS
    forbidden = {
        "attack_type", "provenance_type", "label_evidence_type", "label_evidence_reference",
        "capture_reference", "capture_sha256", "verified_label", "channel",
    }
    assert forbidden.isdisjoint(prepared.columns)


def test_audit_module_has_no_candidate_or_prediction_dependency() -> None:
    source = (ROOT / "validation_lib" / "audit.py").read_text(encoding="utf-8")
    cli = (ROOT / "audit_external.py").read_text(encoding="utf-8")
    assert "from .candidate" not in source
    assert "joblib" not in source.casefold()
    assert ".predict(" not in source
    assert "validation_lib.evaluator" not in cli


def test_empty_template_remains_pending_without_metrics() -> None:
    status = json.loads((ROOT / "resultados" / "STATUS.json").read_text(encoding="utf-8"))
    metrics = pd.read_csv(ROOT / "resultados" / "metricas.csv")
    assert metrics.empty
    assert status["status"] == "pending"
    assert status["external_validation_completed"] is False
    assert status["metrics_calculated"] is False


def test_evaluation_code_does_not_fit_models() -> None:
    for relative in (
        "audit_external.py", "evaluate_external.py", "freeze_candidate.py",
        "validation_lib/audit.py", "validation_lib/evaluator.py", "validation_lib/candidate.py",
    ):
        source = (ROOT / relative).read_text(encoding="utf-8")
        assert ".fit(" not in source
        assert ".fit_transform(" not in source


def test_notebook_executed_without_errors() -> None:
    notebook = nbformat.read(ROOT / "reportes" / "05_preparacion_validacion_externa.ipynb", as_version=4)
    code_cells = [cell for cell in notebook.cells if cell.cell_type == "code"]
    assert code_cells
    assert all(cell.execution_count is not None for cell in code_cells)
    assert not any(
        output.get("output_type") == "error"
        for cell in code_cells
        for output in cell.get("outputs", [])
    )


def test_manifest_hashes_are_current() -> None:
    manifest = pd.read_csv(ROOT / "reportes" / "manifest_sha256.csv")
    paths = set(manifest["path"])
    assert any(path.endswith("candidate_for_external_validation.joblib") for path in paths)
    assert any(path.endswith("05_preparacion_validacion_externa.ipynb") for path in paths)
    assert not manifest["path"].str.contains("__pycache__|\\.pyc$", regex=True).any()
    for row in manifest.itertuples(index=False):
        path = PROJECT_ROOT / row.path
        assert path.stat().st_size == row.bytes
        assert hashlib.sha256(path.read_bytes()).hexdigest() == row.sha256


def test_independence_detects_partition_leakage_and_master_mismatch() -> None:
    independence = load_module("audit_independence", ROOT / "audit_independence.py")
    columns = ["id", "exact_group_id", "related_group_id"]
    master = pd.DataFrame([("a", "exact-a", "family"), ("b", "exact-b", "family")], columns=columns)
    partitions = {
        "train": master.iloc[:1],
        "validation": pd.DataFrame([("b", "wrong-exact", "family")], columns=columns),
        "test": master.iloc[:1],
    }

    report = independence.audit_partitions(master, partitions)

    assert report["missing_from_partitions"] == report["not_in_master"] == 0
    assert report["group_mismatches_with_master"] == {"train": 0, "validation": 1, "test": 0}
    assert report["overlaps"] == [
        {"left": "train", "right": "validation", "id": 0, "exact_group_id": 0, "related_group_id": 1},
        {"left": "train", "right": "test", "id": 1, "exact_group_id": 1, "related_group_id": 1},
        {"left": "validation", "right": "test", "id": 0, "exact_group_id": 0, "related_group_id": 1},
    ]


def test_independence_reports_approximate_matches_without_exporting_text() -> None:
    independence = load_module("audit_independence", ROOT / "audit_independence.py")
    content = "Caso sintético. La biblioteca del barrio organiza una reunión para preparar los libros del próximo semestre."
    edited = content.replace("barrio", "barrios")
    assert content_hashes("", content)["related_group_id"] != content_hashes("", edited)["related_group_id"]
    screenshot = dict(image_row("unit.png", "a" * 64), record_id="unit-image",
                      reference_transcription=edited, text_ocr=edited)
    external = pd.DataFrame([
        dict(base_row(), record_id="unit-original", text_original=content),
        screenshot,
        dict(base_row(), record_id="unit-short", text_original="Muy breve."),
    ])
    normalized = validate_external_corpus(external).normalized
    master = pd.DataFrame([{"id": "mock-train", "subject": "", "message": content}])

    matches, short_variants = independence.approx_matches(normalized, master, {"mock-train": "train"})

    assert short_variants == 1
    assert set(matches.columns) == set(independence.HIT_COLUMNS)
    assert set(matches["scope"]) == {"external", "train"}
    assert not (matches["record_id"] == matches["match_id"]).any()
    edits = matches.loc[matches["record_id"].eq("unit-image")]
    assert set(edits["variant"]) == {"reference_transcription", "ocr"}
    assert edits["jaccard"].between(independence.THRESHOLD, 1, inclusive="left").all()
    assert content not in matches.to_csv(index=False)
