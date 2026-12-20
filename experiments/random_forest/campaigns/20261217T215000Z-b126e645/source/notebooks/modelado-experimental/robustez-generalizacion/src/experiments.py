from __future__ import annotations

import hashlib
import json
import platform
import re
import time
from pathlib import Path
from typing import Any

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import scipy
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.feature_selection import SelectKBest, chi2
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    precision_recall_fscore_support,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import MaxAbsScaler

from .transformers import BlockTfidfVectorizer, MarkerNormalizer


ROOT = Path(__file__).resolve().parents[1]
EXPERIMENT_ROOT = ROOT.parent
PROJECT_ROOT = EXPERIMENT_ROOT.parents[1]
MASTER_PATH = PROJECT_ROOT / "notebooks" / "dataset-maestro" / "processed" / "phishing_master_binary_es.csv"
ORIGINAL_SPLITS = EXPERIMENT_ROOT / "splits" / "binary"
CONFIG_ROOT = ROOT / "configuraciones"
METRICS_ROOT = ROOT / "metricas"
FIGURES_ROOT = ROOT / "figuras"
ERRORS_ROOT = ROOT / "analisis_errores"
ARTIFACTS_ROOT = ROOT / "modelos"
REPORTS_ROOT = ROOT / "reportes"
SEED = 42

STRUCTURAL_COLUMNS = [
    "message_length", "url_count", "special_char_count",
    "urgency_term_count", "credential_term_count",
]

B_CONFIGS: dict[str, dict[str, Any]] = {
    "b1_original": {"representation": "combined_word", "description": "TF-IDF palabra original"},
    "b2_subject_body": {"representation": "subject_body", "description": "Asunto y cuerpo separados"},
    "b3_word_char": {"representation": "word_char", "description": "TF-IDF de palabras y caracteres"},
    "b4_segmented_max": {"representation": "segmented", "description": "Bloques de 1.200 caracteres con máximo"},
}

C_CONFIGS: dict[str, dict[str, Any]] = {
    "c1_raw": {"marker_mode": "raw", "deployment_candidate": True},
    "c2_normalized": {"marker_mode": "normalized", "deployment_candidate": True},
    "c3_masked_diagnostic": {"marker_mode": "masked", "deployment_candidate": False},
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def prepare_frame(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    result["subject"] = result["subject"].fillna("").astype(str)
    result["message"] = result["message"].fillna("").astype(str)
    result["model_text"] = "ASUNTO " + result["subject"] + "\nMENSAJE " + result["message"]
    for column in STRUCTURAL_COLUMNS:
        result[column] = pd.to_numeric(result[column], errors="coerce").fillna(0).clip(lower=0)
    return result


def text_pipeline(vectorizer: TfidfVectorizer, marker_mode: str = "raw") -> Pipeline:
    return Pipeline([
        ("marker_normalizer", MarkerNormalizer(marker_mode)),
        ("tfidf", vectorizer),
    ])


def word_vectorizer(max_features: int = 20000, min_df: int = 3, max_df: float = 0.95) -> TfidfVectorizer:
    return TfidfVectorizer(
        lowercase=True,
        sublinear_tf=True,
        norm="l2",
        dtype=np.float32,
        ngram_range=(1, 2),
        min_df=min_df,
        max_df=max_df,
        max_features=max_features,
        token_pattern=r"(?u)\b\w[\w@./:?&%#=-]+\b",
    )


def feature_transformer(representation: str, marker_mode: str = "raw") -> ColumnTransformer:
    if representation == "combined_word":
        transformers = [("text", text_pipeline(word_vectorizer(), marker_mode), "model_text")]
    elif representation == "subject_body":
        transformers = [
            ("subject", text_pipeline(word_vectorizer(5000, 2, 0.98), marker_mode), "subject"),
            ("body", text_pipeline(word_vectorizer(15000, 3, 0.95), marker_mode), "message"),
        ]
    elif representation == "word_char":
        char_vectorizer = TfidfVectorizer(
            lowercase=True,
            sublinear_tf=True,
            norm="l2",
            dtype=np.float32,
            analyzer="char_wb",
            ngram_range=(3, 5),
            min_df=3,
            max_df=0.98,
            max_features=12000,
        )
        transformers = [
            ("word", text_pipeline(word_vectorizer(12000, 3, 0.95), marker_mode), "model_text"),
            ("char", text_pipeline(char_vectorizer, marker_mode), "model_text"),
        ]
    elif representation == "segmented":
        transformers = [(
            "segmented",
            BlockTfidfVectorizer(
                block_chars=1200,
                overlap_chars=200,
                max_features=20000,
                min_df=3,
                max_df=0.95,
                marker_mode=marker_mode,
            ),
            ["subject", "message"],
        )]
    else:
        raise KeyError(representation)
    transformers.append(("structural", MaxAbsScaler(), STRUCTURAL_COLUMNS))
    return ColumnTransformer(transformers, remainder="drop", sparse_threshold=0.2)


def make_pipeline(representation: str = "combined_word", marker_mode: str = "raw") -> Pipeline:
    return Pipeline([
        ("features", feature_transformer(representation, marker_mode)),
        ("selector", SelectKBest(score_func=chi2, k=2000)),
        ("classifier", RandomForestClassifier(
            n_estimators=300,
            max_depth=35,
            min_samples_leaf=2,
            max_features="sqrt",
            class_weight="balanced_subsample",
            n_jobs=-1,
            random_state=SEED,
        )),
    ])


def scores(model: Pipeline, frame: pd.DataFrame) -> np.ndarray:
    classes = list(model.named_steps["classifier"].classes_)
    return model.predict_proba(frame)[:, classes.index(1)]


def evaluate(model: Pipeline, frame: pd.DataFrame) -> tuple[dict[str, float | int], np.ndarray, np.ndarray, np.ndarray]:
    true = frame["is_phishing"].astype(int).to_numpy()
    predicted = model.predict(frame).astype(int)
    positive_scores = scores(model, frame)
    precision, recall, f1, _ = precision_recall_fscore_support(
        true, predicted, average="binary", pos_label=1, zero_division=0
    )
    matrix = confusion_matrix(true, predicted, labels=[0, 1])
    tn, fp, fn, tp = matrix.ravel()
    metrics = {
        "records": int(len(frame)),
        "legitimate_records": int((true == 0).sum()),
        "phishing_records": int((true == 1).sum()),
        "accuracy": float(accuracy_score(true, predicted)),
        "precision_phishing": float(precision),
        "recall_phishing": float(recall),
        "f1_phishing": float(f1),
        "average_precision": float(average_precision_score(true, positive_scores)),
        "true_negatives": int(tn),
        "false_positives": int(fp),
        "false_negatives": int(fn),
        "true_positives": int(tp),
    }
    return metrics, predicted, positive_scores, matrix


def subgroup_rows(
    experiment: str,
    model_name: str,
    frame: pd.DataFrame,
    predicted: np.ndarray,
    positive_scores: np.ndarray,
    long_threshold: float,
) -> list[dict[str, object]]:
    work = frame.reset_index(drop=True).copy()
    work["prediction"] = predicted
    work["score"] = positive_scores
    work["length_group"] = np.where(work["message_length"] > long_threshold, "long", "short")
    rows = []
    groups: list[tuple[str, str, pd.Index]] = [("global", "all", work.index)]
    for dimension in ("source_dataset", "channel", "length_group"):
        groups.extend((dimension, str(value), indexes) for value, indexes in work.groupby(dimension).groups.items())
    groups.extend(
        ("channel_length", f"{channel}|{length_group}", indexes)
        for (channel, length_group), indexes in work.groupby(["channel", "length_group"]).groups.items()
    )
    for dimension, value, indexes in groups:
        subset = work.loc[indexes]
        true = subset["is_phishing"].astype(int).to_numpy()
        pred = subset["prediction"].astype(int).to_numpy()
        score = subset["score"].to_numpy()
        if not (true == 1).any():
            continue
        precision, recall, f1, _ = precision_recall_fscore_support(
            true, pred, average="binary", pos_label=1, zero_division=0
        )
        matrix = confusion_matrix(true, pred, labels=[0, 1])
        tn, fp, fn, tp = matrix.ravel()
        ap = float(average_precision_score(true, score)) if len(np.unique(true)) > 1 else np.nan
        rows.append({
            "experiment": experiment,
            "model": model_name,
            "dimension": dimension,
            "value": value,
            "records": len(subset),
            "legitimate_records": int((true == 0).sum()),
            "phishing_records": int((true == 1).sum()),
            "precision_phishing": precision,
            "recall_phishing": recall,
            "f1_phishing": f1,
            "average_precision": ap,
            "false_positives": int(fp),
            "false_negatives": int(fn),
            "true_positives": int(tp),
            "true_negatives": int(tn),
            "long_threshold": float(long_threshold),
        })
    return rows


def save_confusion(matrix: np.ndarray, name: str, title: str) -> None:
    pd.DataFrame(matrix, index=["true_0", "true_1"], columns=["pred_0", "pred_1"]).to_csv(
        METRICS_ROOT / f"{name}_confusion.csv", encoding="utf-8"
    )
    figure, axis = plt.subplots(figsize=(5.2, 4.3))
    image = axis.imshow(matrix, cmap="Blues")
    axis.set_xticks([0, 1], ["Legítimo", "Phishing"])
    axis.set_yticks([0, 1], ["Legítimo", "Phishing"])
    axis.set_xlabel("Predicción")
    axis.set_ylabel("Real")
    axis.set_title(title)
    for row in range(2):
        for column in range(2):
            axis.text(column, row, str(matrix[row, column]), ha="center", va="center")
    figure.colorbar(image, ax=axis, fraction=0.046, pad=0.04)
    figure.tight_layout()
    figure.savefig(FIGURES_ROOT / f"{name}_confusion.png", dpi=160)
    plt.close(figure)


def protected_preview(subject: object, message: object) -> str:
    text = f"{subject or ''} {message or ''}"
    text = re.sub(r"[\w.+-]+@[\w.-]+", "<EMAIL>", text)
    text = re.sub(r"(?i)\b(?:https?|hxxps?)://\S+|www\.\S+", "<URL>", text)
    text = re.sub(r"(?<!\w)(?:\+?\d[\d ()-]{6,}\d)(?!\w)", "<PHONE>", text)
    text = re.sub(r"\b\d{3,}\b", "<NUMBER>", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:240] + ("…" if len(text) > 240 else "")


def save_predictions(
    name: str,
    frame: pd.DataFrame,
    predicted: np.ndarray,
    positive_scores: np.ndarray,
    long_threshold: float,
) -> None:
    output = frame[["id", "related_group_id", "source_dataset", "channel", "message_length"]].copy()
    output["y_true"] = frame["is_phishing"].astype(int).to_numpy()
    output["y_pred"] = predicted
    output["positive_score"] = positive_scores
    output["length_group"] = np.where(output["message_length"] > long_threshold, "long", "short")
    output["error_type"] = np.select(
        [
            output["y_true"].eq(1) & output["y_pred"].eq(0),
            output["y_true"].eq(0) & output["y_pred"].eq(1),
        ],
        ["false_negative", "false_positive"],
        default="correct",
    )
    output["text_preview"] = [
        protected_preview(subject, message) for subject, message in zip(frame["subject"], frame["message"])
    ]
    output.to_csv(ERRORS_ROOT / f"{name}_predictions.csv", index=False, encoding="utf-8")
    output.loc[output["error_type"].ne("correct")].to_csv(
        ERRORS_ROOT / f"{name}_errors.csv", index=False, encoding="utf-8"
    )


def artifact_metadata(name: str, model: Pipeline, path: Path, training_records: int, config: dict[str, object]) -> None:
    selected = int(model.named_steps["selector"].get_support().sum())
    metadata = {
        "name": name,
        "seed": SEED,
        "training_records": training_records,
        "configuration": config,
        "feature_count_before_selection": int(model.named_steps["selector"].n_features_in_),
        "feature_count_model": selected,
        "artifact": path.relative_to(ROOT).as_posix(),
        "sha256": sha256(path),
        "bytes": path.stat().st_size,
        "sklearn_version": sklearn.__version__,
    }
    path.with_suffix(".json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")


def distribution_rows(experiment: str, role: str, frame: pd.DataFrame) -> list[dict[str, object]]:
    rows = []
    for dimension in ("is_phishing", "source_dataset", "channel"):
        counts = frame[dimension].astype(str).value_counts()
        for value, count in counts.items():
            rows.append({
                "experiment": experiment,
                "role": role,
                "dimension": dimension,
                "value": value,
                "records": int(count),
                "proportion": float(count / len(frame)),
            })
    rows.append({
        "experiment": experiment,
        "role": role,
        "dimension": "related_group_id",
        "value": "unique",
        "records": int(frame["related_group_id"].nunique()),
        "proportion": float(frame["related_group_id"].nunique() / len(frame)),
    })
    return rows


def run_source_holdouts(master: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    specifications = {
        "a1_without_spaphish": "spaphish_v5",
        "a2_without_spearphishmx": "spearphishmx_v1",
    }
    metrics_rows = []
    subgroup_output = []
    distribution_output = []
    for name, held_source in specifications.items():
        evaluation = master.loc[master["source_dataset"].eq(held_source)].copy()
        held_groups = set(evaluation["related_group_id"])
        training = master.loc[
            master["source_dataset"].ne(held_source)
            & ~master["related_group_id"].isin(held_groups)
        ].copy()
        if training["is_phishing"].nunique() != 2 or evaluation["is_phishing"].nunique() != 2:
            raise ValueError(f"{name} no conserva ambas clases")
        overlap = set(training["related_group_id"]) & set(evaluation["related_group_id"])
        if overlap:
            raise ValueError(f"{name} contiene {len(overlap)} grupos compartidos")
        long_threshold = float(training.loc[training["is_phishing"].eq(1), "message_length"].quantile(0.75))
        training_prepared = prepare_frame(training)
        evaluation_prepared = prepare_frame(evaluation)
        model = make_pipeline("combined_word", "raw")
        started = time.perf_counter()
        model.fit(training_prepared, training_prepared["is_phishing"])
        fit_seconds = time.perf_counter() - started
        result, predicted, positive_scores, matrix = evaluate(model, evaluation_prepared)
        metrics_rows.append({
            "experiment": name,
            "held_source": held_source,
            "training_records": len(training),
            "evaluation_records": len(evaluation),
            "removed_cross_source_related_groups": int(
                master.loc[master["source_dataset"].ne(held_source), "related_group_id"].isin(held_groups).sum()
            ),
            "fit_seconds": fit_seconds,
            "long_threshold": long_threshold,
            **result,
        })
        subgroup_output.extend(subgroup_rows("A", name, evaluation_prepared, predicted, positive_scores, long_threshold))
        distribution_output.extend(distribution_rows(name, "training", training))
        distribution_output.extend(distribution_rows(name, "evaluation", evaluation))
        save_confusion(matrix, name, f"Holdout de fuente: {held_source}")
        save_predictions(name, evaluation_prepared, predicted, positive_scores, long_threshold)
        artifact_path = ARTIFACTS_ROOT / f"{name}.joblib"
        joblib.dump(model, artifact_path, compress=3)
        artifact_metadata(
            name,
            model,
            artifact_path,
            len(training),
            {"representation": "combined_word", "marker_mode": "raw", "held_source": held_source},
        )
    return pd.DataFrame(metrics_rows), pd.DataFrame(subgroup_output), pd.DataFrame(distribution_output)


def run_length_representations(
    training: pd.DataFrame,
    evaluation: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Pipeline]]:
    if training["subject"].fillna("").str.strip().eq("").all():
        raise ValueError("El experimento B2 requiere al menos un asunto no vacío en entrenamiento")
    training_prepared = prepare_frame(training)
    evaluation_prepared = prepare_frame(evaluation)
    long_threshold = float(training.loc[training["is_phishing"].eq(1), "message_length"].quantile(0.75))
    metrics_rows = []
    subgroup_output = []
    fitted: dict[str, Pipeline] = {}
    for name, config in B_CONFIGS.items():
        model = make_pipeline(str(config["representation"]), "raw")
        started = time.perf_counter()
        model.fit(training_prepared, training_prepared["is_phishing"])
        fit_seconds = time.perf_counter() - started
        result, predicted, positive_scores, matrix = evaluate(model, evaluation_prepared)
        metrics_rows.append({
            "experiment": "B",
            "model": name,
            "description": config["description"],
            "representation": config["representation"],
            "training_records": len(training),
            "evaluation_records": len(evaluation),
            "fit_seconds": fit_seconds,
            "long_threshold": long_threshold,
            "feature_count_before_selection": int(model.named_steps["selector"].n_features_in_),
            "selected_features": int(model.named_steps["selector"].get_support().sum()),
            **result,
        })
        subgroup_output.extend(subgroup_rows("B", name, evaluation_prepared, predicted, positive_scores, long_threshold))
        save_confusion(matrix, name, f"Representación de mensajes: {name}")
        save_predictions(name, evaluation_prepared, predicted, positive_scores, long_threshold)
        fitted[name] = model
    return pd.DataFrame(metrics_rows), pd.DataFrame(subgroup_output), fitted


MARKER_PATTERNS = {
    "url_token": r"(?i)<URL>",
    "named_entity": r"(?i)(?:<\s*)?NAMED_ENTITY(?:\s*>)?",
    "hxxp": r"(?i)\bhxxps?://",
    "bracket_dot": r"\[\.\]",
    "uppercase_placeholder": r"<[A-ZÁÉÍÓÚÑ_]{3,}>",
}


def marker_frequency(master: pd.DataFrame) -> pd.DataFrame:
    work = master.copy()
    text = work["subject"].fillna("").astype(str) + "\n" + work["message"].fillna("").astype(str)
    rows = []
    for (source, label), indexes in work.groupby(["source_dataset", "is_phishing"]).groups.items():
        subset = text.loc[indexes]
        for marker, pattern in MARKER_PATTERNS.items():
            present = subset.str.contains(pattern, regex=True, na=False)
            rows.append({
                "source_dataset": source,
                "is_phishing": int(label),
                "marker": marker,
                "records": len(subset),
                "records_with_marker": int(present.sum()),
                "prevalence": float(present.mean()),
            })
    return pd.DataFrame(rows)


def marker_prediction_association(
    frame: pd.DataFrame,
    predicted: np.ndarray,
    positive_scores: np.ndarray,
) -> pd.DataFrame:
    text = frame["subject"].fillna("").astype(str) + "\n" + frame["message"].fillna("").astype(str)
    rows = []
    for marker, pattern in MARKER_PATTERNS.items():
        present = text.str.contains(pattern, regex=True, na=False).to_numpy()
        for state, mask in (("present", present), ("absent", ~present)):
            if not mask.any():
                continue
            true = frame["is_phishing"].astype(int).to_numpy()[mask]
            pred = predicted[mask]
            score = positive_scores[mask]
            precision, recall, f1, _ = precision_recall_fscore_support(
                true, pred, average="binary", pos_label=1, zero_division=0
            )
            rows.append({
                "marker": marker,
                "state": state,
                "records": int(mask.sum()),
                "phishing_records": int((true == 1).sum()),
                "mean_positive_score": float(score.mean()),
                "predicted_phishing_rate": float((pred == 1).mean()),
                "precision_phishing": float(precision),
                "recall_phishing": float(recall),
                "f1_phishing": float(f1),
                "false_negatives": int(((true == 1) & (pred == 0)).sum()),
                "false_positives": int(((true == 0) & (pred == 1)).sum()),
            })
    return pd.DataFrame(rows)


def run_marker_robustness(
    training: pd.DataFrame,
    evaluation: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Pipeline], pd.DataFrame]:
    training_prepared = prepare_frame(training)
    evaluation_prepared = prepare_frame(evaluation)
    long_threshold = float(training.loc[training["is_phishing"].eq(1), "message_length"].quantile(0.75))
    metrics_rows = []
    subgroup_output = []
    fitted: dict[str, Pipeline] = {}
    association = pd.DataFrame()
    for name, config in C_CONFIGS.items():
        mode = str(config["marker_mode"])
        model = make_pipeline("combined_word", mode)
        started = time.perf_counter()
        model.fit(training_prepared, training_prepared["is_phishing"])
        fit_seconds = time.perf_counter() - started
        result, predicted, positive_scores, matrix = evaluate(model, evaluation_prepared)
        metrics_rows.append({
            "experiment": "C",
            "model": name,
            "marker_mode": mode,
            "deployment_candidate": bool(config["deployment_candidate"]),
            "training_records": len(training),
            "evaluation_records": len(evaluation),
            "fit_seconds": fit_seconds,
            "long_threshold": long_threshold,
            **result,
        })
        subgroup_output.extend(subgroup_rows("C", name, evaluation_prepared, predicted, positive_scores, long_threshold))
        save_confusion(matrix, name, f"Robustez de marcadores: {name}")
        save_predictions(name, evaluation_prepared, predicted, positive_scores, long_threshold)
        fitted[name] = model
        if name == "c1_raw":
            association = marker_prediction_association(evaluation_prepared, predicted, positive_scores)
    return pd.DataFrame(metrics_rows), pd.DataFrame(subgroup_output), fitted, association


def selection_table(
    b_metrics: pd.DataFrame,
    b_subgroups: pd.DataFrame,
    c_metrics: pd.DataFrame,
    c_subgroups: pd.DataFrame,
) -> pd.DataFrame:
    candidates = pd.concat([
        b_metrics.assign(source_experiment="B"),
        c_metrics.loc[c_metrics["deployment_candidate"]].assign(source_experiment="C"),
    ], ignore_index=True, sort=False)
    candidates = candidates.drop_duplicates(subset=["model"], keep="first")
    subgroup = pd.concat([b_subgroups, c_subgroups], ignore_index=True)

    def lookup(model: str, dimension: str, value: str, metric: str) -> float:
        match = subgroup.loc[
            subgroup["model"].eq(model)
            & subgroup["dimension"].eq(dimension)
            & subgroup["value"].eq(value),
            metric,
        ]
        return float(match.iloc[0]) if len(match) else np.nan

    rows = []
    for row in candidates.itertuples(index=False):
        model = row.model
        rows.append({
            "model": model,
            "source_experiment": row.source_experiment,
            "precision_phishing": row.precision_phishing,
            "recall_phishing": row.recall_phishing,
            "f1_phishing": row.f1_phishing,
            "average_precision": row.average_precision,
            "false_positives": row.false_positives,
            "false_negatives": row.false_negatives,
            "email_recall": lookup(model, "channel", "email", "recall_phishing"),
            "long_recall": lookup(model, "length_group", "long", "recall_phishing"),
            "email_long_recall": lookup(model, "channel_length", "email|long", "recall_phishing"),
        })
    output = pd.DataFrame(rows)
    baseline = output.loc[output["model"].eq("b1_original")].iloc[0]
    output["precision_floor_met"] = output["precision_phishing"] >= baseline["precision_phishing"] - 0.02
    output["email_recall_not_worse"] = output["email_recall"] >= baseline["email_recall"]
    output["long_recall_not_worse"] = output["long_recall"] >= baseline["long_recall"]
    output["eligible"] = (
        output["precision_floor_met"]
        & output["email_recall_not_worse"]
        & output["long_recall_not_worse"]
    )
    eligible = output.loc[output["eligible"]]
    if eligible.empty:
        selected = "b1_original"
    else:
        selected = eligible.sort_values(
            ["email_long_recall", "email_recall", "average_precision", "precision_phishing"],
            ascending=False,
        ).iloc[0]["model"]
    output["selected_for_external_validation"] = output["model"].eq(selected)
    return output.sort_values(
        ["selected_for_external_validation", "email_long_recall", "average_precision"],
        ascending=False,
    ).reset_index(drop=True)


def save_selected_model(
    selection: pd.DataFrame,
    b_models: dict[str, Pipeline],
    c_models: dict[str, Pipeline],
    training_records: int,
) -> str:
    selected = str(selection.loc[selection["selected_for_external_validation"], "model"].iloc[0])
    model = b_models.get(selected, c_models.get(selected))
    if model is None:
        raise KeyError(selected)
    artifact_path = ARTIFACTS_ROOT / "candidate_for_external_validation.joblib"
    joblib.dump(model, artifact_path, compress=3)
    config = B_CONFIGS.get(selected, C_CONFIGS.get(selected, {}))
    artifact_metadata(selected, model, artifact_path, training_records, dict(config))
    return selected


def plot_comparisons(b_metrics: pd.DataFrame, c_metrics: pd.DataFrame, selection: pd.DataFrame) -> None:
    for name, data, title in (
        ("experiment_b_comparison", b_metrics, "Representaciones para mensajes extensos"),
        ("experiment_c_comparison", c_metrics, "Robustez frente a marcadores"),
    ):
        plot = data.sort_values("recall_phishing")
        figure, axes = plt.subplots(1, 2, figsize=(12, 4.8))
        axes[0].barh(plot["model"], plot["recall_phishing"], color="#336b87")
        axes[0].set_xlim(0, 1.02)
        axes[0].set_title("Recall phishing")
        axes[1].barh(plot["model"], plot["average_precision"], color="#233b50")
        axes[1].set_xlim(0, 1.02)
        axes[1].set_title("Average Precision")
        figure.suptitle(title)
        figure.tight_layout()
        figure.savefig(FIGURES_ROOT / f"{name}.png", dpi=160)
        plt.close(figure)

    plot = selection.sort_values("email_long_recall")
    figure, axis = plt.subplots(figsize=(9, 5))
    axis.barh(plot["model"], plot["email_long_recall"], color="#0f766e")
    axis.set_xlim(0, 1.02)
    axis.set_xlabel("Recall phishing")
    axis.set_title("Recall en correos largos de validation")
    figure.tight_layout()
    figure.savefig(FIGURES_ROOT / "candidate_email_long_recall.png", dpi=160)
    plt.close(figure)


def write_configuration() -> None:
    configuration = {
        "seed": SEED,
        "positive_class": 1,
        "selection_partition": "original validation",
        "original_test_used_for_selection": False,
        "classifier": {
            "name": "RandomForestClassifier",
            "n_estimators": 300,
            "max_depth": 35,
            "min_samples_leaf": 2,
            "max_features": "sqrt",
            "class_weight": "balanced_subsample",
        },
        "selector": {"name": "SelectKBest", "score_func": "chi2", "k": 2000},
        "experiment_b": B_CONFIGS,
        "experiment_c": C_CONFIGS,
        "selection_rule": {
            "precision_floor": "baseline precision - 0.02",
            "requirements": ["email recall >= baseline", "long recall >= baseline"],
            "ranking": ["email-long recall", "email recall", "Average Precision", "precision"],
        },
    }
    (CONFIG_ROOT / "experiment_config.json").write_text(
        json.dumps(configuration, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def main() -> None:
    for folder in (CONFIG_ROOT, METRICS_ROOT, FIGURES_ROOT, ERRORS_ROOT, ARTIFACTS_ROOT, REPORTS_ROOT):
        folder.mkdir(parents=True, exist_ok=True)
    write_configuration()
    master = pd.read_csv(MASTER_PATH, low_memory=False)
    original_train = pd.read_csv(ORIGINAL_SPLITS / "train.csv", low_memory=False)
    original_validation = pd.read_csv(ORIGINAL_SPLITS / "validation.csv", low_memory=False)
    original_test_path = ORIGINAL_SPLITS / "test.csv"

    a_metrics, a_subgroups, a_distributions = run_source_holdouts(master)
    b_metrics, b_subgroups, b_models = run_length_representations(original_train, original_validation)
    c_metrics, c_subgroups, c_models, marker_association = run_marker_robustness(
        original_train, original_validation
    )
    selection = selection_table(b_metrics, b_subgroups, c_metrics, c_subgroups)
    selected = save_selected_model(selection, b_models, c_models, len(original_train))

    a_metrics.to_csv(METRICS_ROOT / "experiment_a_metrics.csv", index=False, encoding="utf-8")
    a_subgroups.to_csv(METRICS_ROOT / "experiment_a_subgroups.csv", index=False, encoding="utf-8")
    a_distributions.to_csv(METRICS_ROOT / "experiment_a_distributions.csv", index=False, encoding="utf-8")
    b_metrics.to_csv(METRICS_ROOT / "experiment_b_metrics.csv", index=False, encoding="utf-8")
    b_subgroups.to_csv(METRICS_ROOT / "experiment_b_subgroups.csv", index=False, encoding="utf-8")
    c_metrics.to_csv(METRICS_ROOT / "experiment_c_metrics.csv", index=False, encoding="utf-8")
    c_subgroups.to_csv(METRICS_ROOT / "experiment_c_subgroups.csv", index=False, encoding="utf-8")
    marker_frequency(master).to_csv(METRICS_ROOT / "marker_frequency.csv", index=False, encoding="utf-8")
    marker_association.to_csv(METRICS_ROOT / "marker_prediction_association.csv", index=False, encoding="utf-8")
    selection.to_csv(METRICS_ROOT / "candidate_selection.csv", index=False, encoding="utf-8")
    pd.concat([b_metrics, c_metrics], ignore_index=True, sort=False).to_csv(
        METRICS_ROOT / "validation_comparison.csv", index=False, encoding="utf-8"
    )
    plot_comparisons(b_metrics, c_metrics, selection)

    summary = {
        "selected_for_external_validation": selected,
        "selection_partition": "original validation",
        "original_test_split_file_loaded": False,
        "original_test_used_for_selection": False,
        "source_holdout_uses_full_master": True,
        "source_holdout_may_include_members_of_original_splits": True,
        "original_test_sha256_only": sha256(original_test_path),
        "master_sha256": sha256(MASTER_PATH),
        "original_train_sha256": sha256(ORIGINAL_SPLITS / "train.csv"),
        "original_validation_sha256": sha256(ORIGINAL_SPLITS / "validation.csv"),
        "versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scipy": scipy.__version__,
            "scikit_learn": sklearn.__version__,
            "joblib": joblib.__version__,
        },
    }
    (REPORTS_ROOT / "experiment_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

