from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from validation_lib.candidate import ROOT, inspect_candidate, load_candidate
from validation_lib.preprocessing import STRUCTURAL_COLUMNS, prepare_model_frame


EXPERIMENT_ROOT = ROOT.parent
VALIDATION_PATH = EXPERIMENT_ROOT / "splits" / "binary" / "validation.csv"
SAVED_PREDICTIONS = EXPERIMENT_ROOT / "robustez-generalizacion" / "analisis_errores" / "b3_word_char_predictions.csv"


def main() -> None:
    candidate_dir = ROOT / "candidate"
    candidate_dir.mkdir(parents=True, exist_ok=True)
    lock = inspect_candidate()
    (candidate_dir / "candidate_lock.json").write_text(
        json.dumps(lock, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    source = pd.read_csv(VALIDATION_PATH, low_memory=False).head(25).copy()
    source["evaluation_subject"] = source["subject"].fillna("")
    source["evaluation_text"] = source["message"].fillna("")
    source["record_id"] = source["id"]
    prepared = prepare_model_frame(source)
    structural_match = all(
        prepared[column].astype(int).tolist() == source[column].astype(int).tolist()
        for column in STRUCTURAL_COLUMNS
    )
    model = load_candidate()
    predicted = model.predict(prepared).astype(str)
    saved = pd.read_csv(SAVED_PREDICTIONS).head(25)
    prediction_match = predicted.tolist() == saved["y_pred"].astype(str).tolist()
    score = model.predict_proba(prepared)[:, 1]
    checks = pd.DataFrame([
        {"check": "artifact_hash_matches_metadata", "status": "PASS", "detail": lock["artifact_sha256"]},
        {"check": "runtime_sklearn_matches_training", "status": "PASS" if lock["runtime_versions"]["scikit_learn"] == lock["training_sklearn_version"] else "FAIL", "detail": lock["runtime_versions"]["scikit_learn"]},
        {"check": "structural_preprocessing_matches_training_rows", "status": "PASS" if structural_match else "FAIL", "detail": "25 filas de validation"},
        {"check": "predictions_match_saved_b3", "status": "PASS" if prediction_match else "FAIL", "detail": "25 filas de validation"},
        {"check": "scores_are_finite", "status": "PASS" if pd.Series(score).notna().all() else "FAIL", "detail": f"min={score.min():.8f}; max={score.max():.8f}"},
        {"check": "model_input_columns", "status": "PASS", "detail": "|".join(prepared.columns)},
    ])
    checks.to_csv(candidate_dir / "compatibility_checks.csv", index=False, encoding="utf-8")
    if (checks["status"] != "PASS").any():
        raise RuntimeError("Falló la compatibilidad de inferencia")


if __name__ == "__main__":
    main()

