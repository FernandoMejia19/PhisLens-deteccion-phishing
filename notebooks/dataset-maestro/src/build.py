from __future__ import annotations

import json

import pandas as pd

from .audit import build_audit
from .config import INTERMEDIATE_DIR, PROCESSED_DIR, REPORTS_DIR
from .extract import build_inventory
from .normalize import build_master
from .validate import validate_master


DATA_DICTIONARY = [
    ("id", "Identificador único estable", "Todas", "Metadato", "Trazabilidad; excluir del modelo"),
    ("message", "Cuerpo o texto original", "Alta", "Feature de entrenamiento", "Señal textual principal"),
    ("subject", "Asunto original", "Sólo correo", "Feature de entrenamiento", "Aporta contexto separado del cuerpo"),
    ("sender", "Remitente disponible", "Parcial", "Feature a evaluar", "Usar rasgos del dominio; evitar memorizar direcciones"),
    ("recipient", "Destinatario disponible y sanitizado", "Parcial", "Metadato", "Riesgo de PII y memorización"),
    ("url", "URL, dominio o indicador conservado", "Parcial", "Feature a transformar", "Extraer rasgos sin visitar enlaces"),
    ("phone", "Teléfono o indicador conservado", "Parcial", "Feature a transformar", "Normalizar sólo cuando exista número real"),
    ("channel", "Canal email o SMS", "Todas", "Feature/enrutamiento", "No equivale a modalidad"),
    ("language", "Idioma declarado o heurístico", "Todas", "Feature contextual", "Permite evaluación por idioma"),
    ("date", "Fecha original", "Parcial", "Metadato", "No usar automáticamente como predictor"),
    ("is_phishing", "Objetivo binario 0/1", "Todas", "Variable objetivo", "Detección binaria"),
    ("phishing_type", "Modalidad homologada", "Todas", "Variable objetivo", "Sólo tipos con evidencia"),
    ("attack_objective", "Tema u objetivo original", "Parcial", "Metadato/objetivo auxiliar", "No confundir con modalidad"),
    ("source_dataset", "Fuente", "Todas", "Metadato", "Auditoría; fuga si se usa como predictor"),
    ("original_id", "ID de origen", "Todas", "Metadato", "Trazabilidad"),
    ("original_label", "Etiqueta de origen", "Todas", "Metadato", "Auditoría; fuga directa"),
    ("label_status", "verified o provisional", "Todas", "Metadato", "Control de inclusión"),
    ("license", "Licencia documentada", "Todas", "Metadato", "Control de uso"),
    ("source_file", "Ruta original", "Todas", "Metadato", "Reproducibilidad"),
    ("exact_group_id", "Hash de contenido exacto normalizado", "Todas", "Metadato de partición", "Evita fuga por duplicados"),
    ("related_group_id", "Hash tras enmascarar entidades variables", "Todas", "Metadato de partición", "Agrupa variantes cercanas"),
    ("message_length", "Longitud de asunto y mensaje", "Todas", "Feature estructural", "Señal reproducible"),
    ("url_count", "URLs o dominios detectables", "Todas", "Feature estructural", "Señal reproducible"),
    ("special_char_count", "Caracteres no alfanuméricos", "Todas", "Feature estructural", "Captura ofuscación con cautela"),
    ("urgency_term_count", "Términos de urgencia", "Todas", "Feature estructural", "Hipótesis interpretable"),
    ("credential_term_count", "Términos de credenciales", "Todas", "Feature estructural", "Hipótesis interpretable"),
    ("quality_flags", "Advertencias de calidad", "Todas", "Metadato", "No usar como predictor"),
]

LABEL_MAPPING = [
    ("email_detection_50k", "Legitimate", 0, "not_applicable", "provisional", "Procedencia/licencia pendientes"),
    ("email_detection_50k", "Phishing", 1, "unknown", "provisional", "La etiqueta no determina modalidad"),
    ("spaphish_v5", "0", 0, "not_applicable", "verified", "Etiqueta binaria documentada"),
    ("spaphish_v5", "1", 1, "unknown", "verified", "No se fuerza phishing genérico"),
    ("spearphishmx_v1", "0", 0, "not_applicable", "verified", "Clase legítima"),
    ("spearphishmx_v1", "1", 1, "spear_phishing", "verified", "Corpus y criterio dirigidos"),
    ("sms_spam_5971", "ham", 0, "not_applicable", "provisional", "Fuente/licencia pendientes"),
    ("sms_spam_5971", "Smishing/smishing", 1, "smishing", "provisional", "Modalidad explícita"),
    ("sms_spam_5971", "Spam/spam", None, None, "excluded", "Spam no equivale a phishing"),
    ("phishling_es", "Phishing confirmado", 1, "unknown", "verified", "Sólo asunto; modalidad no demostrada"),
    ("phishling_es", "Ambiguo/Spam comercial agresivo", None, None, "excluded", "Sin equivalencia binaria segura"),
    ("imc25_smishing", "todas las categorías temáticas", 1, "smishing", "verified", "Fuente dedicada a reportes de smishing"),
]


def write_methodology() -> None:
    dictionary = pd.DataFrame(DATA_DICTIONARY, columns=["variable", "description", "availability", "proposed_use", "justification"])
    dictionary.to_csv(PROCESSED_DIR / "data_dictionary.csv", index=False, encoding="utf-8")
    mapping = pd.DataFrame(LABEL_MAPPING, columns=["source_dataset", "original_label", "is_phishing", "phishing_type", "status", "justification"])
    mapping.to_csv(PROCESSED_DIR / "label_mapping.csv", index=False, encoding="utf-8")
    (REPORTS_DIR / "feature_analysis.md").write_text("""# Análisis y selección de variables

El contenido principal recomendado es `subject` + `message`, manteniendo ambos campos separados. Los conteos
estructurales se recalculan con una misma regla para todas las fuentes. `sender`, `url` y `phone` requieren
transformaciones que eviten memorizar entidades concretas. `channel` y `language` sirven para enrutamiento,
análisis estratificado y, tras una ablación, como contexto.

`date`, destinatario, licencia y advertencias de calidad se conservan como metadatos. `source_dataset`, IDs,
etiqueta original y grupos nunca deben ser predictores. Las variables del corpus de 50 mil correos que parecen
derivar de la etiqueta (`phishing_probability`, reputación y autenticación) no se integran como features para
evitar fuga.

El detalle editable está en `processed/data_dictionary.csv`.
""", encoding="utf-8")
    (REPORTS_DIR / "label_mapping_report.md").write_text("""# Homologación de etiquetas

La homologación usa únicamente evidencia explícita. `unknown` significa phishing cuya modalidad no puede
determinarse; no se reemplaza por `generic_phishing`. El tema del engaño se conserva en `attack_objective` y
no se confunde con el canal ni con la modalidad.

Las etiquetas `spam` se excluyen porque publicidad no solicitada no demuestra phishing. Los veredictos ambiguos
de PhishLing-ES también se excluyen. La correspondencia completa está en `processed/label_mapping.csv`.

Si en el futuro un registro admite varias modalidades verificables, deberá añadirse una tabla secundaria
`record_phishing_types` en vez de concatenar categorías dentro de una sola celda.
""", encoding="utf-8")


def main() -> None:
    for directory in (PROCESSED_DIR, INTERMEDIATE_DIR, REPORTS_DIR):
        directory.mkdir(parents=True, exist_ok=True)
    inventory = build_inventory()
    master, exclusions, summary = build_master()
    metrics = validate_master(master)
    master.to_csv(PROCESSED_DIR / "phishing_master.csv", index=False, encoding="utf-8")
    trainable = master.loc[master["label_status"].eq("verified")].copy()
    trainable.to_csv(PROCESSED_DIR / "phishing_master_binary.csv", index=False, encoding="utf-8")
    typed = trainable.loc[trainable["is_phishing"].eq(1) & ~trainable["phishing_type"].isin(["unknown", "not_applicable"])].copy()
    typed.to_csv(PROCESSED_DIR / "phishing_master_types.csv", index=False, encoding="utf-8")
    exclusions.to_csv(INTERMEDIATE_DIR / "excluded_records.csv", index=False, encoding="utf-8")
    summary.to_csv(INTERMEDIATE_DIR / "normalization_summary.csv", index=False, encoding="utf-8")
    write_methodology()
    audit = build_audit(master, metrics)
    manifest = {
        "inventory_sources": int(len(inventory)),
        "integrated_sources": int(master["source_dataset"].nunique()),
        "master": metrics,
        "binary_records": int(len(trainable)),
        "type_records": int(len(typed)),
        "audit": {key: value for key, value in audit.items() if key != "distributions"},
    }
    (PROCESSED_DIR / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
