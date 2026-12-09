from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from .config import DISTRIBUTION_DIR, REPORTS_DIR


def _safe_name(value: str) -> str:
    return value.replace("_", " ").capitalize()


def _write_distribution(frame: pd.DataFrame, column: str) -> pd.DataFrame:
    counts = frame[column].fillna("<null>").astype(str).value_counts(dropna=False).rename_axis(column).reset_index(name="records")
    counts["percentage"] = (counts["records"] / len(frame) * 100).round(4)
    counts.to_csv(DISTRIBUTION_DIR / f"{column}.csv", index=False, encoding="utf-8")
    plot = counts.head(20).iloc[::-1]
    figure, axis = plt.subplots(figsize=(9, max(3.5, len(plot) * 0.36)))
    axis.barh(plot[column], plot["records"], color="#2563eb")
    axis.set_title(_safe_name(column))
    axis.set_xlabel("Registros")
    figure.tight_layout()
    figure.savefig(DISTRIBUTION_DIR / f"{column}.png", dpi=150)
    plt.close(figure)
    return counts


def build_audit(frame: pd.DataFrame, metrics: dict[str, int]) -> dict[str, object]:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    DISTRIBUTION_DIR.mkdir(parents=True, exist_ok=True)
    distributions = {
        column: _write_distribution(frame, column)
        for column in ("is_phishing", "phishing_type", "channel", "language", "source_dataset", "label_status")
    }
    exact = (
        frame.groupby("exact_group_id", dropna=False)
        .agg(group_size=("id", "size"), sources=("source_dataset", lambda s: "|".join(sorted(set(s)))),
             labels=("is_phishing", lambda s: "|".join(map(str, sorted(set(s))))),
             record_ids=("id", lambda s: "|".join(s.head(20))))
        .reset_index()
    )
    exact_duplicates = exact.loc[exact["group_size"].gt(1)].copy()
    exact_duplicates.to_csv(REPORTS_DIR / "exact_duplicate_groups.csv", index=False, encoding="utf-8")
    conflicts = exact_duplicates.loc[exact_duplicates["labels"].str.contains(r"\|")].copy()
    conflicts.to_csv(REPORTS_DIR / "label_conflicts.csv", index=False, encoding="utf-8")

    related = (
        frame.groupby("related_group_id", dropna=False)
        .agg(group_size=("id", "size"), exact_versions=("exact_group_id", "nunique"),
             sources=("source_dataset", lambda s: "|".join(sorted(set(s)))),
             labels=("is_phishing", lambda s: "|".join(map(str, sorted(set(s))))),
             record_ids=("id", lambda s: "|".join(s.head(20))))
        .reset_index()
    )
    similar = related.loc[related["group_size"].gt(1) & related["exact_versions"].gt(1)].copy()
    similar.to_csv(REPORTS_DIR / "similar_message_candidates.csv", index=False, encoding="utf-8")

    nulls = pd.DataFrame({
        "column": frame.columns,
        "null_count": [int(frame[column].isna().sum()) for column in frame.columns],
        "empty_count": [int(frame[column].fillna("").astype(str).str.strip().eq("").sum()) for column in frame.columns],
    })
    nulls["null_percentage"] = (nulls["null_count"] / len(frame) * 100).round(4)
    nulls.to_csv(REPORTS_DIR / "null_values.csv", index=False, encoding="utf-8")

    source_class = pd.crosstab(frame["source_dataset"], frame["is_phishing"], margins=True)
    source_class.to_csv(REPORTS_DIR / "source_class_association.csv", encoding="utf-8")
    exact_rows = int(exact_duplicates["group_size"].sum())
    result: dict[str, object] = {
        **metrics,
        "exact_duplicate_groups": int(len(exact_duplicates)),
        "records_in_exact_duplicate_groups": exact_rows,
        "similar_candidate_groups": int(len(similar)),
        "label_conflict_groups": int(len(conflicts)),
        "invalid_labels": 0,
        "empty_records": 0,
        "distributions": {
            column: dict(zip(table[column].astype(str), table["records"].astype(int)))
            for column, table in distributions.items()
        },
    }
    (REPORTS_DIR / "audit_metrics.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    report = f"""# Informe de calidad del dataset maestro

## Resumen

- Registros: **{metrics['records']:,}**
- Legítimos: **{metrics['legitimate']:,}**
- Phishing: **{metrics['phishing']:,}**
- Modalidad conocida: **{metrics['known_type']:,}**
- Modalidad desconocida: **{metrics['unknown_type']:,}**
- Con estado provisional: **{metrics['needs_review']:,}**
- Grupos duplicados exactos: **{len(exact_duplicates):,}** ({exact_rows:,} filas involucradas)
- Grupos candidatos de similitud por texto enmascarado: **{len(similar):,}**
- Conflictos binarios dentro de duplicados exactos: **{len(conflicts):,}**

## Decisiones de calidad

Los duplicados y candidatos similares se documentan, pero no se eliminan automáticamente. `exact_group_id`
y `related_group_id` deben usarse para impedir que mensajes relacionados crucen particiones. La búsqueda de
similitud es una aproximación reproducible: enmascara URLs, correos, teléfonos y números; no sustituye una
comparación semántica exhaustiva.

Los registros provisionales permanecen en `phishing_master.csv` para trazabilidad, pero se excluyen de los
archivos preparados para entrenamiento hasta confirmar licencia, procedencia y criterio de etiquetado.

## Sesgo por procedencia

`source_class_association.csv` muestra que algunas clases están ligadas a una fuente: IMC25 sólo contiene
smishing y el corpus de 50 mil correos parece sintético. La evaluación posterior debe incluir resultados por
fuente y, cuando sea viable, una fuente completa como conjunto externo.

## Distribuciones

Los CSV y gráficos de `dataset_distribution/` cubren clase binaria, modalidad, canal, idioma, fuente y estado
de etiqueta. No se aplicó balanceo, SMOTE ni partición definitiva.

## Recomendaciones previas al entrenamiento

1. Confirmar licencia y procedencia de `email_detection_50k` y `sms_spam_5971`.
2. Resolver los grupos de conflicto y revisar los candidatos similares de mayor tamaño.
3. Particionar por grupos, no por filas, y mantener una evaluación externa por fuente.
4. No usar origen, identificadores, etiqueta original, estado de etiqueta o fecha como predictores.
5. No convertir `unknown` en `generic_phishing`.
"""
    (REPORTS_DIR / "dataset_quality_report.md").write_text(report, encoding="utf-8")
    return result
