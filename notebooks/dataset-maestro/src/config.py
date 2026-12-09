from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]
WORK_ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = WORK_ROOT / "processed"
INTERMEDIATE_DIR = WORK_ROOT / "intermediate"
REPORTS_DIR = WORK_ROOT / "reports"
DISTRIBUTION_DIR = REPORTS_DIR / "dataset_distribution"


@dataclass(frozen=True)
class SourceSpec:
    name: str
    relative_path: str
    separator: str = ","
    license: str = "unknown"
    role: str = "candidate"
    decision: str = "inspect"
    provenance: str = "No documentada en el repositorio"

    @property
    def path(self) -> Path:
        return PROJECT_ROOT / self.relative_path


SOURCES = (
    SourceSpec(
        "email_detection_50k",
        "notebooks/data/email-detection-dataset/dataset_v2.csv",
        license="unknown",
        role="canonical",
        decision="integrate_provisional",
        provenance="No documentada; corpus aparentemente sintético según sus plantillas",
    ),
    SourceSpec(
        "email_detection_50k_copy",
        "notebooks/data/PhishingEmailDetection50KEmails/phishing_email_detection_dataset_v2.csv",
        role="semantic_copy",
        decision="exclude_duplicate",
        provenance="Mismo contenido lógico que email_detection_50k; cambia el fin de línea del cuerpo",
    ),
    SourceSpec(
        "spaphish_raw",
        "notebooks/data/spanish-dataset/SpanishDataset.csv",
        license="CC BY 4.0",
        role="raw_replaced",
        decision="exclude_replaced",
        provenance="SpaPhish V5, DOI 10.17632/hz2d6gz7pc.5",
    ),
    SourceSpec(
        "spaphish_v5",
        "notebooks/data/processed/spaphish_v5/spaphish_v5_corpus.csv",
        license="CC BY 4.0",
        role="canonical",
        decision="integrate",
        provenance="SpaPhish V5 preparado de forma reproducible desde el CSV original",
    ),
    SourceSpec(
        "spearphishmx_v1",
        "notebooks/data/spear-pish/SpearPhishMX_dataset_publico.csv",
        separator=";",
        license="CC BY 4.0",
        role="canonical",
        decision="integrate",
        provenance="SpearPhishMX V1, DOI 10.17632/h4bxjk84jb.1",
    ),
    SourceSpec(
        "sms_spam_5971",
        "notebooks/data/spam/Dataset_5971.csv",
        license="unknown",
        role="canonical_partial",
        decision="integrate_ham_smishing_provisional",
        provenance="No documentada en el repositorio",
    ),
    SourceSpec(
        "spam_spanish",
        "notebooks/data/spam/data.csv",
        license="unknown",
        role="ambiguous",
        decision="exclude_ambiguous",
        provenance="No documentada; 0/1 representa spam, no una modalidad verificable de phishing",
    ),
    SourceSpec(
        "spam_multilingual_augmented",
        "notebooks/data/spam/data-augmented.csv",
        license="unknown",
        role="translated_overlap",
        decision="exclude_ambiguous",
        provenance="No documentada; traducciones automáticas y solapamiento con sms_spam_5971",
    ),
    SourceSpec(
        "phishling_es",
        "notebooks/datasets-phishing-es/data/phishling_es.csv",
        license="CC BY 4.0",
        role="canonical_partial",
        decision="integrate_confirmed_only",
        provenance="Hugging Face dana4programming/PhishLing_ES_Phishing_Linguistic_Analysis",
    ),
    SourceSpec(
        "imc25_smishing",
        "notebooks/datasets-phishing-es/data/imc25_smishing.csv",
        license="CC BY 4.0",
        role="canonical",
        decision="integrate",
        provenance="GitHub reportsmishing/Smishing-Dataset-IMC25 y DOI 10.1145/3730567.3764431",
    ),
)

MASTER_COLUMNS = [
    "id", "message", "subject", "sender", "recipient", "url", "phone",
    "channel", "language", "date", "is_phishing", "phishing_type",
    "attack_objective", "source_dataset", "original_id", "original_label",
    "label_status", "license", "source_file", "exact_group_id",
    "related_group_id", "message_length", "url_count", "special_char_count",
    "urgency_term_count", "credential_term_count", "quality_flags",
]

ALLOWED_TYPES = {
    "not_applicable", "generic_phishing", "smishing", "spear_phishing",
    "whaling", "clone_phishing", "other", "unknown",
}
