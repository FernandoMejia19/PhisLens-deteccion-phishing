from __future__ import annotations

import hashlib
import json
import platform
import sys
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import scipy
import sklearn


ROOT = Path(__file__).resolve().parents[1]
EXPERIMENT_ROOT = ROOT.parent
ROBUSTNESS_ROOT = EXPERIMENT_ROOT / "robustez-generalizacion"
ARTIFACT_PATH = ROBUSTNESS_ROOT / "modelos" / "candidate_for_external_validation.joblib"
ARTIFACT_METADATA_PATH = ARTIFACT_PATH.with_suffix(".json")
LOCK_PATH = ROOT / "candidate" / "candidate_lock.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_candidate() -> Any:
    sys.path.insert(0, str(ROBUSTNESS_ROOT))
    return joblib.load(ARTIFACT_PATH)


def runtime_versions() -> dict[str, str]:
    return {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "scipy": scipy.__version__,
        "scikit_learn": sklearn.__version__,
        "joblib": joblib.__version__,
    }


def inspect_candidate() -> dict[str, object]:
    metadata = json.loads(ARTIFACT_METADATA_PATH.read_text(encoding="utf-8"))
    model = load_candidate()
    features = model.named_steps["features"]
    selector = model.named_steps["selector"]
    classifier = model.named_steps["classifier"]
    word = features.named_transformers_["word"].named_steps["tfidf"]
    char = features.named_transformers_["char"].named_steps["tfidf"]
    actual_hash = sha256(ARTIFACT_PATH)
    if actual_hash != metadata["sha256"]:
        raise RuntimeError("El SHA-256 de B3 no coincide con sus metadatos")
    return {
        "candidate_name": metadata["name"],
        "artifact_relative_path": ARTIFACT_PATH.relative_to(EXPERIMENT_ROOT.parents[1]).as_posix(),
        "artifact_sha256": actual_hash,
        "artifact_bytes": ARTIFACT_PATH.stat().st_size,
        "frozen": True,
        "training_records": metadata["training_records"],
        "classes": [int(value) for value in classifier.classes_],
        "positive_class": 1,
        "decision_threshold": 0.5,
        "model_input_columns": [
            "subject", "message", "model_text", "message_length", "url_count",
            "special_char_count", "urgency_term_count", "credential_term_count",
        ],
        "metadata_excluded_from_features": [
            "record_id", "verified_label", "channel", "source_name", "language",
            "capture_type", "passed_ocr", "label_verification_status",
        ],
        "model_text_construction": "ASUNTO {subject}\\nMENSAJE {message}",
        "word_tfidf": {
            "analyzer": word.analyzer,
            "ngram_range": list(word.ngram_range),
            "min_df": word.min_df,
            "max_df": word.max_df,
            "max_features": word.max_features,
            "sublinear_tf": word.sublinear_tf,
            "norm": word.norm,
            "token_pattern": word.token_pattern,
            "dtype": str(word.dtype),
        },
        "char_tfidf": {
            "analyzer": char.analyzer,
            "ngram_range": list(char.ngram_range),
            "min_df": char.min_df,
            "max_df": char.max_df,
            "max_features": char.max_features,
            "sublinear_tf": char.sublinear_tf,
            "norm": char.norm,
            "dtype": str(char.dtype),
        },
        "structural_columns": [
            "message_length", "url_count", "special_char_count",
            "urgency_term_count", "credential_term_count",
        ],
        "selector": {
            "type": type(selector).__name__,
            "score_func": "chi2",
            "features_before": int(selector.n_features_in_),
            "features_selected": int(selector.get_support().sum()),
        },
        "classifier": {
            key: classifier.get_params()[key]
            for key in (
                "n_estimators", "max_depth", "min_samples_leaf", "max_features",
                "class_weight", "random_state",
            )
        },
        "training_sklearn_version": metadata["sklearn_version"],
        "runtime_versions": runtime_versions(),
    }


def verify_lock() -> dict[str, object]:
    lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
    actual_hash = sha256(ARTIFACT_PATH)
    if actual_hash != lock["artifact_sha256"]:
        raise RuntimeError("B3 cambió después de congelar el candidato")
    runtime = runtime_versions()
    if runtime["scikit_learn"] != lock["runtime_versions"]["scikit_learn"]:
        raise RuntimeError("La versión de scikit-learn no coincide con el lock")
    return lock

