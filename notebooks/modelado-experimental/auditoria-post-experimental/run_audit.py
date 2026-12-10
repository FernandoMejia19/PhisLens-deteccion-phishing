from __future__ import annotations

import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    precision_recall_fscore_support,
)


AUDIT_ROOT = Path(__file__).resolve().parent
EXPERIMENT_ROOT = AUDIT_ROOT.parent
PROJECT_ROOT = EXPERIMENT_ROOT.parents[1]
RESULTS_ROOT = AUDIT_ROOT / "resultados"
FIGURES_ROOT = AUDIT_ROOT / "figuras"

for folder in (RESULTS_ROOT, FIGURES_ROOT):
    folder.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(EXPERIMENT_ROOT))
from src.experiments import prepare_frame, prediction_scores  # noqa: E402


URGENCY_WORDS = {
    "urgent", "urgente", "immediately", "inmediatamente", "today", "hoy",
    "expire", "vence", "suspend",
}
CREDENTIAL_WORDS = {
    "password", "contraseña", "credential", "credencial", "login",
    "inicia sesión", "verify", "verifica",
}
URL_PATTERN = re.compile(
    r"(?i)(?:https?|hxxps?)://\S+|www\.\S+|<url>|\b[\w.-]+(?:\[\.\]|\.)(?:com|net|org|co|io|mx|ec)\b"
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalized(value: object) -> str:
    text = unicodedata.normalize("NFKC", "" if pd.isna(value) else str(value)).casefold()
    return re.sub(r"\s+", " ", text).strip()


def first_term_position(text: str, terms: set[str]) -> float:
    folded = normalized(text)
    positions = [folded.find(term) for term in terms if folded.find(term) >= 0]
    return min(positions) / max(len(folded), 1) if positions else np.nan


def first_url_position(text: str) -> float:
    match = URL_PATTERN.search(text)
    return match.start() / max(len(text), 1) if match else np.nan


def position_band(value: float) -> str:
    if pd.isna(value):
        return "ausente"
    if value < 1 / 3:
        return "inicio"
    if value < 2 / 3:
        return "medio"
    return "final"


def metrics(y_true: np.ndarray, y_pred: np.ndarray, scores: np.ndarray, positive: object) -> dict[str, float]:
    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true, y_pred, average="binary", pos_label=positive, zero_division=0
    )
    macro_precision, macro_recall, macro_f1, _ = precision_recall_fscore_support(
        y_true, y_pred, average="macro", zero_division=0
    )
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "positive_precision": float(precision),
        "positive_recall": float(recall),
        "positive_f1": float(f1),
        "macro_precision": float(macro_precision),
        "macro_recall": float(macro_recall),
        "macro_f1": float(macro_f1),
        "pr_auc": float(average_precision_score((y_true == positive).astype(int), scores)),
    }


def add_check(rows: list[dict[str, object]], check: str, status: str, evidence: str) -> None:
    rows.append({"verificacion": check, "estado": status, "evidencia": evidence})


def split_audit(task: str, checks: list[dict[str, object]]) -> tuple[dict[str, pd.DataFrame], dict]:
    folder = EXPERIMENT_ROOT / "splits" / task
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    parts = {
        split: pd.read_csv(folder / f"{split}.csv", low_memory=False)
        for split in ("train", "validation", "test")
    }
    groups = {split: set(frame["related_group_id"]) for split, frame in parts.items()}
    overlaps = {
        "train-validation": len(groups["train"] & groups["validation"]),
        "train-test": len(groups["train"] & groups["test"]),
        "validation-test": len(groups["validation"] & groups["test"]),
    }
    add_check(
        checks,
        f"{task}: grupos relacionados disjuntos",
        "PASS" if not any(overlaps.values()) else "FAIL",
        json.dumps(overlaps, ensure_ascii=False),
    )
    all_ids = pd.concat([frame[["id", "split"]] for frame in parts.values()], ignore_index=True)
    add_check(
        checks,
        f"{task}: cobertura y unicidad de IDs",
        "PASS" if len(all_ids) == manifest["records"] and all_ids["id"].is_unique else "FAIL",
        f"filas={len(all_ids)}, esperadas={manifest['records']}, IDs únicos={all_ids['id'].is_unique}",
    )
    source_path = PROJECT_ROOT / manifest["source_file"]
    actual_source_hash = sha256(source_path)
    add_check(
        checks,
        f"{task}: hash del dataset fuente",
        "PASS" if actual_source_hash == manifest["source_sha256"] else "FAIL",
        actual_source_hash,
    )

    dist_rows = []
    target = manifest["target"]
    for split, frame in parts.items():
        for dimension in (target, "source_dataset", "channel"):
            counts = frame[dimension].astype(str).value_counts(dropna=False)
            for value, count in counts.items():
                dist_rows.append({
                    "tarea": task,
                    "particion": split,
                    "dimension": dimension,
                    "valor": value,
                    "registros": int(count),
                    "proporcion_particion": float(count / len(frame)),
                })
    return parts, manifest, pd.DataFrame(dist_rows)


def recompute_task(
    task: str,
    parts: dict[str, pd.DataFrame],
    checks: list[dict[str, object]],
) -> tuple[object, pd.DataFrame, np.ndarray, np.ndarray, np.ndarray, dict[str, float]]:
    metadata = json.loads(
        (EXPERIMENT_ROOT / "artifacts" / f"{task}_best_pipeline.json").read_text(encoding="utf-8")
    )
    artifact = EXPERIMENT_ROOT / "artifacts" / f"{task}_best_pipeline.joblib"
    actual_hash = sha256(artifact)
    add_check(
        checks,
        f"{task}: integridad del Joblib",
        "PASS" if actual_hash == metadata["artifact_sha256"] else "FAIL",
        f"sha256={actual_hash}",
    )
    model = joblib.load(artifact)
    test = prepare_frame(parts["test"])
    target = metadata["target"]
    positive = metadata["positive_class"]
    y_true = test[target].to_numpy()
    if task == "binary":
        positive = int(positive)
    y_pred = model.predict(test)
    scores = prediction_scores(model, test, positive)
    computed = metrics(y_true, y_pred, scores, positive)
    reported = metadata["test_metrics"]
    differences = {key: abs(computed[key] - reported[key]) for key in computed}
    add_check(
        checks,
        f"{task}: métricas del Joblib sobre el test guardado",
        "PASS" if max(differences.values()) < 1e-12 else "FAIL",
        f"diferencia máxima={max(differences.values()):.3e}; test={len(test)}",
    )
    saved_predictions = pd.read_csv(
        EXPERIMENT_ROOT / "reports" / "error_analysis" / f"{task}_test_predictions.csv"
    )
    predictions_match = (
        len(saved_predictions) == len(y_pred)
        and saved_predictions["y_pred"].astype(str).tolist() == pd.Series(y_pred).astype(str).tolist()
    )
    add_check(
        checks,
        f"{task}: predicciones guardadas",
        "PASS" if predictions_match else "FAIL",
        f"coinciden={predictions_match}, filas={len(saved_predictions)}",
    )
    return model, test, y_true, y_pred, scores, computed


def subgroup_metrics(frame: pd.DataFrame, y_true: np.ndarray, y_pred: np.ndarray, column: str) -> pd.DataFrame:
    rows = []
    for value, index in frame.groupby(column, sort=True).groups.items():
        positions = frame.index.get_indexer(index)
        true = y_true[positions]
        pred = y_pred[positions]
        precision, recall, f1, _ = precision_recall_fscore_support(
            true, pred, average="binary", pos_label=1, zero_division=0
        )
        rows.append({
            "dimension": column,
            "valor": value,
            "registros": len(index),
            "phishing_reales": int((true == 1).sum()),
            "verdaderos_positivos": int(((true == 1) & (pred == 1)).sum()),
            "falsos_negativos": int(((true == 1) & (pred == 0)).sum()),
            "accuracy": accuracy_score(true, pred),
            "precision_phishing": precision,
            "recall_phishing": recall,
            "f1_phishing": f1,
        })
    return pd.DataFrame(rows)


def summarize_numeric(frame: pd.DataFrame, group: str, columns: list[str]) -> pd.DataFrame:
    rows = []
    for group_value, subset in frame.groupby(group, sort=False):
        for column in columns:
            values = pd.to_numeric(subset[column], errors="coerce")
            rows.append({
                "grupo": group_value,
                "variable": column,
                "registros": len(values),
                "media": values.mean(),
                "mediana": values.median(),
                "p25": values.quantile(0.25),
                "p75": values.quantile(0.75),
                "minimo": values.min(),
                "maximo": values.max(),
                "proporcion_mayor_cero": (values > 0).mean(),
            })
    return pd.DataFrame(rows)


def marker_prevalence(frame: pd.DataFrame) -> pd.DataFrame:
    patterns = {
        "url_enmascarada": r"(?i)<url>",
        "url_hxxp": r"(?i)hxxps?://",
        "punto_desactivado": r"\[\.\]",
        "salto_excel": r"(?i)_x000d_",
        "placeholder_mayusculas": r"<[A-ZÁÉÍÓÚÑ_]{3,}>",
        "html": r"(?i)<(?:html|body|div|table|a|img|br)\b|&(?:nbsp|amp|lt|gt);",
    }
    work = frame.copy()
    work["texto_auditoria"] = (
        work["subject"].fillna("").astype(str) + "\n" + work["message"].fillna("").astype(str)
    )
    rows = []
    for (source, label), subset in work.groupby(["source_dataset", "is_phishing"]):
        for marker, pattern in patterns.items():
            present = subset["texto_auditoria"].str.contains(pattern, regex=True, na=False)
            rows.append({
                "source_dataset": source,
                "is_phishing": int(label),
                "marcador": marker,
                "registros": len(subset),
                "con_marcador": int(present.sum()),
                "prevalencia": float(present.mean()),
            })
    return pd.DataFrame(rows)


def leave_source_out_feasibility(frame: pd.DataFrame, target: str) -> pd.DataFrame:
    rows = []
    all_classes = set(frame[target].astype(str))
    for source in sorted(frame["source_dataset"].unique()):
        train_candidate = frame.loc[frame["source_dataset"].ne(source)]
        holdout = frame.loc[frame["source_dataset"].eq(source)]
        train_classes = set(train_candidate[target].astype(str))
        holdout_classes = set(holdout[target].astype(str))
        rows.append({
            "fuente_excluida": source,
            "registros_holdout": len(holdout),
            "clases_holdout": "|".join(sorted(holdout_classes)),
            "clases_entrenamiento_restante": "|".join(sorted(train_classes)),
            "entrenamiento_con_todas_las_clases": train_classes == all_classes,
            "holdout_con_todas_las_clases": holdout_classes == all_classes,
        })
    return pd.DataFrame(rows)


def vocabulary_fit_evidence(model: object, train: pd.DataFrame, validation: pd.DataFrame) -> dict[str, int]:
    vectorizer = model.named_steps["features"].named_transformers_["text"]
    vocabulary = set(vectorizer.vocabulary_)
    analyzer = vectorizer.build_analyzer()

    def observed(frame: pd.DataFrame) -> set[str]:
        found: set[str] = set()
        prepared = prepare_frame(frame)
        for text in prepared["model_text"]:
            found.update(token for token in analyzer(text) if token in vocabulary)
        return found

    train_terms = observed(train)
    validation_terms = observed(validation)
    return {
        "vocabulario": len(vocabulary),
        "vocabulario_observado_train": len(train_terms),
        "vocabulario_observado_validation": len(validation_terms),
        "terminos_vocabulario_solo_validation": len((validation_terms - train_terms) & vocabulary),
    }


def top_features(model: object) -> pd.DataFrame:
    names = model.named_steps["features"].get_feature_names_out()
    if "selector" in model.named_steps:
        names = names[model.named_steps["selector"].get_support()]
    importance = model.named_steps["classifier"].feature_importances_
    result = pd.DataFrame({"feature": names, "importancia": importance})
    result["tipo"] = np.where(result["feature"].str.startswith("text__"), "texto", "estructural")
    return result.sort_values("importancia", ascending=False).reset_index(drop=True)


def inventory() -> pd.DataFrame:
    rows = []
    for path in sorted(EXPERIMENT_ROOT.rglob("*")):
        if not path.is_file() or AUDIT_ROOT in path.parents or "__pycache__" in path.parts:
            continue
        rows.append({
            "archivo": path.relative_to(PROJECT_ROOT).as_posix(),
            "bytes": path.stat().st_size,
            "sha256": sha256(path),
        })
    return pd.DataFrame(rows)


def audit_inventory() -> pd.DataFrame:
    manifest_path = RESULTS_ROOT / "manifest_auditoria.csv"
    rows = []
    for path in sorted(AUDIT_ROOT.rglob("*")):
        if not path.is_file() or path == manifest_path or "__pycache__" in path.parts:
            continue
        rows.append({
            "archivo": path.relative_to(AUDIT_ROOT).as_posix(),
            "bytes": path.stat().st_size,
            "sha256": sha256(path),
        })
    return pd.DataFrame(rows)


def main() -> None:
    checks: list[dict[str, object]] = []
    distributions = []
    binary_parts, binary_manifest, binary_dist = split_audit("binary", checks)
    types_parts, types_manifest, types_dist = split_audit("types", checks)
    distributions.extend([binary_dist, types_dist])

    binary_model, binary_test, y_true, y_pred, scores, binary_metrics = recompute_task(
        "binary", binary_parts, checks
    )
    types_model, types_test, types_true, types_pred, types_scores, types_metrics = recompute_task(
        "types", types_parts, checks
    )

    matrix = confusion_matrix(y_true, y_pred, labels=[0, 1])
    tn, fp, fn, tp = matrix.ravel()
    add_check(
        checks,
        "binary: matriz y conteo de errores",
        "PASS" if (fp, fn) == (12, 43) else "FAIL",
        f"TN={tn}, FP={fp}, FN={fn}, TP={tp}",
    )

    notebook_path = EXPERIMENT_ROOT / "reports" / "03_resultados_modelos.ipynb"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    code_cells = [cell for cell in notebook["cells"] if cell["cell_type"] == "code"]
    errors = [
        output for cell in code_cells for output in cell.get("outputs", [])
        if output.get("output_type") == "error"
    ]
    unexecuted = [cell for cell in code_cells if cell.get("execution_count") is None]
    add_check(
        checks,
        "notebook: ejecución completa",
        "PASS" if not errors and not unexecuted else "FAIL",
        f"celdas_codigo={len(code_cells)}, errores={len(errors)}, sin_ejecutar={len(unexecuted)}",
    )

    fit_evidence = vocabulary_fit_evidence(
        binary_model, binary_parts["train"], binary_parts["validation"]
    )
    final_training_records = len(binary_parts["train"]) + len(binary_parts["validation"])
    add_check(
        checks,
        "binary: ajuste del pipeline final",
        "WARN",
        (
            f"Joblib final ajustado con train+validation={final_training_records}; "
            f"términos del vocabulario observados solo en validation={fit_evidence['terminos_vocabulario_solo_validation']}"
        ),
    )
    selector = binary_model.named_steps["selector"]
    add_check(
        checks,
        "binary: selección de variables serializada",
        "PASS" if int(selector.get_support().sum()) == 2000 else "FAIL",
        f"entrada={selector.n_features_in_}, seleccionadas={int(selector.get_support().sum())}",
    )
    add_check(
        checks,
        "binary: definición de PR-AUC",
        "PASS",
        "average_precision_score con clase positiva is_phishing=1; corresponde a Average Precision",
    )

    prediction_frame = binary_test.copy().reset_index(drop=True)
    prediction_frame["y_pred"] = y_pred
    prediction_frame["positive_score"] = scores
    prediction_frame["resultado"] = np.select(
        [
            prediction_frame["is_phishing"].eq(1) & prediction_frame["y_pred"].eq(0),
            prediction_frame["is_phishing"].eq(1) & prediction_frame["y_pred"].eq(1),
        ],
        ["falso_negativo", "verdadero_positivo"],
        default="otro",
    )
    phishing = prediction_frame.loc[prediction_frame["is_phishing"].eq(1)].copy()
    phishing["texto_auditoria"] = (
        phishing["subject"].fillna("").astype(str) + "\n" + phishing["message"].fillna("").astype(str)
    )
    phishing["posicion_url"] = phishing["texto_auditoria"].map(first_url_position)
    phishing["posicion_urgencia"] = phishing["texto_auditoria"].map(
        lambda value: first_term_position(value, URGENCY_WORDS)
    )
    phishing["posicion_credencial"] = phishing["texto_auditoria"].map(
        lambda value: first_term_position(value, CREDENTIAL_WORDS)
    )
    phishing["posicion_primera_senal"] = phishing[
        ["posicion_url", "posicion_urgencia", "posicion_credencial"]
    ].min(axis=1, skipna=True)
    safe_length = phishing["message_length"].clip(lower=1)
    phishing["urls_por_1000_caracteres"] = phishing["url_count"] / safe_length * 1000
    phishing["especiales_por_1000_caracteres"] = phishing["special_char_count"] / safe_length * 1000
    phishing["urgencia_por_1000_caracteres"] = phishing["urgency_term_count"] / safe_length * 1000
    phishing["credenciales_por_1000_caracteres"] = phishing["credential_term_count"] / safe_length * 1000

    numeric_columns = [
        "message_length", "url_count", "special_char_count", "urgency_term_count",
        "credential_term_count", "positive_score", "posicion_url", "posicion_urgencia",
        "posicion_credencial", "posicion_primera_senal", "urls_por_1000_caracteres",
        "especiales_por_1000_caracteres", "urgencia_por_1000_caracteres",
        "credenciales_por_1000_caracteres",
    ]
    summarize_numeric(phishing, "resultado", numeric_columns).to_csv(
        RESULTS_ROOT / "comparacion_fn_tp.csv", index=False, encoding="utf-8"
    )
    phishing["fuente_resultado"] = phishing["source_dataset"] + "|" + phishing["resultado"]
    summarize_numeric(phishing, "fuente_resultado", numeric_columns).to_csv(
        RESULTS_ROOT / "comparacion_fn_tp_por_fuente.csv", index=False, encoding="utf-8"
    )

    quantiles = phishing["message_length"].quantile([0.25, 0.5, 0.75]).tolist()
    bins = [-np.inf, *quantiles, np.inf]
    labels = ["Q1_mas_cortos", "Q2", "Q3", "Q4_mas_largos"]
    phishing["cuartil_longitud"] = pd.cut(
        phishing["message_length"], bins=bins, labels=labels, include_lowest=True, duplicates="drop"
    )
    length_rows = []
    for quartile, subset in phishing.groupby("cuartil_longitud", observed=True):
        length_rows.append({
            "cuartil_longitud": quartile,
            "limite_min_observado": int(subset["message_length"].min()),
            "limite_max_observado": int(subset["message_length"].max()),
            "phishing": len(subset),
            "falsos_negativos": int(subset["resultado"].eq("falso_negativo").sum()),
            "tasa_fn": float(subset["resultado"].eq("falso_negativo").mean()),
        })
    pd.DataFrame(length_rows).to_csv(
        RESULTS_ROOT / "fn_por_cuartil_longitud.csv", index=False, encoding="utf-8"
    )

    false_negatives = phishing.loc[phishing["resultado"].eq("falso_negativo")].copy()
    false_negatives.groupby(["source_dataset", "channel"], dropna=False).size().reset_index(name="falsos_negativos").to_csv(
        RESULTS_ROOT / "fn_por_fuente_canal.csv", index=False, encoding="utf-8"
    )
    position_rows = []
    for outcome, subset in phishing.groupby("resultado"):
        for signal in ("posicion_url", "posicion_urgencia", "posicion_credencial", "posicion_primera_senal"):
            counts = subset[signal].map(position_band).value_counts()
            for band in ("inicio", "medio", "final", "ausente"):
                position_rows.append({
                    "grupo": outcome,
                    "senal": signal,
                    "zona": band,
                    "registros": int(counts.get(band, 0)),
                    "proporcion": float(counts.get(band, 0) / len(subset)),
                })
    pd.DataFrame(position_rows).to_csv(
        RESULTS_ROOT / "posicion_senales_fn_tp.csv", index=False, encoding="utf-8"
    )

    source_channel = pd.concat([
        subgroup_metrics(binary_test, y_true, y_pred, "source_dataset"),
        subgroup_metrics(binary_test, y_true, y_pred, "channel"),
    ], ignore_index=True)
    source_channel.to_csv(RESULTS_ROOT / "metricas_por_fuente_canal.csv", index=False, encoding="utf-8")

    all_binary = pd.concat(binary_parts.values(), ignore_index=True)
    leave_source_out_feasibility(all_binary, "is_phishing").to_csv(
        RESULTS_ROOT / "viabilidad_fuente_fuera_binario.csv", index=False, encoding="utf-8"
    )
    all_types = pd.concat(types_parts.values(), ignore_index=True)
    leave_source_out_feasibility(all_types, "phishing_type").to_csv(
        RESULTS_ROOT / "viabilidad_fuente_fuera_modalidades.csv", index=False, encoding="utf-8"
    )
    modality = pd.concat([
        pd.crosstab(all_types["phishing_type"], all_types["source_dataset"]).reset_index().assign(dimension="fuente"),
        pd.crosstab(all_types["phishing_type"], all_types["channel"]).reset_index().assign(dimension="canal"),
    ], ignore_index=True, sort=False)
    modality.to_csv(RESULTS_ROOT / "asociacion_modalidad_fuente_canal.csv", index=False, encoding="utf-8")

    marker_prevalence(all_binary).to_csv(
        RESULTS_ROOT / "marcadores_artificiales_por_fuente_clase.csv", index=False, encoding="utf-8"
    )
    top_features(binary_model).head(200).to_csv(
        RESULTS_ROOT / "principales_variables_random_forest.csv", index=False, encoding="utf-8"
    )
    pd.concat(distributions, ignore_index=True).to_csv(
        RESULTS_ROOT / "distribuciones_particiones.csv", index=False, encoding="utf-8"
    )
    pd.DataFrame(checks).to_csv(RESULTS_ROOT / "verificaciones.csv", index=False, encoding="utf-8")
    inventory().to_csv(RESULTS_ROOT / "inventario_artefactos_previos.csv", index=False, encoding="utf-8")

    summary = {
        "binary_metrics_recomputed": binary_metrics,
        "types_metrics_recomputed": types_metrics,
        "binary_confusion": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
        "binary_positive_class": 1,
        "types_positive_class": "spear_phishing",
        "pr_auc_implementation": "sklearn.metrics.average_precision_score",
        "binary_fit_evidence": fit_evidence,
        "binary_split_records": binary_manifest["split_records"],
        "types_split_records": types_manifest["split_records"],
        "notebook_sha256": sha256(notebook_path),
        "audit_script_sha256_before_report": sha256(Path(__file__)),
    }
    (RESULTS_ROOT / "resumen_auditoria.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    figure, axis = plt.subplots(figsize=(8, 4.8))
    for outcome, color in (("verdadero_positivo", "#2563eb"), ("falso_negativo", "#dc2626")):
        values = phishing.loc[phishing["resultado"].eq(outcome), "message_length"]
        axis.hist(values, bins=30, alpha=0.55, density=True, label=outcome.replace("_", " "), color=color)
    axis.set_xlabel("Longitud del mensaje (caracteres)")
    axis.set_ylabel("Densidad")
    axis.set_title("Longitud de falsos negativos y verdaderos positivos")
    axis.legend()
    figure.tight_layout()
    figure.savefig(FIGURES_ROOT / "longitud_fn_vs_tp.png", dpi=160)
    plt.close(figure)

    plot_source = source_channel.loc[source_channel["dimension"].eq("source_dataset")]
    figure, axis = plt.subplots(figsize=(8, 4.8))
    axis.bar(plot_source["valor"], plot_source["recall_phishing"], color="#336b87")
    axis.set_ylim(0, 1.05)
    axis.set_ylabel("Recall phishing")
    axis.set_title("Recall del detector binario por fuente")
    axis.tick_params(axis="x", rotation=20)
    figure.tight_layout()
    figure.savefig(FIGURES_ROOT / "recall_por_fuente.png", dpi=160)
    plt.close(figure)

    audit_inventory().to_csv(
        RESULTS_ROOT / "manifest_auditoria.csv", index=False, encoding="utf-8"
    )

    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
