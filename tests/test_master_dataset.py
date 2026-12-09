from __future__ import annotations

import json
from pathlib import Path

import nbformat
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DATASET_ROOT = ROOT / "notebooks" / "dataset-maestro"


def test_master_manifest_matches_generated_files() -> None:
    manifest = json.loads((DATASET_ROOT / "processed" / "manifest.json").read_text(encoding="utf-8"))
    master = pd.read_csv(
        DATASET_ROOT / "processed" / "phishing_master.csv",
        usecols=["id", "is_phishing", "phishing_type", "label_status", "subject", "message"],
        low_memory=False,
    )
    assert len(master) == manifest["master"]["records"]
    assert master["id"].is_unique
    assert set(master["is_phishing"]) == {0, 1}
    assert not (master["subject"].fillna("").str.strip().eq("") & master["message"].fillna("").str.strip().eq("")).any()
    assert master.loc[master["is_phishing"].eq(0), "phishing_type"].eq("not_applicable").all()


def test_training_views_apply_quality_rules() -> None:
    binary = pd.read_csv(
        DATASET_ROOT / "processed" / "phishing_master_binary.csv",
        usecols=["is_phishing", "phishing_type", "label_status", "license"],
    )
    typed = pd.read_csv(
        DATASET_ROOT / "processed" / "phishing_master_types.csv",
        usecols=["is_phishing", "phishing_type", "label_status"],
    )
    assert binary["label_status"].eq("verified").all()
    assert binary["license"].ne("unknown").all()
    assert typed["is_phishing"].eq(1).all()
    assert typed["label_status"].eq("verified").all()
    assert not typed["phishing_type"].isin(["unknown", "not_applicable"]).any()


def test_analysis_notebook_is_fully_executed() -> None:
    notebook_path = DATASET_ROOT / "01_analisis_dataset_maestro.ipynb"
    notebook = nbformat.read(notebook_path, as_version=4)
    code_cells = [cell for cell in notebook.cells if cell.cell_type == "code"]
    assert len(code_cells) >= 10
    assert all(cell.execution_count is not None for cell in code_cells)
    assert not any(
        output.output_type == "error"
        for cell in code_cells
        for output in cell.get("outputs", [])
    )
    assert sum(bool(cell.get("outputs")) for cell in code_cells) >= 8
