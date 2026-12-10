from __future__ import annotations

import json
import re
from difflib import SequenceMatcher
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    precision_recall_fscore_support,
)

from .candidate import load_candidate, verify_lock
from .preprocessing import (
    MODEL_INPUT_COLUMNS,
    content_hashes,
    feature_counts,
    prepare_model_frame,
    preprocessing_audit,
)
from .schema import ValidationResult, validate_external_corpus


ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = ROOT.parents[2]
MASTER_PATH = PROJECT_ROOT / "notebooks" / "dataset-maestro" / "processed" / "phishing_master_binary_es.csv"
LONG_THRESHOLD = 312
FIXED_THRESHOLD = 0.5


class ExternalValidationError(RuntimeError):
    pass


def protected_preview(value: object) -> str:
    text = str(value or "")
    text = re.sub(r"[\w.+-]+@[\w.-]+", "<EMAIL>", text)
    text = re.sub(r"(?i)\b(?:https?|hxxps?)://\S+|www\.\S+", "<URL>", text)
    text = re.sub(r"(?<!\w)(?:\+?\d[\d ()-]{6,}\d)(?!\w)", "<PHONE>", text)
    text = re.sub(r"\b\d{3,}\b", "<NUMBER>", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:240] + ("…" if len(text) > 240 else "")


def duplicate_audit(frame: pd.DataFrame) -> pd.DataFrame:
    master = pd.read_csv(
        MASTER_PATH,
        usecols=["id", "exact_group_id", "related_group_id"],
        low_memory=False,
    )
    exact_counts = master["exact_group_id"].value_counts()
    related_counts = master["related_group_id"].value_counts()
    rows = []
    for row in frame.itertuples(index=False):
        variants = [("original", row.subject_original, row.text_original)]
        if row.passed_ocr:
            variants.append(("ocr", row.subject_ocr, row.text_ocr))
        for variant, subject, text in variants:
            hashes = content_hashes(subject, text)
            rows.append({
                "record_id": row.record_id,
                "text_variant": variant,
                **hashes,
                "internal_exact_duplicate": False,
                "internal_related_duplicate": False,
                "training_exact_matches": int(exact_counts.get(hashes["exact_group_id"], 0)),
                "training_related_matches": int(related_counts.get(hashes["related_group_id"], 0)),
            })
    output = pd.DataFrame(rows)
    if not output.empty:
        output["internal_exact_duplicate"] = output.groupby("exact_group_id")["record_id"].transform("nunique").gt(1)
        output["internal_related_duplicate"] = output.groupby("related_group_id")["record_id"].transform("nunique").gt(1)
        output["blocks_independent_evaluation"] = (
            output["internal_exact_duplicate"]
            | output["internal_related_duplicate"]
            | output["training_exact_matches"].gt(0)
            | output["training_related_matches"].gt(0)
        )
    return output


def calculate_metrics(true: np.ndarray, predicted: np.ndarray, score: np.ndarray) -> dict[str, object]:
    precision, recall, f1, _ = precision_recall_fscore_support(
        true, predicted, average="binary", pos_label=1, zero_division=0
    )
    matrix = confusion_matrix(true, predicted, labels=[0, 1])
    tn, fp, fn, tp = matrix.ravel()
    return {
        "records": len(true),
        "legitimate_records": int((true == 0).sum()),
        "phishing_records": int((true == 1).sum()),
        "accuracy": accuracy_score(true, predicted),
        "precision_phishing": precision,
        "recall_phishing": recall,
        "f1_phishing": f1,
        "average_precision": average_precision_score(true, score),
        "true_negatives": int(tn),
        "false_positives": int(fp),
        "false_negatives": int(fn),
        "true_positives": int(tp),
        "threshold": FIXED_THRESHOLD,
    }


def subgroup_metrics(predictions: pd.DataFrame) -> pd.DataFrame:
    rows = []
    groups: list[tuple[str, str, pd.Index]] = [("global", "all", predictions.index)]
    for dimension in ("channel", "source_name", "length_group", "evaluated_text_source"):
        groups.extend(
            (dimension, str(value), indexes)
            for value, indexes in predictions.groupby(dimension).groups.items()
        )
    for dimension, value, indexes in groups:
        subset = predictions.loc[indexes]
        true = subset["y_true"].to_numpy(dtype=int)
        if set(true) != {0, 1}:
            rows.append({
                "dimension": dimension,
                "value": value,
                "records": len(subset),
                "status": "insufficient_classes",
            })
            continue
        row = calculate_metrics(
            true,
            subset["y_pred"].to_numpy(dtype=int),
            subset["positive_score"].to_numpy(dtype=float),
        )
        rows.append({"dimension": dimension, "value": value, "status": "calculated", **row})
    return pd.DataFrame(rows)


def ocr_comparison(frame: pd.DataFrame, model: object) -> tuple[pd.DataFrame, pd.DataFrame]:
    paired = frame.loc[frame["passed_ocr"].eq(True)].copy()
    if paired.empty:
        return pd.DataFrame(), pd.DataFrame()
    original = paired.copy()
    original["evaluation_subject"] = original["subject_original"]
    original["evaluation_text"] = original["text_original"]
    ocr = paired.copy()
    ocr["evaluation_subject"] = ocr["subject_ocr"]
    ocr["evaluation_text"] = ocr["text_ocr"]
    original_model = prepare_model_frame(original)
    ocr_model = prepare_model_frame(ocr)
    original_score = model.predict_proba(original_model)[:, 1]
    ocr_score = model.predict_proba(ocr_model)[:, 1]
    original_pred = model.predict(original_model).astype(int)
    ocr_pred = model.predict(ocr_model).astype(int)
    rows = []
    for index, row in enumerate(paired.itertuples(index=False)):
        original_counts = feature_counts(row.subject_original, row.text_original)
        ocr_counts = feature_counts(row.subject_ocr, row.text_ocr)
        rows.append({
            "record_id": row.record_id,
            "verified_label": int(row.verified_label),
            "channel": row.channel,
            "source_name": row.source_name,
            "text_similarity_ratio": SequenceMatcher(None, str(row.text_original), str(row.text_ocr)).ratio(),
            "original_prediction": int(original_pred[index]),
            "ocr_prediction": int(ocr_pred[index]),
            "prediction_changed": bool(original_pred[index] != ocr_pred[index]),
            "original_score": float(original_score[index]),
            "ocr_score": float(ocr_score[index]),
            "score_delta_ocr_minus_original": float(ocr_score[index] - original_score[index]),
            "length_delta": ocr_counts["message_length"] - original_counts["message_length"],
            "url_count_delta": ocr_counts["url_count"] - original_counts["url_count"],
            "special_char_delta": ocr_counts["special_char_count"] - original_counts["special_char_count"],
            "line_break_delta": str(row.text_ocr).count("\n") - str(row.text_original).count("\n"),
        })
    detail = pd.DataFrame(rows)
    metric_rows = []
    true = paired["verified_label"].astype(int).to_numpy()
    if set(true) == {0, 1}:
        metric_rows.append({"text_variant": "original", **calculate_metrics(true, original_pred, original_score)})
        metric_rows.append({"text_variant": "ocr", **calculate_metrics(true, ocr_pred, ocr_score)})
    return detail, pd.DataFrame(metric_rows)


def save_confusion(matrix: np.ndarray, output_dir: Path) -> None:
    figure_dir = output_dir / "figuras"
    figure_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(matrix, index=["true_0", "true_1"], columns=["pred_0", "pred_1"]).to_csv(
        output_dir / "matriz_confusion.csv", encoding="utf-8"
    )
    figure, axis = plt.subplots(figsize=(5.2, 4.3))
    image = axis.imshow(matrix, cmap="Blues")
    axis.set_xticks([0, 1], ["Legítimo", "Phishing"])
    axis.set_yticks([0, 1], ["Legítimo", "Phishing"])
    axis.set_xlabel("Predicción")
    axis.set_ylabel("Real")
    axis.set_title("Validación externa B3")
    for row in range(2):
        for column in range(2):
            axis.text(column, row, str(matrix[row, column]), ha="center", va="center")
    figure.colorbar(image, ax=axis, fraction=0.046, pad=0.04)
    figure.tight_layout()
    figure.savefig(figure_dir / "matriz_confusion.png", dpi=160)
    plt.close(figure)


def write_pending_outputs(output_dir: Path, validation: ValidationResult) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    validation.issues.to_csv(output_dir / "auditoria_esquema.csv", index=False, encoding="utf-8")
    pd.DataFrame(columns=[
        "record_id", "text_variant", "exact_group_id", "related_group_id",
        "internal_exact_duplicate", "internal_related_duplicate",
        "training_exact_matches", "training_related_matches", "blocks_independent_evaluation",
    ]).to_csv(output_dir / "auditoria_duplicados.csv", index=False, encoding="utf-8")
    pd.DataFrame(columns=[
        "dimension", "value", "status", "records", "legitimate_records", "phishing_records",
        "accuracy", "precision_phishing", "recall_phishing", "f1_phishing", "average_precision",
        "true_negatives", "false_positives", "false_negatives", "true_positives", "threshold",
    ]).to_csv(output_dir / "metricas.csv", index=False, encoding="utf-8")
    (output_dir / "STATUS.json").write_text(json.dumps({
        "status": validation.status,
        "external_validation_completed": False,
        "reason": "No hay corpus externo" if validation.status == "pending" else "El corpus no supera el esquema",
        "metrics_calculated": False,
    }, ensure_ascii=False, indent=2), encoding="utf-8")


def evaluate_external(frame: pd.DataFrame, output_dir: Path) -> dict[str, object]:
    verify_lock()
    validation = validate_external_corpus(frame, require_both_classes=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    validation.issues.to_csv(output_dir / "auditoria_esquema.csv", index=False, encoding="utf-8")
    if validation.status != "valid":
        write_pending_outputs(output_dir, validation)
        return {"status": validation.status, "external_validation_completed": False}

    duplicates = duplicate_audit(validation.normalized)
    duplicates.to_csv(output_dir / "auditoria_duplicados.csv", index=False, encoding="utf-8")
    if duplicates["blocks_independent_evaluation"].any():
        status = {
            "status": "blocked",
            "external_validation_completed": False,
            "reason": "Hay duplicados internos o coincidencias con el corpus de entrenamiento",
            "metrics_calculated": False,
        }
        (output_dir / "STATUS.json").write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")
        return status

    model = load_candidate()
    model_frame = prepare_model_frame(validation.normalized)
    if list(model_frame.columns) != MODEL_INPUT_COLUMNS:
        raise ExternalValidationError("El contrato de columnas de inferencia cambió")
    predicted = model.predict(model_frame).astype(int)
    score = model.predict_proba(model_frame)[:, 1]
    threshold_predicted = (score >= FIXED_THRESHOLD).astype(int)
    if not np.array_equal(predicted, threshold_predicted):
        raise ExternalValidationError("La predicción no coincide con el umbral congelado 0,5")

    audit = preprocessing_audit(validation.normalized, model_frame)
    audit.to_csv(output_dir / "auditoria_preprocesamiento.csv", index=False, encoding="utf-8")
    predictions = validation.normalized[[
        "record_id", "verified_label", "channel", "source_name", "language",
        "capture_type", "passed_ocr", "evaluated_text_source",
    ]].copy()
    predictions["message_length"] = model_frame["message_length"].to_numpy()
    predictions["length_group"] = np.where(predictions["message_length"] > LONG_THRESHOLD, "long", "short")
    predictions["y_true"] = predictions.pop("verified_label").astype(int)
    predictions["y_pred"] = predicted
    predictions["positive_score"] = score
    predictions["error_type"] = np.select(
        [
            predictions["y_true"].eq(1) & predictions["y_pred"].eq(0),
            predictions["y_true"].eq(0) & predictions["y_pred"].eq(1),
        ],
        ["false_negative", "false_positive"],
        default="correct",
    )
    predictions["text_preview"] = validation.normalized["evaluation_text"].map(protected_preview)
    predictions.to_csv(output_dir / "predicciones.csv", index=False, encoding="utf-8")
    errors_dir = output_dir / "analisis_errores"
    errors_dir.mkdir(parents=True, exist_ok=True)
    predictions.loc[predictions["error_type"].ne("correct")].to_csv(
        errors_dir / "errores.csv", index=False, encoding="utf-8"
    )
    metrics = subgroup_metrics(predictions)
    metrics.to_csv(output_dir / "metricas.csv", index=False, encoding="utf-8")
    matrix = confusion_matrix(predictions["y_true"], predictions["y_pred"], labels=[0, 1])
    save_confusion(matrix, output_dir)
    ocr_detail, ocr_metrics = ocr_comparison(validation.normalized, model)
    ocr_detail.to_csv(output_dir / "comparacion_ocr_detalle.csv", index=False, encoding="utf-8")
    ocr_metrics.to_csv(output_dir / "comparacion_ocr_metricas.csv", index=False, encoding="utf-8")
    status = {
        "status": "complete",
        "external_validation_completed": True,
        "records": len(predictions),
        "threshold": FIXED_THRESHOLD,
        "threshold_adjusted": False,
        "model_refit": False,
    }
    (output_dir / "STATUS.json").write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")
    return status

