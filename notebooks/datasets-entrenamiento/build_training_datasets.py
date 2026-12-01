"""Construye datasets de correo y SMS, con cuadernos reproducibles para PhisLens."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

import nbformat as nbf
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold


PROJECT = Path(__file__).resolve().parents[2]
ROOT = Path(__file__).resolve().parent
SEED = 42

COMMON_COLUMNS = [
    "record_id", "source_dataset", "source_version", "channel", "language",
    "subject", "text", "is_phishing", "attack_type", "targeting", "scam_theme",
    "label_original", "label_status", "group_id", "split", "collection_date",
    "license", "is_synthetic", "is_translated", "quality_flags",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalize_text(value: Any) -> str:
    text = str(value or "").casefold()
    text = re.sub(r"\s+", " ", text).strip()
    return text


def text_group(value: Any, prefix: str) -> str:
    value_hash = hashlib.sha256(normalize_text(value).encode("utf-8")).hexdigest()[:20]
    return f"{prefix}:{value_hash}"


def grouped_splits(frame: pd.DataFrame, label: str) -> pd.Series:
    splitter = StratifiedGroupKFold(n_splits=20, shuffle=True, random_state=SEED)
    folds = pd.Series(index=frame.index, dtype="int64")
    for fold, (_, held) in enumerate(
        splitter.split(frame, y=frame[label], groups=frame["group_id"])
    ):
        folds.iloc[held] = fold
    return folds.map(lambda fold: "train" if fold < 14 else "validation" if fold < 17 else "test")


def write_dataset(folder: Path, frame: pd.DataFrame, metadata: dict[str, Any]) -> dict[str, Any]:
    data_dir = folder / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    frame = frame[COMMON_COLUMNS].copy()
    for split in ("train", "validation", "test"):
        frame.loc[frame["split"].eq(split)].to_csv(
            data_dir / f"{split}.csv", index=False, encoding="utf-8"
        )
    frame.to_csv(data_dir / "all.csv", index=False, encoding="utf-8")

    def safe_distribution(series: pd.Series) -> dict[str, int]:
        distribution: dict[str, int] = {}
        for key, value in series.value_counts(dropna=False).items():
            if pd.isna(key):
                safe_key = "<null>"
            elif str(key) == "":
                safe_key = "<empty>"
            else:
                safe_key = str(key)
            distribution[safe_key] = int(value)
        return distribution

    metadata["generated"] = {
        "records": int(len(frame)),
        "columns": COMMON_COLUMNS,
        "split_distribution": frame["split"].value_counts().to_dict(),
        "is_phishing_distribution": safe_distribution(frame["is_phishing"]),
        "scam_theme_distribution": safe_distribution(frame["scam_theme"]),
        "group_overlap": {
            "train_validation": len(set(frame.loc[frame.split.eq("train"), "group_id"]) & set(frame.loc[frame.split.eq("validation"), "group_id"])),
            "train_test": len(set(frame.loc[frame.split.eq("train"), "group_id"]) & set(frame.loc[frame.split.eq("test"), "group_id"])),
            "validation_test": len(set(frame.loc[frame.split.eq("validation"), "group_id"]) & set(frame.loc[frame.split.eq("test"), "group_id"])),
        },
    }
    metadata["files"] = {
        path.name: {"sha256": sha256(path), "bytes": path.stat().st_size}
        for path in sorted(data_dir.glob("*.csv"))
    }
    (folder / "manifest.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return metadata


def build_email() -> tuple[pd.DataFrame, dict[str, Any]]:
    source = PROJECT / "notebooks/data/processed/spaphish_v5/spaphish_v5_corpus.csv"
    raw = pd.read_csv(source)
    frame = pd.DataFrame({
        "record_id": raw["record_id"],
        "source_dataset": "spaphish_v5",
        "source_version": "5",
        "channel": "email",
        "language": raw["language"],
        "subject": "",
        "text": raw["text"],
        "is_phishing": raw["target"].astype(int),
        "attack_type": raw["target"].map({0: "", 1: "email_phishing"}),
        "targeting": "unknown",
        "scam_theme": "",
        "label_original": raw["target"].astype(str),
        "label_status": "verified",
        "group_id": raw["group_id"],
        "split": raw["split"],
        "collection_date": "",
        "license": "CC BY 4.0",
        "is_synthetic": False,
        "is_translated": False,
        "quality_flags": "",
    })
    return frame, {
        "name": "SpaPhish V5 preparado para detección binaria de correo",
        "task": "binary_email_phishing",
        "status": "ready_with_review_note",
        "source": "https://data.mendeley.com/datasets/hz2d6gz7pc/5",
        "doi": "10.17632/hz2d6gz7pc.5",
        "collectors": [
            "Lázaro Bustio-Martínez", "Viviana Fuentes-Fuentes", "Luisa Fernanda Agudelo-Fuentes",
            "Vitali Herrera-Semenets", "Darian Llanes-Guilarte", "Felipe Antonio Trujillo-Fernández",
            "Carlos Antonio Cardeña-Matamoros", "Carlos Francisco Betancourt-Moreno",
            "Joshua Ismael Haase-Hernández", "Andrés Guillermo Molano-Jiménez", "Jan van den Berg",
        ],
        "collection_range": "2014-06-07 a 2025-10-27 (1.371 fechas parseables; 24 ausentes)",
        "collection_method": "Correos reales en español de buzones personales e institucionales gestionados por los autores, anonimizados y anotados manualmente.",
        "license": "CC BY 4.0",
        "source_file": {"path": str(source.relative_to(PROJECT)), "sha256": sha256(source)},
        "training_note": "El texto es predictor base. Quedan 142 pares candidatos de similitud que cruzan splits y deben revisarse antes del experimento definitivo.",
    }


def build_spear() -> tuple[pd.DataFrame, dict[str, Any]]:
    source = PROJECT / "notebooks/data/spear-pish/SpearPhishMX_dataset_publico.csv"
    raw = pd.read_csv(source, sep=";")
    combined = raw["asunto"].fillna("") + "\n\n" + raw["cuerpo_sanitizado"].fillna("")
    frame = pd.DataFrame({
        "record_id": (
            "spearphishmx:" + raw["hash"].astype(str) + ":" + raw["id_original"].astype(str)
        ),
        "source_dataset": "spearphishmx_v1",
        "source_version": "1",
        "channel": "email",
        "language": "es",
        "subject": raw["asunto"].fillna(""),
        "text": combined.str.strip(),
        "is_phishing": raw["etiqueta"].astype(int),
        "attack_type": raw["etiqueta"].map({0: "", 1: "email_phishing"}),
        "targeting": raw["etiqueta"].map({0: "", 1: "spear"}),
        "scam_theme": "",
        "label_original": raw["etiqueta"].astype(str),
        "label_status": "verified",
        "group_id": combined.map(lambda value: text_group(value, "spearphishmx")),
        "collection_date": "",
        "license": "CC BY 4.0",
        "is_synthetic": False,
        "is_translated": False,
        "quality_flags": raw.apply(
            lambda row: "missing_subject" if pd.isna(row["asunto"]) else "", axis=1
        ),
    })
    frame["split"] = grouped_splits(frame, "is_phishing")
    return frame, {
        "name": "SpearPhishMX V1 preparado para detección binaria de spear phishing",
        "task": "binary_spear_phishing",
        "status": "ready",
        "source": "https://data.mendeley.com/datasets/h4bxjk84jb/1",
        "doi": "10.17632/h4bxjk84jb.1",
        "collectors": ["Juan Manuel Díaz", "Alfonso Martínez Cruz", "Lázaro Bustio Martínez"],
        "collection_range": "agosto de 2025 a enero de 2026",
        "collection_method": "Correos en español recopilados para estudiar personalización; publicación sanitizada con PII anonimizada y URLs desactivadas.",
        "license": "CC BY 4.0",
        "source_file": {"path": str(source.relative_to(PROJECT)), "sha256": sha256(source)},
        "training_note": "Entrenar con asunto y cuerpo sanitizado. Agrupar duplicados exactos; no usar hash, id_original o destinatario normalizado como predictores.",
    }


def build_smishing() -> tuple[pd.DataFrame, dict[str, Any]]:
    source = PROJECT / "notebooks/datasets-phishing-es/data/imc25_smishing.csv"
    raw = pd.read_csv(source)
    raw = raw.loc[raw["language"].astype(str).str.casefold().eq("spanish")].copy()
    theme_map = {
        "banking": "banking", "delivery": "delivery", "government": "government",
        "telecom": "telecom", "hey mum/dad": "family_emergency",
        "others": "other", "spam": "other", "wrong number": "other",
    }
    raw["theme"] = raw["scam_type"].map(theme_map).fillna("other")
    frame = pd.DataFrame({
        "record_id": [f"imc25-es:{i:05d}" for i in range(len(raw))],
        "source_dataset": "imc25_smishing_es",
        "source_version": "2025",
        "channel": "sms",
        "language": "es",
        "subject": "",
        "text": raw["text"].fillna(""),
        "is_phishing": 1,
        "attack_type": "smishing",
        "targeting": "unknown",
        "scam_theme": raw["theme"],
        "label_original": raw["scam_type"].fillna("other"),
        "label_status": "verified",
        "group_id": raw["text"].fillna("").map(lambda value: text_group(value, "imc25-es")),
        "collection_date": raw["time"].fillna(""),
        "license": "CC BY 4.0",
        "is_synthetic": False,
        "is_translated": False,
        "quality_flags": raw["text"].isna().map({True: "missing_text", False: ""}),
    })
    frame["split"] = grouped_splits(frame, "scam_theme")
    return frame, {
        "name": "IMC25 español preparado para clasificación temática de smishing",
        "task": "multiclass_smishing_theme",
        "status": "ready_for_subtype_not_binary_detection",
        "source": "https://github.com/reportsmishing/Smishing-Dataset-IMC25",
        "paper": "https://doi.org/10.1145/3730567.3764431",
        "collectors": ["Sharad Agarwal", "Antonis Papasavva", "Guillermo Suarez-Tangil", "Marie Vasek"],
        "collection_range": "2017 a 2024 según la fuente: Twitter/X, Reddit, Smishing.eu, Pastebin y Smishtank",
        "collection_method": "Reportes públicos y capturas de smishing; extracción, seudonimización y anotación de idioma, entidad, tema y principios de persuasión.",
        "license": "CC BY 4.0",
        "source_file": {"path": str(source.relative_to(PROJECT)), "sha256": sha256(source)},
        "training_note": "Todas las filas son smishing. Este dataset entrena el subtipo, no legítimo contra smishing. Se agrupan spam, wrong number y others como other.",
    }


def notebook_for_dataset(folder_name: str, metadata: dict[str, Any], has_data: bool) -> nbf.NotebookNode:
    nb = nbf.v4.new_notebook()
    nb.metadata["kernelspec"] = {"display_name": ".venv (Python 3)", "language": "python", "name": "python3"}
    nb.metadata["language_info"] = {"name": "python", "version": "3"}
    nb.cells = [
        nbf.v4.new_markdown_cell(f"""
# {metadata['name']}

**Tarea:** `{metadata['task']}`  
**Estado:** `{metadata['status']}`  
**Fuente:** [{metadata['source']}]({metadata['source']})  
**Licencia:** {metadata['license']}

## Procedencia

**Recolectores/autores:** {', '.join(metadata['collectors'])}.  
**Rango temporal:** {metadata['collection_range']}  
**Método:** {metadata['collection_method']}
"""),
    ]
    if has_data:
        nb.cells.extend([
            nbf.v4.new_code_cell("""
from pathlib import Path
import json
import pandas as pd
import matplotlib.pyplot as plt

HERE = Path.cwd()
if not (HERE / "manifest.json").exists():
    candidates = list((HERE / "notebooks" / "datasets-entrenamiento").rglob("manifest.json"))
    expected = "__FOLDER__"
    HERE = next(
        path.parent for path in candidates
        if path.parent.relative_to(HERE / "notebooks" / "datasets-entrenamiento").as_posix() == expected
    )

manifest = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
parts = {name: pd.read_csv(HERE / "data" / f"{name}.csv") for name in ["train", "validation", "test"]}
df = pd.concat(parts.values(), ignore_index=True)
print("Registros:", len(df))
print("Columnas:", len(df.columns))
display(pd.DataFrame({"partición": list(parts), "registros": [len(parts[name]) for name in parts]}))
""".replace("__FOLDER__", folder_name)),
            nbf.v4.new_code_cell("""
target_column = "scam_theme" if manifest["task"] == "multiclass_smishing_theme" else "is_phishing"
distribution = pd.crosstab(df["split"], df[target_column], margins=True)
display(distribution)
distribution.drop(index="All").plot.bar(figsize=(9, 4), title=f"Distribución por {target_column}")
plt.ylabel("registros"); plt.xticks(rotation=0); plt.tight_layout(); plt.show()
"""),
            nbf.v4.new_code_cell("""
checks = {
    "record_id_unique": df["record_id"].is_unique,
    "empty_text": int(df["text"].fillna("").str.strip().eq("").sum()),
    "group_overlap_train_validation": manifest["generated"]["group_overlap"]["train_validation"],
    "group_overlap_train_test": manifest["generated"]["group_overlap"]["train_test"],
    "group_overlap_validation_test": manifest["generated"]["group_overlap"]["validation_test"],
}
checks
"""),
        ])
    else:
        rows = metadata["records"]
        nb.cells.append(nbf.v4.new_code_cell(
            "import pandas as pd\n" +
            "display(pd.DataFrame(" + repr(list(rows.items())) + ", columns=['clase', 'registros']))"
        ))
    nb.cells.append(nbf.v4.new_markdown_cell(f"""
## Análisis de utilidad

{metadata['training_note']}

Los archivos de entrenamiento conservan procedencia, licencia, etiqueta original, `group_id` y `split`. Los identificadores y campos de trazabilidad no deben usarse como predictores.
"""))
    return nb


def build_catalog(entries: list[dict[str, Any]]) -> None:
    catalog = pd.DataFrame([{
        "folder": item["folder"], "dataset": item["name"], "task": item["task"],
        "status": item["status"], "collection_range": item["collection_range"],
        "license": item["license"], "source": item["source"],
    } for item in entries])
    catalog.to_csv(ROOT / "catalogo_general.csv", index=False, encoding="utf-8")
    (ROOT / "manifest_general.json").write_text(
        json.dumps({"schema_version": "1.0", "seed": SEED, "datasets": entries}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def main() -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    built: list[dict[str, Any]] = []
    specs = [
        ("email/deteccion_binaria", build_email),
        ("email/spear_phishing", build_spear),
        ("sms/clasificacion_tema", build_smishing),
    ]
    for folder_name, factory in specs:
        folder = ROOT / folder_name
        frame, metadata = factory()
        metadata["folder"] = folder_name
        metadata = write_dataset(folder, frame, metadata)
        nbf.write(notebook_for_dataset(folder_name, metadata, True), folder / "analisis_dataset.ipynb")
        built.append(metadata)
        print(f"{folder_name}: {len(frame)} registros")

    build_catalog(built)


if __name__ == "__main__":
    main()
