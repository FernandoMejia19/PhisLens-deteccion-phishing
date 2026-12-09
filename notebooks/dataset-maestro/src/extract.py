from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

from .config import REPORTS_DIR, SOURCES, SourceSpec


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_source(spec: SourceSpec, *, strings: bool = False) -> pd.DataFrame:
    options: dict[str, object] = {
        "sep": spec.separator,
        "low_memory": False,
        "encoding": "utf-8",
    }
    if strings:
        options.update(dtype=str, keep_default_na=False)
    return pd.read_csv(spec.path, **options)


def _label_columns(frame: pd.DataFrame) -> list[str]:
    markers = ("label", "target", "phish", "etiqueta", "class", "spam", "scam_type", "veredicto")
    return [column for column in frame.columns if any(marker in column.casefold() for marker in markers)]


def build_inventory() -> pd.DataFrame:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, object]] = []
    sections = [
        "# Inventario de datasets",
        "",
        "El inventario distingue fuentes canónicas, copias, datos ambiguos y derivados. "
        "Los archivos originales no se modifican.",
        "",
    ]
    for spec in SOURCES:
        frame = read_source(spec)
        column_details = []
        for column in frame.columns:
            column_details.append({
                "column": column,
                "dtype": str(frame[column].dtype),
                "null_pct": round(float(frame[column].isna().mean() * 100), 4),
            })
        labels = {
            column: {str(key): int(value) for key, value in frame[column].value_counts(dropna=False).head(30).items()}
            for column in _label_columns(frame)
        }
        row = {
            "source_dataset": spec.name,
            "path": spec.relative_path,
            "format": "CSV",
            "separator": spec.separator,
            "records": int(len(frame)),
            "columns": int(len(frame.columns)),
            "size_bytes": int(spec.path.stat().st_size),
            "sha256": sha256(spec.path),
            "duplicates": int(frame.duplicated().sum()),
            "license": spec.license,
            "role": spec.role,
            "decision": spec.decision,
            "provenance": spec.provenance,
            "column_names": json.dumps(list(frame.columns), ensure_ascii=False),
            "column_details": json.dumps(column_details, ensure_ascii=False),
            "label_distribution": json.dumps(labels, ensure_ascii=False),
        }
        rows.append(row)
        sections.extend([
            f"## {spec.name}", "",
            f"- Ruta: `{spec.relative_path}`",
            f"- Formato: CSV (`{spec.separator}`)",
            f"- Tamaño: {spec.path.stat().st_size:,} bytes",
            f"- Registros: {len(frame):,}",
            f"- Columnas: {len(frame.columns):,}",
            f"- Filas duplicadas: {frame.duplicated().sum():,}",
            f"- Licencia: {spec.license}",
            f"- Procedencia: {spec.provenance}",
            f"- Decisión: `{spec.decision}`", "",
            "| Columna | Tipo | Nulos |", "|---|---:|---:|",
        ])
        for detail in column_details:
            sections.append(f"| `{detail['column']}` | `{detail['dtype']}` | {detail['null_pct']:.2f}% |")
        if labels:
            sections.extend(["", "**Distribución de etiquetas**", "", "```json", json.dumps(labels, ensure_ascii=False, indent=2), "```"])
        sections.append("")
    inventory = pd.DataFrame(rows)
    inventory.to_csv(REPORTS_DIR / "dataset_inventory.csv", index=False, encoding="utf-8")
    (REPORTS_DIR / "dataset_inventory.md").write_text("\n".join(sections), encoding="utf-8")
    return inventory
