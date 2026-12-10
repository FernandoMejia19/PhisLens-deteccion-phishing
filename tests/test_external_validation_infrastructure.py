from __future__ import annotations

import importlib.util
import hashlib
import json
from pathlib import Path

import nbformat
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ROOT = PROJECT_ROOT / "notebooks" / "modelado-experimental" / "validacion-externa"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_candidate_is_frozen_and_compatible() -> None:
    candidate = load_module("external_candidate", ROOT / "validation_lib" / "candidate.py")
    lock = json.loads((ROOT / "candidate" / "candidate_lock.json").read_text(encoding="utf-8"))
    assert candidate.sha256(candidate.ARTIFACT_PATH) == lock["artifact_sha256"]
    assert lock["decision_threshold"] == 0.5
    assert lock["positive_class"] == 1
    checks = pd.read_csv(ROOT / "candidate" / "compatibility_checks.csv")
    assert checks["status"].eq("PASS").all()


def test_empty_template_remains_pending_without_metrics() -> None:
    template = pd.read_csv(ROOT / "esquema" / "corpus_external_template.csv")
    status = json.loads((ROOT / "resultados" / "STATUS.json").read_text(encoding="utf-8"))
    metrics = pd.read_csv(ROOT / "resultados" / "metricas.csv")
    duplicates = pd.read_csv(ROOT / "resultados" / "auditoria_duplicados.csv")
    assert template.empty
    assert metrics.empty
    assert duplicates.empty
    assert status["status"] == "pending"
    assert status["external_validation_completed"] is False
    assert status["metrics_calculated"] is False


def test_evaluation_code_does_not_fit_models() -> None:
    for relative in (
        "evaluate_external.py",
        "freeze_candidate.py",
        "validation_lib/evaluator.py",
        "validation_lib/candidate.py",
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


def test_manifest_contains_candidate_and_notebook() -> None:
    manifest = pd.read_csv(ROOT / "reportes" / "manifest_sha256.csv")
    paths = set(manifest["path"])
    assert any(path.endswith("candidate_for_external_validation.joblib") for path in paths)
    assert any(path.endswith("05_preparacion_validacion_externa.ipynb") for path in paths)
    assert manifest["sha256"].str.fullmatch(r"[0-9a-f]{64}").all()
    assert not manifest["path"].str.contains("__pycache__|\\.pyc$", regex=True).any()
    for row in manifest.itertuples(index=False):
        path = PROJECT_ROOT / row.path
        assert path.stat().st_size == row.bytes
        assert hashlib.sha256(path.read_bytes()).hexdigest() == row.sha256
