from __future__ import annotations

import json
from pathlib import Path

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
