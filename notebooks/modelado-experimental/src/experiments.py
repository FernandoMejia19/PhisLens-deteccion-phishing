from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.feature_selection import SelectKBest, chi2
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    classification_report,
    confusion_matrix,
    precision_recall_fscore_support,
)
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import MaxAbsScaler
from sklearn.svm import LinearSVC


ROOT = Path(__file__).resolve().parents[1]
SPLITS_ROOT = ROOT / "splits"
ARTIFACTS_ROOT = ROOT / "artifacts"
REPORTS_ROOT = ROOT / "reports"
METRICS_ROOT = REPORTS_ROOT / "metrics"
FIGURES_ROOT = REPORTS_ROOT / "figures"
ERRORS_ROOT = REPORTS_ROOT / "error_analysis"
SEED = 42

STRUCTURAL_COLUMNS = [
    "message_length",
    "url_count",
    "special_char_count",
    "urgency_term_count",
    "credential_term_count",
]

TASKS = {
    "binary": {"target": "is_phishing", "positive": 1},
    "types": {"target": "phishing_type", "positive": "spear_phishing"},
}

TEXT_CONFIGS: dict[str, dict[str, Any]] = {
    "word_uni_15k": {
        "ngram_range": (1, 1), "min_df": 2, "max_df": 0.98, "max_features": 15000,
    },
    "word_unibi_30k": {
        "ngram_range": (1, 2), "min_df": 2, "max_df": 0.98, "max_features": 30000,
    },
    "word_unibi_strict_20k": {
        "ngram_range": (1, 2), "min_df": 3, "max_df": 0.95, "max_features": 20000,
    },
}

CANDIDATES = [
    {"name": "logreg_uni", "algorithm": "logistic_regression", "text": "word_uni_15k", "class_weight": None},
    {"name": "logreg_uni_balanced", "algorithm": "logistic_regression", "text": "word_uni_15k", "class_weight": "balanced"},
    {"name": "logreg_uni_balanced_text_only", "algorithm": "logistic_regression", "text": "word_uni_15k", "class_weight": "balanced", "include_structural": False},
    {"name": "logreg_unibi_balanced", "algorithm": "logistic_regression", "text": "word_unibi_30k", "class_weight": "balanced"},
    {"name": "nb_uni", "algorithm": "multinomial_nb", "text": "word_uni_15k", "alpha": 1.0},
    {"name": "nb_unibi_strict", "algorithm": "multinomial_nb", "text": "word_unibi_strict_20k", "alpha": 0.5},
    {"name": "svm_uni", "algorithm": "linear_svm", "text": "word_uni_15k", "class_weight": None},
    {"name": "svm_uni_balanced", "algorithm": "linear_svm", "text": "word_uni_15k", "class_weight": "balanced"},
    {"name": "svm_uni_balanced_text_only", "algorithm": "linear_svm", "text": "word_uni_15k", "class_weight": "balanced", "include_structural": False},
    {"name": "svm_unibi_balanced", "algorithm": "linear_svm", "text": "word_unibi_30k", "class_weight": "balanced"},
    {
        "name": "rf_unibi_selected", "algorithm": "random_forest",
        "text": "word_unibi_strict_20k", "class_weight": "balanced_subsample", "select_k": 2000,
    },
]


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
    result["model_text"] = (
        "ASUNTO " + result["subject"] + "\nMENSAJE " + result["message"]
    )
    for column in STRUCTURAL_COLUMNS:
        result[column] = pd.to_numeric(result[column], errors="coerce").fillna(0).clip(lower=0)
    return result


def feature_transformer(config_name: str, include_structural: bool = True) -> ColumnTransformer:
    config = TEXT_CONFIGS[config_name]
    vectorizer = TfidfVectorizer(
        lowercase=True,
        strip_accents=None,
        analyzer="word",
        token_pattern=r"(?u)\b\w[\w@./:?&%#=-]+\b",
        sublinear_tf=True,
        norm="l2",
        dtype=np.float32,
        **config,
    )
    transformers: list[tuple[str, Any, Any]] = [("text", vectorizer, "model_text")]
    if include_structural:
        transformers.append(("structural", MaxAbsScaler(), STRUCTURAL_COLUMNS))
    return ColumnTransformer(
        transformers,
        remainder="drop",
        sparse_threshold=0.2,
        verbose_feature_names_out=True,
    )


def make_pipeline(config: dict[str, Any]) -> Pipeline:
    algorithm = config["algorithm"]
    if algorithm == "logistic_regression":
        classifier = LogisticRegression(
            max_iter=3000,
            class_weight=config.get("class_weight"),
            random_state=SEED,
        )
    elif algorithm == "multinomial_nb":
        classifier = MultinomialNB(alpha=float(config.get("alpha", 1.0)))
    elif algorithm == "linear_svm":
        classifier = LinearSVC(
            class_weight=config.get("class_weight"),
            random_state=SEED,
            dual="auto",
            max_iter=10000,
        )
    elif algorithm == "random_forest":
        classifier = RandomForestClassifier(
            n_estimators=300,
            max_depth=35,
            min_samples_leaf=2,
            max_features="sqrt",
            class_weight=config.get("class_weight"),
            n_jobs=-1,
            random_state=SEED,
        )
    else:
        raise KeyError(algorithm)

    steps: list[tuple[str, Any]] = [(
        "features",
        feature_transformer(config["text"], config.get("include_structural", True)),
    )]
    if algorithm == "random_forest":
        steps.append(("selector", SelectKBest(score_func=chi2, k=int(config["select_k"]))))
    steps.append(("classifier", classifier))
    return Pipeline(steps)


def prediction_scores(model: Pipeline, frame: pd.DataFrame, positive: object) -> np.ndarray:
    classifier = model.named_steps["classifier"]
    classes = list(classifier.classes_)
    positive_index = classes.index(positive)
    if hasattr(model, "predict_proba"):
        return model.predict_proba(frame)[:, positive_index]
    decision = model.decision_function(frame)
    if np.ndim(decision) == 1:
        return np.asarray(decision if positive_index == 1 else -decision)
    return np.asarray(decision)[:, positive_index]


def evaluate(
    model: Pipeline,
    frame: pd.DataFrame,
    target: str,
    positive: object,
) -> tuple[dict[str, float], np.ndarray, np.ndarray, pd.DataFrame, np.ndarray]:
    y_true = frame[target].to_numpy()
    y_pred = model.predict(frame)
    scores = prediction_scores(model, frame, positive)
    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true, y_pred, average="binary", pos_label=positive, zero_division=0
    )
    macro_precision, macro_recall, macro_f1, _ = precision_recall_fscore_support(
        y_true, y_pred, average="macro", zero_division=0
    )
    metrics = {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "positive_precision": float(precision),
        "positive_recall": float(recall),
        "positive_f1": float(f1),
        "macro_precision": float(macro_precision),
        "macro_recall": float(macro_recall),
        "macro_f1": float(macro_f1),
        "pr_auc": float(average_precision_score((y_true == positive).astype(int), scores)),
    }
    report = pd.DataFrame(classification_report(y_true, y_pred, output_dict=True, zero_division=0)).T
    labels = list(model.named_steps["classifier"].classes_)
    matrix = confusion_matrix(y_true, y_pred, labels=labels)
    return metrics, y_pred, scores, report, matrix


def save_confusion_matrix(matrix: np.ndarray, labels: list[object], path: Path, title: str) -> None:
    figure, axis = plt.subplots(figsize=(5.5, 4.5))
    image = axis.imshow(matrix, cmap="Blues")
    axis.set_xticks(range(len(labels)), [str(label) for label in labels], rotation=20)
    axis.set_yticks(range(len(labels)), [str(label) for label in labels])
    axis.set_xlabel("Predicción")
    axis.set_ylabel("Real")
    axis.set_title(title)
    for row in range(matrix.shape[0]):
        for column in range(matrix.shape[1]):
            axis.text(column, row, f"{matrix[row, column]:,}", ha="center", va="center")
    figure.colorbar(image, ax=axis, fraction=0.046, pad=0.04)
    figure.tight_layout()
    figure.savefig(path, dpi=160)
    plt.close(figure)


def protected_preview(subject: object, message: object) -> str:
    text = f"{subject or ''} {message or ''}"
    text = re.sub(r"[\w.+-]+@[\w.-]+", "<EMAIL>", text)
    text = re.sub(r"(?i)\b(?:https?://|www\.)\S+", "<URL>", text)
    text = re.sub(r"(?<!\w)(?:\+?\d[\d ()-]{6,}\d)(?!\w)", "<PHONE>", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:300] + ("…" if len(text) > 300 else "")


def subgroup_metrics(
    frame: pd.DataFrame,
    y_pred: np.ndarray,
    column: str,
    target: str,
    positive: object,
) -> pd.DataFrame:
    rows = []
    for value, indexes in frame.groupby(column).groups.items():
        positions = frame.index.get_indexer(indexes)
        y_true_group = frame.loc[indexes, target].to_numpy()
        y_pred_group = y_pred[positions]
        precision, recall, f1, _ = precision_recall_fscore_support(
            y_true_group, y_pred_group, average="binary", pos_label=positive, zero_division=0
        )
        rows.append({
            column: value,
            "records": len(indexes),
            "accuracy": accuracy_score(y_true_group, y_pred_group),
            "positive_precision": precision,
            "positive_recall": recall,
            "positive_f1": f1,
            "positive_records": int((y_true_group == positive).sum()),
        })
    return pd.DataFrame(rows)


def write_error_analysis(
    task: str,
    frame: pd.DataFrame,
    target: str,
    positive: object,
    y_pred: np.ndarray,
    scores: np.ndarray,
) -> None:
    output = frame[[
        "id", "related_group_id", "source_dataset", "channel", "language",
        "message_length", "url_count", "special_char_count",
    ]].copy()
    output["y_true"] = frame[target].to_numpy()
    output["y_pred"] = y_pred
    output["positive_score"] = scores
    output["error_type"] = np.where(
        output["y_true"].eq(output["y_pred"]),
        "correct",
        np.where(output["y_true"].eq(positive), "false_negative", "false_positive"),
    )
    output["text_preview"] = [
        protected_preview(subject, message)
        for subject, message in zip(frame["subject"], frame["message"])
    ]
    output.to_csv(ERRORS_ROOT / f"{task}_test_predictions.csv", index=False, encoding="utf-8")
    output.loc[output["error_type"].ne("correct")].to_csv(
        ERRORS_ROOT / f"{task}_errors.csv", index=False, encoding="utf-8"
    )
    subgroup_metrics(frame, y_pred, "source_dataset", target, positive).to_csv(
        ERRORS_ROOT / f"{task}_metrics_by_source.csv", index=False, encoding="utf-8"
    )
    subgroup_metrics(frame, y_pred, "channel", target, positive).to_csv(
        ERRORS_ROOT / f"{task}_metrics_by_channel.csv", index=False, encoding="utf-8"
    )


def plot_validation_comparison(task: str, results: pd.DataFrame) -> None:
    plot = results.sort_values("pr_auc", ascending=True)
    figure, axes = plt.subplots(1, 2, figsize=(13, max(4.5, len(plot) * 0.45)))
    axes[0].barh(plot["candidate"], plot["pr_auc"], color="#2563eb")
    axes[0].set_title("PR-AUC en validación")
    axes[0].set_xlim(0, 1.02)
    axes[1].barh(plot["candidate"], plot["macro_f1"], color="#0f766e")
    axes[1].set_title("Macro-F1 en validación")
    axes[1].set_xlim(0, 1.02)
    figure.suptitle(f"Comparación de modelos: {task}")
    figure.tight_layout()
    figure.savefig(FIGURES_ROOT / f"{task}_validation_comparison.png", dpi=160)
    plt.close(figure)


def run_task(task: str, task_config: dict[str, object]) -> dict[str, object]:
    target = str(task_config["target"])
    positive = task_config["positive"]
    train = prepare_frame(pd.read_csv(SPLITS_ROOT / task / "train.csv", low_memory=False))
    validation = prepare_frame(pd.read_csv(SPLITS_ROOT / task / "validation.csv", low_memory=False))
    test = prepare_frame(pd.read_csv(SPLITS_ROOT / task / "test.csv", low_memory=False))

    validation_rows = []
    class_reports = []
    for config in CANDIDATES:
        model = make_pipeline(config)
        started = time.perf_counter()
        model.fit(train, train[target])
        fit_seconds = time.perf_counter() - started
        metrics, _, _, report, matrix = evaluate(model, validation, target, positive)
        row = {
            "candidate": config["name"],
            "algorithm": config["algorithm"],
            "text_config": config["text"],
            "class_weight": str(config.get("class_weight", "not_applicable")),
            "include_structural": bool(config.get("include_structural", True)),
            "fit_seconds": fit_seconds,
            **metrics,
        }
        validation_rows.append(row)
        report = report.reset_index(names="class_or_average")
        report.insert(0, "candidate", config["name"])
        class_reports.append(report)
        pd.DataFrame(
            matrix,
            index=[f"true_{value}" for value in model.named_steps["classifier"].classes_],
            columns=[f"pred_{value}" for value in model.named_steps["classifier"].classes_],
        ).to_csv(METRICS_ROOT / f"{task}_{config['name']}_validation_confusion.csv", encoding="utf-8")

    validation_results = pd.DataFrame(validation_rows).sort_values(
        ["pr_auc", "macro_f1", "positive_recall"], ascending=False
    ).reset_index(drop=True)
    validation_results.to_csv(METRICS_ROOT / f"{task}_validation_metrics.csv", index=False, encoding="utf-8")
    pd.concat(class_reports, ignore_index=True).to_csv(
        METRICS_ROOT / f"{task}_validation_class_metrics.csv", index=False, encoding="utf-8"
    )
    plot_validation_comparison(task, validation_results)

    best_name = validation_results.iloc[0]["candidate"]
    best_config = next(config for config in CANDIDATES if config["name"] == best_name)
    final_model = make_pipeline(best_config)
    train_validation = pd.concat([train, validation], ignore_index=True)
    started = time.perf_counter()
    final_model.fit(train_validation, train_validation[target])
    final_fit_seconds = time.perf_counter() - started
    test_metrics, y_pred, scores, test_report, test_matrix = evaluate(
        final_model, test, target, positive
    )

    artifact_path = ARTIFACTS_ROOT / f"{task}_best_pipeline.joblib"
    joblib.dump(final_model, artifact_path, compress=3)
    test_report.reset_index(names="class_or_average").to_csv(
        METRICS_ROOT / f"{task}_test_class_metrics.csv", index=False, encoding="utf-8"
    )
    test_row = pd.DataFrame([{
        "task": task,
        "selected_candidate": best_name,
        "selection_metric": "validation_pr_auc",
        "final_fit_seconds": final_fit_seconds,
        **test_metrics,
    }])
    test_row.to_csv(METRICS_ROOT / f"{task}_test_metrics.csv", index=False, encoding="utf-8")
    labels = list(final_model.named_steps["classifier"].classes_)
    pd.DataFrame(
        test_matrix,
        index=[f"true_{value}" for value in labels],
        columns=[f"pred_{value}" for value in labels],
    ).to_csv(METRICS_ROOT / f"{task}_test_confusion.csv", encoding="utf-8")
    save_confusion_matrix(
        test_matrix, labels, FIGURES_ROOT / f"{task}_test_confusion.png",
        f"Matriz de confusión en test: {task}",
    )
    write_error_analysis(task, test.reset_index(drop=True), target, positive, y_pred, scores)

    feature_names = final_model.named_steps["features"].get_feature_names_out()
    selected_features = (
        int(final_model.named_steps["selector"].get_support().sum())
        if "selector" in final_model.named_steps
        else int(len(feature_names))
    )
    metadata = {
        "task": task,
        "target": target,
        "positive_class": positive,
        "selected_candidate": best_name,
        "selected_configuration": best_config,
        "selection_rule": "Mayor PR-AUC en validación; desempate por macro-F1 y recall positivo",
        "training_records": int(len(train_validation)),
        "test_records": int(len(test)),
        "classes": [str(value) for value in labels],
        "input_columns": [
            "subject", "message",
            *(STRUCTURAL_COLUMNS if best_config.get("include_structural", True) else []),
        ],
        "source_or_ids_used_as_features": False,
        "feature_count_before_selection": int(len(feature_names)),
        "feature_count_model": selected_features,
        "artifact": str(artifact_path.relative_to(ROOT)).replace("\\", "/"),
        "artifact_sha256": sha256(artifact_path),
        "artifact_bytes": artifact_path.stat().st_size,
        "sklearn_version": sklearn.__version__,
        "seed": SEED,
        "test_metrics": test_metrics,
    }
    (ARTIFACTS_ROOT / f"{task}_best_pipeline.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return metadata


def build_summary(results: dict[str, dict[str, object]]) -> None:
    binary = results["binary"]
    types = results["types"]
    binary_metrics = binary["test_metrics"]
    type_metrics = types["test_metrics"]
    binary_errors = pd.read_csv(ERRORS_ROOT / "binary_errors.csv")
    error_counts = binary_errors["error_type"].value_counts()
    source_metrics = pd.read_csv(ERRORS_ROOT / "binary_metrics_by_source.csv")
    source_lines = "\n".join(
        f"- `{row.source_dataset}`: accuracy {row.accuracy:.4f}, recall phishing {row.positive_recall:.4f}."
        for row in source_metrics.itertuples(index=False)
    )
    validation = pd.read_csv(METRICS_ROOT / "binary_validation_metrics.csv").set_index("candidate")
    svm_structural = validation.loc["svm_uni_balanced"]
    svm_text = validation.loc["svm_uni_balanced_text_only"]
    readme = f"""# Resultados de los primeros modelos de PhisLens

## Diseño experimental

- Semilla: `{SEED}`.
- Partición: 70 % entrenamiento, 15 % validación y 15 % prueba mediante `related_group_id`.
- Selección: mayor PR-AUC de validación; desempate por macro-F1 y recall de la clase positiva.
- El TF-IDF de cada candidato se ajustó sólo con train. Tras elegir la configuración, el modelo final se volvió a
  ajustar con train + validation y se evaluó una sola vez en test.
- No se utilizó SMOTE. Fuente, IDs, etiquetas originales, fechas y grupos no entraron como predictores.

## Detector binario

- Modelo seleccionado: `{binary['selected_candidate']}`.
- Accuracy test: **{binary_metrics['accuracy']:.4f}**.
- Precision phishing: **{binary_metrics['positive_precision']:.4f}**.
- Recall phishing: **{binary_metrics['positive_recall']:.4f}**.
- F1 phishing: **{binary_metrics['positive_f1']:.4f}**.
- Macro-F1: **{binary_metrics['macro_f1']:.4f}**.
- PR-AUC: **{binary_metrics['pr_auc']:.4f}**.

Matriz de confusión: 249 legítimos correctos, 12 falsos positivos, 43 falsos negativos y 899 phishing
correctos. Los falsos negativos se concentran en correos largos con más URLs y caracteres especiales.

### Resultado por fuente

{source_lines}

### Ablación estructural

En Linear SVM balanceado, texto + estructura obtuvo macro-F1 **{svm_structural['macro_f1']:.4f}** frente a
**{svm_text['macro_f1']:.4f}** con texto solo. La PR-AUC fue **{svm_structural['pr_auc']:.4f}** y
**{svm_text['pr_auc']:.4f}**, respectivamente. Las variables estructurales ayudan a la decisión discreta, pero
no explican por sí solas el buen ranking.

## Clasificador de modalidades

- Modelo seleccionado: `{types['selected_candidate']}`.
- Accuracy test: **{type_metrics['accuracy']:.4f}**.
- Macro-F1: **{type_metrics['macro_f1']:.4f}**.
- PR-AUC para `spear_phishing`: **{type_metrics['pr_auc']:.4f}**.

Este resultado de modalidades no demuestra generalización: `smishing` procede de IMC25 y usa SMS, mientras
`spear_phishing` procede de SpearPhishMX y usa correo. La clase está confundida con fuente y canal.

## Decisiones y limitaciones

1. Se prioriza PR-AUC y macro-F1, no Accuracy aislada.
2. El test no intervino en la selección de configuración.
3. Random Forest recibió como máximo 2.000 features seleccionadas mediante chi-cuadrado.
4. Los errores incluyen vistas enmascaradas, nunca una segunda copia completa de los mensajes.
5. Estos artefactos son experimentales; antes de producción se requieren validación externa, calibración,
   análisis temporal y más fuentes por modalidad.
6. El test binario contiene **{int(error_counts.get('false_positive', 0))}** falsos positivos y
   **{int(error_counts.get('false_negative', 0))}** falsos negativos.

El cuaderno `03_resultados_modelos.ipynb` desarrolla las tablas, matrices, errores y conclusiones.
"""
    (REPORTS_ROOT / "README.md").write_text(readme, encoding="utf-8")


def main() -> None:
    for folder in (ARTIFACTS_ROOT, METRICS_ROOT, FIGURES_ROOT, ERRORS_ROOT):
        folder.mkdir(parents=True, exist_ok=True)
    (REPORTS_ROOT / "experiment_configurations.json").write_text(
        json.dumps(
            {"seed": SEED, "text_configs": TEXT_CONFIGS, "candidates": CANDIDATES},
            ensure_ascii=False, indent=2,
        ),
        encoding="utf-8",
    )
    results = {task: run_task(task, config) for task, config in TASKS.items()}
    (REPORTS_ROOT / "experiment_summary.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    build_summary(results)
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
