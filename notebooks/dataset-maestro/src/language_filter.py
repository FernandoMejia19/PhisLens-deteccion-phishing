from __future__ import annotations

import hashlib
import html
import importlib.metadata
import json
import re
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from lingua import Language, LanguageDetectorBuilder

from .config import INTERMEDIATE_DIR, PROCESSED_DIR, REPORTS_DIR, SOURCES, SourceSpec
from .extract import read_source


SPANISH_REPORTS = REPORTS_DIR / "spanish"
SPANISH_DISTRIBUTIONS = SPANISH_REPORTS / "distributions"
DETECTOR_VERSION = importlib.metadata.version("lingua-language-detector")

MIN_LETTERS = 30
MIN_WORDS = 4
SPANISH_CONFIDENCE = 0.70
SPANISH_MARGIN = 0.15
SPANISH_PRIMARY_SHARE = 0.75
BILINGUAL_MIN_SHARE = 0.30
OTHER_CONFIDENCE = 0.55

URL_RE = re.compile(r"(?i)(?:https?://|www\.)\S+|\b[\w.-]+\.(?:com|net|org|co|io|mx|ec)\b\S*")
EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w.-]+\b")
PHONE_RE = re.compile(r"(?<!\w)(?:\+?\d[\d ()-]{6,}\d)(?!\w)")
PLACEHOLDER_RE = re.compile(r"(?i)<(?:url|email|phone(?:_number)?|date_time|named_entity|location|telefono)>")
WORD_RE = re.compile(r"[^\W\d_]+", flags=re.UNICODE)


@dataclass(frozen=True)
class LanguageResult:
    detected_language: str
    top_language: str
    confidence: float
    margin: float
    spanish_confidence: float
    spanish_share: float
    letters: int
    words: int
    decision: str


def build_detectors():
    general = LanguageDetectorBuilder.from_all_spoken_languages().build()
    focused = LanguageDetectorBuilder.from_languages(
        Language.SPANISH,
        Language.ENGLISH,
        Language.PORTUGUESE,
        Language.CATALAN,
        Language.FRENCH,
        Language.ITALIAN,
        Language.GERMAN,
        Language.DUTCH,
        Language.BASQUE,
    ).build()
    return general, focused


def prepare_for_detection(value: object) -> str:
    text = html.unescape(str(value or ""))
    text = unicodedata.normalize("NFKC", text)
    text = URL_RE.sub(" ", text)
    text = EMAIL_RE.sub(" ", text)
    text = PHONE_RE.sub(" ", text)
    text = PLACEHOLDER_RE.sub(" ", text)
    text = re.sub(r"\b(?=\w*[A-Za-z])(?=\w*\d)\w{5,}\b", " ", text)
    text = re.sub(r"[_|]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def normalize_for_ml(value: object) -> str:
    text = unicodedata.normalize("NFKC", str(value or ""))
    return re.sub(r"\s+", " ", text).strip()


def detect_language(text: object, general, focused) -> LanguageResult:
    prepared = prepare_for_detection(text)
    words = WORD_RE.findall(prepared)
    letters = sum(char.isalpha() for char in prepared)
    if letters < MIN_LETTERS or len(words) < MIN_WORDS:
        return LanguageResult("undetermined", "", 0.0, 0.0, 0.0, 0.0, letters, len(words), "insufficient_text")

    values = general.compute_language_confidence_values(prepared)
    top = values[0]
    second = values[1]
    score_by_language = {item.language: float(item.value) for item in values}
    spanish_score = score_by_language.get(Language.SPANISH, 0.0)
    margin = float(top.value - second.value)

    high_confidence_spanish = (
        top.language == Language.SPANISH
        and float(top.value) >= 0.90
        and margin >= 0.50
    )
    spanish_share = 1.0 if high_confidence_spanish else 0.0
    spanish_words = len(words) if high_confidence_spanish else 0
    total_segment_words = len(words) if high_confidence_spanish else 0
    should_segment = not high_confidence_spanish and (
        top.language == Language.SPANISH or spanish_score >= 0.01
    )
    if should_segment:
        segments = focused.detect_multiple_languages_of(prepared)
        total_segment_words = sum(segment.word_count for segment in segments)
        spanish_words = sum(segment.word_count for segment in segments if segment.language == Language.SPANISH)
        spanish_share = spanish_words / total_segment_words if total_segment_words else 0.0

    other_segment_words = total_segment_words - spanish_words
    if high_confidence_spanish:
        return LanguageResult("es", top.language.name, float(top.value), margin, spanish_score, spanish_share, letters, len(words), "accepted_spanish_high_confidence")
    if (
        total_segment_words >= 8
        and spanish_words >= 4
        and other_segment_words >= 4
        and BILINGUAL_MIN_SHARE <= spanish_share < SPANISH_PRIMARY_SHARE
    ):
        return LanguageResult("bilingual", top.language.name, float(top.value), margin, spanish_score, spanish_share, letters, len(words), "bilingual_rejected")
    if top.language == Language.SPANISH and float(top.value) >= SPANISH_CONFIDENCE and margin >= SPANISH_MARGIN:
        return LanguageResult("es", top.language.name, float(top.value), margin, spanish_score, spanish_share, letters, len(words), "accepted_spanish")
    if spanish_share >= SPANISH_PRIMARY_SHARE and spanish_score >= 0.45:
        return LanguageResult("es", top.language.name, float(top.value), margin, spanish_score, spanish_share, letters, len(words), "accepted_spanish_primary")
    if top.language == Language.ENGLISH and float(top.value) >= OTHER_CONFIDENCE:
        detected = "en"
        decision = "english_rejected"
    elif float(top.value) >= OTHER_CONFIDENCE:
        detected = "other"
        decision = "other_language_rejected"
    else:
        detected = "undetermined"
        decision = "low_confidence"
    return LanguageResult(detected, top.language.name, float(top.value), margin, spanish_score, spanish_share, letters, len(words), decision)


def _combine(frame: pd.DataFrame, columns: list[str]) -> pd.Series:
    result = pd.Series("", index=frame.index, dtype="object")
    for column in columns:
        result = result.str.cat(frame[column].fillna("").astype(str), sep=" ")
    return result.str.strip()


def source_texts(spec: SourceSpec) -> pd.DataFrame:
    raw = read_source(spec, strings=True)
    declared = pd.Series("", index=raw.index, dtype="object")
    if spec.name in {"email_detection_50k", "email_detection_50k_copy"}:
        text = _combine(raw, ["subject", "email_body"])
        original_id = raw["email_id"]
        declared = raw["language"]
    elif spec.name == "spaphish_raw":
        text = _combine(raw, ["subject", "body"])
        original_id = raw["hash"]
    elif spec.name == "spaphish_v5":
        text = raw["text_original"]
        original_id = raw["record_id"]
        declared = raw["language"]
    elif spec.name == "spearphishmx_v1":
        text = _combine(raw, ["asunto", "cuerpo_sanitizado"])
        original_id = raw["hash"].str.cat(raw["id_original"], sep=":")
        declared = pd.Series("es", index=raw.index)
    elif spec.name == "sms_spam_5971":
        text = raw["TEXT"]
        original_id = raw.index.astype(str)
    elif spec.name in {"spam_spanish", "spam_multilingual_augmented"}:
        text = raw["text"]
        original_id = raw.index.astype(str)
    elif spec.name == "phishling_es":
        columns = list(raw.columns)
        text = raw[columns[2]]
        original_id = raw[columns[0]]
        declared = raw[columns[11]]
    elif spec.name == "imc25_smishing":
        text = raw["text"]
        original_id = raw.index.astype(str)
        declared = raw["language"]
    else:
        raise KeyError(spec.name)
    return pd.DataFrame({"source_dataset": spec.name, "original_id": original_id, "text": text, "declared_language": declared})


def apply_detection(frame: pd.DataFrame, cache: dict[str, LanguageResult], general, focused) -> pd.DataFrame:
    results = []
    for text in frame["text"]:
        prepared = prepare_for_detection(text)
        key = hashlib.sha256(prepared.encode("utf-8")).hexdigest()
        if key not in cache:
            cache[key] = detect_language(text, general, focused)
        results.append(asdict(cache[key]))
    return pd.concat([frame.reset_index(drop=True), pd.DataFrame(results)], axis=1)


def _declared_spanish(value: object) -> bool:
    folded = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode().casefold()
    return folded in {"es", "esp", "spanish", "espanol"} or folded.startswith("espa")


def apply_declared_discrepancy_guard(frame: pd.DataFrame, focused) -> pd.DataFrame:
    result = frame.copy()
    candidates = result.index[
        result["detected_language"].eq("es")
        & ~result["declared_language"].map(_declared_spanish)
    ]
    for index in candidates:
        prepared = prepare_for_detection(result.at[index, "text"])
        segments = focused.detect_multiple_languages_of(prepared)
        total_words = sum(segment.word_count for segment in segments)
        spanish_words = sum(segment.word_count for segment in segments if segment.language == Language.SPANISH)
        other_words = total_words - spanish_words
        spanish_share = spanish_words / total_words if total_words else 0.0
        result.at[index, "spanish_share"] = spanish_share
        if total_words >= 7 and spanish_words >= 3 and other_words >= 4 and spanish_share < 0.60:
            result.at[index, "detected_language"] = "bilingual"
            result.at[index, "decision"] = "declared_discrepancy_bilingual_rejected"
    return result


def audit_all_sources(cache: dict[str, LanguageResult], general, focused) -> pd.DataFrame:
    rows = []
    for spec in SOURCES:
        detected = apply_detection(source_texts(spec), cache, general, focused)
        detected = apply_declared_discrepancy_guard(detected, focused)
        counts = detected["detected_language"].value_counts()
        rows.append({
            "source_dataset": spec.name,
            "total_records": len(detected),
            "spanish": int(counts.get("es", 0)),
            "english": int(counts.get("en", 0)),
            "other": int(counts.get("other", 0)),
            "bilingual": int(counts.get("bilingual", 0)),
            "undetermined": int(counts.get("undetermined", 0)),
            "source_role": spec.role,
            "integration_decision": spec.decision,
        })
    result = pd.DataFrame(rows)
    result.to_csv(SPANISH_REPORTS / "language_distribution_all_sources.csv", index=False, encoding="utf-8")
    return result


def audit_spanish(master_es: pd.DataFrame) -> dict[str, int]:
    exact = master_es.groupby("exact_group_id").agg(
        group_size=("id", "size"),
        labels=("is_phishing", lambda values: "|".join(map(str, sorted(set(values))))),
        sources=("source_dataset", lambda values: "|".join(sorted(set(values)))),
    ).reset_index()
    exact = exact.loc[exact["group_size"].gt(1)]
    exact.to_csv(SPANISH_REPORTS / "exact_duplicate_groups_es.csv", index=False, encoding="utf-8")
    conflicts = exact.loc[exact["labels"].str.contains(r"\|")]
    conflicts.to_csv(SPANISH_REPORTS / "label_conflicts_es.csv", index=False, encoding="utf-8")
    related = master_es.groupby("related_group_id").agg(
        group_size=("id", "size"), exact_versions=("exact_group_id", "nunique"),
        labels=("is_phishing", lambda values: "|".join(map(str, sorted(set(values))))),
        sources=("source_dataset", lambda values: "|".join(sorted(set(values)))),
    ).reset_index()
    similar = related.loc[related["group_size"].gt(1) & related["exact_versions"].gt(1)]
    similar.to_csv(SPANISH_REPORTS / "similar_message_candidates_es.csv", index=False, encoding="utf-8")

    nulls = pd.DataFrame({
        "column": master_es.columns,
        "null_count": [int(master_es[column].isna().sum()) for column in master_es],
        "empty_count": [int(master_es[column].fillna("").astype(str).str.strip().eq("").sum()) for column in master_es],
    })
    nulls.to_csv(SPANISH_REPORTS / "null_values_es.csv", index=False, encoding="utf-8")

    metrics = {
        "records": int(len(master_es)),
        "legitimate": int(master_es["is_phishing"].eq(0).sum()),
        "phishing": int(master_es["is_phishing"].eq(1).sum()),
        "known_type": int((~master_es["phishing_type"].isin(["unknown", "not_applicable"])).sum()),
        "unknown_type": int(master_es["phishing_type"].eq("unknown").sum()),
        "provisional": int(master_es["label_status"].ne("verified").sum()),
        "exact_duplicate_groups": int(len(exact)),
        "records_in_exact_duplicate_groups": int(exact["group_size"].sum()),
        "similar_candidate_groups": int(len(similar)),
        "label_conflict_groups": int(len(conflicts)),
    }
    return metrics


def write_plot(frame: pd.DataFrame, column: str, title: str) -> None:
    counts = frame[column].astype(str).value_counts().sort_values()
    figure, axis = plt.subplots(figsize=(9, max(3.5, len(counts) * 0.4)))
    counts.plot.barh(ax=axis, color="#2563eb")
    axis.set_title(title)
    axis.set_xlabel("Registros")
    figure.tight_layout()
    figure.savefig(SPANISH_DISTRIBUTIONS / f"{column}_es.png", dpi=150)
    plt.close(figure)
    counts.sort_values(ascending=False).rename_axis(column).reset_index(name="records").to_csv(
        SPANISH_DISTRIBUTIONS / f"{column}_es.csv", index=False, encoding="utf-8"
    )


def write_reports(
    all_sources: pd.DataFrame,
    detected_master_records: int,
    master_es: pd.DataFrame,
    binary_es: pd.DataFrame,
    types_es: pd.DataFrame,
    exclusions: pd.DataFrame,
    metrics: dict[str, int],
) -> None:
    method = f"""# Identificación de idioma para el corpus español

## Herramienta

- Biblioteca: `lingua-language-detector`
- Versión: `{DETECTOR_VERSION}`
- Modo: alta precisión, todos los idiomas hablados para la decisión general.
- Detector auxiliar: español, inglés, portugués, catalán, francés, italiano, alemán, neerlandés y vasco para estimar mezcla.

## Preparación exclusiva para detectar idioma

Se decodifican entidades HTML, se normaliza Unicode NFKC y se retiran temporalmente URLs, correos, teléfonos,
marcadores técnicos y códigos alfanuméricos. El texto original almacenado no se modifica ni traduce.

## Umbrales

- Contenido mínimo: {MIN_LETTERS} letras y {MIN_WORDS} palabras.
- Español directo: confianza ≥ {SPANISH_CONFIDENCE:.2f} y margen sobre el segundo idioma ≥ {SPANISH_MARGIN:.2f}.
- Español de alta confianza: confianza ≥ 0.90 y margen ≥ 0.50; prevalece sobre segmentos técnicos aislados.
- Principalmente español: participación estimada ≥ {SPANISH_PRIMARY_SHARE:.2f} y confianza española ≥ 0.45.
- Bilingüe rechazado: al menos cuatro palabras españolas y cuatro de otro idioma, con participación española entre {BILINGUAL_MIN_SHARE:.2f} y {SPANISH_PRIMARY_SHARE:.2f}.
- Discrepancia declarada: si una fuente no declara español pero el detector sí, se segmenta el contenido y se rechaza cuando la participación española es menor a 60 % con suficiente texto en ambos idiomas.
- Inglés u otro idioma: confianza del primer idioma ≥ {OTHER_CONFIDENCE:.2f}.
- El resto se clasifica como indeterminado y se excluye.

La columna de idioma original se conserva como `declared_language`, pero nunca decide por sí sola la inclusión.
"""
    (SPANISH_REPORTS / "language_detection_method.md").write_text(method, encoding="utf-8")

    source_spanish = master_es["source_dataset"].value_counts()
    type_counts = master_es["phishing_type"].value_counts()
    source_table = "\n".join(
        ["| Fuente | Registros |", "|---|---:|"]
        + [f"| `{name}` | {int(value):,} |" for name, value in source_spanish.items()]
    )
    type_table = "\n".join(
        ["| Modalidad | Registros |", "|---|---:|"]
        + [f"| `{name}` | {int(value):,} |" for name, value in type_counts.items()]
    )
    report = f"""# Auditoría del dataset maestro exclusivamente en español

## Resultado

- Registros aceptados: **{len(master_es):,}** de {detected_master_records:,} integrados previamente.
- Legítimos: **{metrics['legitimate']:,}**.
- Phishing: **{metrics['phishing']:,}**.
- Modalidad conocida: **{metrics['known_type']:,}**.
- Modalidad desconocida: **{metrics['unknown_type']:,}**.
- Provisionales conservados sólo en el maestro: **{metrics['provisional']:,}**.
- Dataset binario verificado: **{len(binary_es):,}**.
- Dataset de modalidades conocidas: **{len(types_es):,}**.
- Grupos duplicados exactos: **{metrics['exact_duplicate_groups']:,}**.
- Candidatos similares: **{metrics['similar_candidate_groups']:,}**.
- Conflictos de etiqueta exactos: **{metrics['label_conflict_groups']:,}**.

## Fuentes españolas aceptadas

{source_table}

## Modalidades

{type_table}

## Suficiencia para experimentos

El archivo binario puede utilizarse para experimentos iniciales si ambas clases conservan volumen suficiente y
la partición se realiza por `related_group_id`. El clasificador de modalidades sólo debe comenzar si cada clase
conocida tiene soporte razonable; las clases ausentes o pequeñas no deben inventarse ni combinarse por comodidad.
Los registros `unknown` permanecen en el maestro para análisis abierto, pero se excluyen del entrenamiento
multiclase supervisado.

## Riesgos

- La asociación entre fuente y clase puede permitir que el modelo aprenda procedencia.
- Los textos cortos y bilingües se excluyen conservadoramente, reduciendo cobertura.
- Los datos provisionales no entran en las vistas de entrenamiento.
- No se aplicó balanceo, SMOTE ni partición definitiva.
"""
    (SPANISH_REPORTS / "dataset_quality_report_es.md").write_text(report, encoding="utf-8")
    exclusions["exclusion_reason"].value_counts().rename_axis("reason").reset_index(name="records").to_csv(
        SPANISH_REPORTS / "exclusion_reasons_es.csv", index=False, encoding="utf-8"
    )


def write_spanish_manifest(
    all_sources: pd.DataFrame,
    metrics: dict[str, int],
    binary_records: int,
    type_records: int,
    excluded_records: int,
) -> dict[str, object]:
    manifest = {
        "version": "spanish_content_filter_v1",
        "detector": {"name": "lingua-language-detector", "version": DETECTOR_VERSION},
        "thresholds": {
            "min_letters": MIN_LETTERS, "min_words": MIN_WORDS,
            "spanish_confidence": SPANISH_CONFIDENCE, "spanish_margin": SPANISH_MARGIN,
            "spanish_primary_share": SPANISH_PRIMARY_SHARE,
        },
        "all_sources": int(len(all_sources)),
        "master_es": metrics,
        "binary_es_records": int(binary_records),
        "types_es_records": int(type_records),
        "excluded_integrated_records": int(excluded_records),
    }
    (PROCESSED_DIR / "manifest_es.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def finalize_existing_outputs() -> dict[str, object]:
    all_sources = pd.read_csv(SPANISH_REPORTS / "language_distribution_all_sources.csv")
    master_es = pd.read_csv(PROCESSED_DIR / "phishing_master_es.csv", low_memory=False)
    binary_es = pd.read_csv(PROCESSED_DIR / "phishing_master_binary_es.csv", low_memory=False)
    types_es = pd.read_csv(PROCESSED_DIR / "phishing_master_types_es.csv", low_memory=False)
    exclusions = pd.read_csv(INTERMEDIATE_DIR / "language_exclusions_es.csv", low_memory=False)
    metrics = audit_spanish(master_es)
    for column, title in (
        ("is_phishing", "Clase binaria en español"),
        ("phishing_type", "Modalidad en español"),
        ("source_dataset", "Fuentes del corpus español"),
        ("label_status", "Estado de las etiquetas españolas"),
    ):
        write_plot(master_es, column, title)
    write_reports(
        all_sources, len(master_es) + len(exclusions), master_es, binary_es, types_es,
        exclusions, metrics,
    )
    return write_spanish_manifest(
        all_sources, metrics, len(binary_es), len(types_es), len(exclusions)
    )


def reconcile_existing_declared_discrepancies() -> dict[str, object]:
    _, focused = build_detectors()
    master_es = pd.read_csv(PROCESSED_DIR / "phishing_master_es.csv", low_memory=False).fillna("")
    guarded = apply_declared_discrepancy_guard(
        master_es.assign(
            text=master_es["subject"].astype(str).str.cat(master_es["message"].astype(str), sep=" ").str.strip()
        ),
        focused,
    )
    rejected = guarded.loc[~guarded["detected_language"].eq("es")].copy()
    accepted = guarded.loc[guarded["detected_language"].eq("es")].drop(columns=["text"]).copy()
    exclusions = pd.read_csv(INTERMEDIATE_DIR / "language_exclusions_es.csv", low_memory=False)
    moved = rejected[[
        "id", "source_dataset", "original_id", "original_label", "declared_language",
        "detected_language", "top_language", "confidence", "margin", "spanish_confidence",
        "spanish_share", "letters", "words", "decision",
    ]].rename(columns={"decision": "exclusion_reason"})
    exclusions = pd.concat([exclusions, moved], ignore_index=True)
    accepted.to_csv(PROCESSED_DIR / "phishing_master_es.csv", index=False, encoding="utf-8")
    accepted.loc[accepted["label_status"].eq("verified")].to_csv(
        PROCESSED_DIR / "phishing_master_binary_es.csv", index=False, encoding="utf-8"
    )
    accepted.loc[
        accepted["label_status"].eq("verified")
        & accepted["is_phishing"].eq(1)
        & ~accepted["phishing_type"].isin(["unknown", "not_applicable"])
    ].to_csv(PROCESSED_DIR / "phishing_master_types_es.csv", index=False, encoding="utf-8")
    exclusions.to_csv(INTERMEDIATE_DIR / "language_exclusions_es.csv", index=False, encoding="utf-8")

    all_sources = pd.read_csv(SPANISH_REPORTS / "language_distribution_all_sources.csv")
    for source, count in moved["source_dataset"].value_counts().items():
        mask = all_sources["source_dataset"].eq(source)
        all_sources.loc[mask, "spanish"] -= int(count)
        all_sources.loc[mask, "bilingual"] += int(count)
    all_sources.to_csv(SPANISH_REPORTS / "language_distribution_all_sources.csv", index=False, encoding="utf-8")
    return finalize_existing_outputs()


def main() -> None:
    for directory in (PROCESSED_DIR, INTERMEDIATE_DIR, SPANISH_REPORTS, SPANISH_DISTRIBUTIONS):
        directory.mkdir(parents=True, exist_ok=True)
    general, focused = build_detectors()
    cache: dict[str, LanguageResult] = {}
    all_sources = audit_all_sources(cache, general, focused)

    master = pd.read_csv(PROCESSED_DIR / "phishing_master.csv", low_memory=False).fillna("")
    detection_input = pd.DataFrame({
        "id": master["id"],
        "text": master["subject"].astype(str).str.cat(master["message"].astype(str), sep=" ").str.strip(),
        "declared_language": master["language"],
    })
    detected = apply_detection(detection_input, cache, general, focused)
    detected = apply_declared_discrepancy_guard(detected, focused)
    detection_columns = [
        "detected_language", "top_language", "confidence", "margin", "spanish_confidence",
        "spanish_share", "letters", "words", "decision", "declared_language",
    ]
    detected_master = pd.concat([master.reset_index(drop=True), detected[detection_columns]], axis=1)
    accepted = detected_master["detected_language"].eq("es")
    master_es = detected_master.loc[accepted].copy()
    master_es["language"] = "es"
    master_es["text_normalized"] = (
        master_es["subject"].astype(str).str.cat(master_es["message"].astype(str), sep=" ").map(normalize_for_ml)
    )

    exclusions = detected_master.loc[~accepted, [
        "id", "source_dataset", "original_id", "original_label", "declared_language",
        "detected_language", "top_language", "confidence", "margin", "spanish_confidence",
        "spanish_share", "letters", "words", "decision",
    ]].copy()
    exclusions = exclusions.rename(columns={"decision": "exclusion_reason"})

    binary_es = master_es.loc[master_es["label_status"].eq("verified")].copy()
    types_es = binary_es.loc[
        binary_es["is_phishing"].eq(1)
        & ~binary_es["phishing_type"].isin(["unknown", "not_applicable"])
    ].copy()

    master_es.to_csv(PROCESSED_DIR / "phishing_master_es.csv", index=False, encoding="utf-8")
    binary_es.to_csv(PROCESSED_DIR / "phishing_master_binary_es.csv", index=False, encoding="utf-8")
    types_es.to_csv(PROCESSED_DIR / "phishing_master_types_es.csv", index=False, encoding="utf-8")
    exclusions.to_csv(INTERMEDIATE_DIR / "language_exclusions_es.csv", index=False, encoding="utf-8")

    dictionary = pd.read_csv(PROCESSED_DIR / "data_dictionary.csv")
    extra = pd.DataFrame([
        ("declared_language", "Idioma previo declarado o heurístico", "Metadato", "No decide inclusión"),
        ("detected_language", "Resultado del filtro de contenido", "Metadato", "Debe ser es en el maestro español"),
        ("top_language", "Primer idioma estimado por Lingua", "Metadato", "Auditoría"),
        ("confidence", "Confianza del primer idioma", "Metadato", "Auditoría"),
        ("margin", "Diferencia entre primer y segundo idioma", "Metadato", "Control de ambigüedad"),
        ("spanish_confidence", "Confianza específica de español", "Metadato", "Control de inclusión"),
        ("spanish_share", "Participación española estimada por segmentos", "Metadato", "Control bilingüe"),
        ("text_normalized", "Asunto y mensaje con NFKC y espacios uniformes", "Feature textual opcional", "No elimina acentos, signos, URLs ni teléfonos"),
    ], columns=["variable", "description", "proposed_use", "justification"])
    extra["availability"] = "Dataset español"
    extra = extra[dictionary.columns]
    pd.concat([dictionary, extra], ignore_index=True).to_csv(
        PROCESSED_DIR / "data_dictionary_es.csv", index=False, encoding="utf-8"
    )

    metrics = audit_spanish(master_es)
    for column, title in (
        ("is_phishing", "Clase binaria en español"),
        ("phishing_type", "Modalidad en español"),
        ("source_dataset", "Fuentes del corpus español"),
        ("label_status", "Estado de las etiquetas españolas"),
    ):
        write_plot(master_es, column, title)
    write_reports(all_sources, len(detected_master), master_es, binary_es, types_es, exclusions, metrics)

    manifest = write_spanish_manifest(
        all_sources, metrics, len(binary_es), len(types_es), len(exclusions)
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
