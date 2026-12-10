from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib
import nbformat
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
PHASE_ROOT = ROOT / "notebooks" / "modelado-experimental" / "robustez-generalizacion"
EXPERIMENT_ROOT = PHASE_ROOT.parent


def test_source_holdouts_have_both_classes_and_disjoint_groups() -> None:
    master = pd.read_csv(
        ROOT / "notebooks" / "dataset-maestro" / "processed" / "phishing_master_binary_es.csv",
        low_memory=False,
    )
    for held_source in ("spaphish_v5", "spearphishmx_v1"):
        evaluation = master.loc[master["source_dataset"].eq(held_source)]
        training = master.loc[master["source_dataset"].ne(held_source)]
        training = training.loc[~training["related_group_id"].isin(evaluation["related_group_id"])]
        assert training["is_phishing"].nunique() == 2
        assert evaluation["is_phishing"].nunique() == 2
        assert set(training["related_group_id"]).isdisjoint(evaluation["related_group_id"])


def test_original_test_is_not_loaded_for_selection() -> None:
    source = (PHASE_ROOT / "src" / "experiments.py").read_text(encoding="utf-8")
    assert 'pd.read_csv(ORIGINAL_SPLITS / "test.csv"' not in source
    summary = json.loads((PHASE_ROOT / "reportes" / "experiment_summary.json").read_text(encoding="utf-8"))
    assert summary["original_test_split_file_loaded"] is False
    assert summary["original_test_used_for_selection"] is False
    assert summary["source_holdout_uses_full_master"] is True


def test_candidate_selection_matches_reported_rule() -> None:
    selection = pd.read_csv(PHASE_ROOT / "metricas" / "candidate_selection.csv")
    selected = selection.loc[selection["selected_for_external_validation"]]
    assert selected["model"].tolist() == ["b3_word_char"]
    assert bool(selected.iloc[0]["eligible"])
    baseline = selection.loc[selection["model"].eq("b1_original")].iloc[0]
    candidate = selected.iloc[0]
    assert candidate["email_recall"] >= baseline["email_recall"]
    assert candidate["long_recall"] >= baseline["long_recall"]
    assert candidate["precision_phishing"] >= baseline["precision_phishing"] - 0.02


def test_candidate_artifact_hash_and_pipeline() -> None:
    sys.path.insert(0, str(PHASE_ROOT))
    artifact = PHASE_ROOT / "modelos" / "candidate_for_external_validation.joblib"
    metadata = json.loads(artifact.with_suffix(".json").read_text(encoding="utf-8"))
    import hashlib
    digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    assert digest == metadata["sha256"]
    model = joblib.load(artifact)
    assert list(model.named_steps) == ["features", "selector", "classifier"]
    assert model.named_steps["selector"].get_support().sum() == 2000


def test_report_notebook_is_executed_without_errors() -> None:
    notebook = nbformat.read(PHASE_ROOT / "reportes" / "04_generalizacion_robustez.ipynb", as_version=4)
    code_cells = [cell for cell in notebook.cells if cell.cell_type == "code"]
    assert len(code_cells) >= 8
    assert all(cell.execution_count is not None for cell in code_cells)
    assert not any(
        output.output_type == "error"
        for cell in code_cells
        for output in cell.get("outputs", [])
    )

