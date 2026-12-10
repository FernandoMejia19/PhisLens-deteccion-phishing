from __future__ import annotations

import hashlib
import json
from pathlib import Path

import joblib
import nbformat
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
EXPERIMENT_ROOT = ROOT / "notebooks" / "modelado-experimental"


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def test_grouped_splits_are_complete_and_disjoint() -> None:
    for task, expected_records in (("binary", 8042), ("types", 5598)):
        folder = EXPERIMENT_ROOT / "splits" / task
        parts = {
            split: pd.read_csv(folder / f"{split}.csv", low_memory=False)
            for split in ("train", "validation", "test")
        }
        assert sum(len(frame) for frame in parts.values()) == expected_records
        assert set(parts["train"]["related_group_id"]).isdisjoint(parts["validation"]["related_group_id"])
        assert set(parts["train"]["related_group_id"]).isdisjoint(parts["test"]["related_group_id"])
        assert set(parts["validation"]["related_group_id"]).isdisjoint(parts["test"]["related_group_id"])
        for frame in parts.values():
            assert frame["id"].is_unique
            assert frame["split"].nunique() == 1


def test_validation_compares_required_algorithms_and_ablations() -> None:
    required = {"logistic_regression", "multinomial_nb", "linear_svm", "random_forest"}
    for task in ("binary", "types"):
        metrics = pd.read_csv(
            EXPERIMENT_ROOT / "reports" / "metrics" / f"{task}_validation_metrics.csv"
        )
        assert required.issubset(set(metrics["algorithm"]))
        assert {True, False}.issubset(set(metrics["include_structural"]))
        assert metrics["candidate"].is_unique
        assert metrics["pr_auc"].between(0, 1.000001).all()
        assert metrics["macro_f1"].between(0, 1).all()


def test_saved_pipelines_match_test_predictions_and_metadata() -> None:
    for task in ("binary", "types"):
        artifact = EXPERIMENT_ROOT / "artifacts" / f"{task}_best_pipeline.joblib"
        metadata = json.loads(
            (EXPERIMENT_ROOT / "artifacts" / f"{task}_best_pipeline.json").read_text(encoding="utf-8")
        )
        assert file_hash(artifact) == metadata["artifact_sha256"]
        assert metadata["source_or_ids_used_as_features"] is False
        model = joblib.load(artifact)
        test = pd.read_csv(EXPERIMENT_ROOT / "splits" / task / "test.csv", low_memory=False).head(25)
        test["subject"] = test["subject"].fillna("").astype(str)
        test["message"] = test["message"].fillna("").astype(str)
        test["model_text"] = "ASUNTO " + test["subject"] + "\nMENSAJE " + test["message"]
        predicted = model.predict(test)
        saved = pd.read_csv(
            EXPERIMENT_ROOT / "reports" / "error_analysis" / f"{task}_test_predictions.csv"
        ).head(25)
        assert predicted.astype(str).tolist() == saved["y_pred"].astype(str).tolist()


def test_report_notebook_is_executed_without_errors() -> None:
    notebook = nbformat.read(
        EXPERIMENT_ROOT / "reports" / "03_resultados_modelos.ipynb",
        as_version=4,
    )
    code_cells = [cell for cell in notebook.cells if cell.cell_type == "code"]
    assert len(code_cells) >= 10
    assert all(cell.execution_count is not None for cell in code_cells)
    assert not any(
        output.output_type == "error"
        for cell in code_cells
        for output in cell.get("outputs", [])
    )
