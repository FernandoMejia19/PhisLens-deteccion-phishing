from __future__ import annotations

import hashlib
import re
import unicodedata
from collections.abc import Callable

import pandas as pd

from .config import MASTER_COLUMNS, SOURCES, SourceSpec
from .extract import read_source


URL_RE = re.compile(r"(?i)\b(?:https?://|www\.)\S+|\b[\w.-]+\.(?:com|net|org|co|io|mx|ec)\b")
PHONE_RE = re.compile(r"(?<!\w)(?:\+?\d[\d ()-]{6,}\d)(?!\w)")
URGENCY_WORDS = {"urgent", "urgente", "immediately", "inmediatamente", "today", "hoy", "expire", "vence", "suspend"}
CREDENTIAL_WORDS = {"password", "contraseña", "credential", "credencial", "login", "inicia sesión", "verify", "verifica"}


def clean(value: object) -> str:
    if value is None or pd.isna(value):
        return ""
    return str(value).strip()


def normalize_text(value: object) -> str:
    text = unicodedata.normalize("NFKC", clean(value)).casefold()
    return re.sub(r"\s+", " ", text).strip()


def stable_hash(prefix: str, value: object, length: int = 24) -> str:
    digest = hashlib.sha256(normalize_text(value).encode("utf-8")).hexdigest()[:length]
    return f"{prefix}:{digest}"


def related_text(value: object) -> str:
    text = normalize_text(value)
    text = URL_RE.sub(" <url> ", text)
    text = re.sub(r"\b[\w.+-]+@[\w.-]+\b", " <email> ", text)
    text = PHONE_RE.sub(" <phone> ", text)
    text = re.sub(r"\d+", " <num> ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def language_heuristic(value: object) -> str:
    text = f" {normalize_text(value)} "
    es = sum(text.count(f" {word} ") for word in ("de", "la", "que", "el", "para", "su", "usted", "con"))
    en = sum(text.count(f" {word} ") for word in ("the", "your", "you", "to", "and", "for", "with", "this"))
    if es >= 2 and es > en:
        return "es"
    if en >= 2 and en > es:
        return "en"
    return "unknown"


def language_code(value: object, fallback_text: object = "") -> str:
    raw = normalize_text(value)
    mapping = {
        "spanish": "es", "espanol": "es", "español": "es", "esp": "es", "es": "es",
        "english": "en", "ingles": "en", "inglés": "en", "en": "en",
    }
    if raw in mapping:
        return mapping[raw]
    if raw.startswith("espa"):
        return "es"
    if raw.startswith("ingl"):
        return "en"
    return language_heuristic(fallback_text)


def _feature_counts(subject: str, message: str) -> dict[str, int]:
    combined = f"{subject}\n{message}".strip()
    folded = normalize_text(combined)
    return {
        "message_length": len(combined),
        "url_count": len(URL_RE.findall(combined)),
        "special_char_count": sum(not char.isalnum() and not char.isspace() for char in combined),
        "urgency_term_count": sum(folded.count(word) for word in URGENCY_WORDS),
        "credential_term_count": sum(folded.count(word) for word in CREDENTIAL_WORDS),
    }


def make_record(
    *, source: SourceSpec, original_id: object, message: object, subject: object = "",
    sender: object = "", recipient: object = "", url: object = "", phone: object = "",
    channel: str, language: str, date: object = "", is_phishing: int,
    phishing_type: str, attack_objective: object = "", original_label: object,
    label_status: str, quality_flags: list[str] | None = None,
) -> dict[str, object]:
    message_value = clean(message)
    subject_value = clean(subject)
    combined = f"{subject_value}\n{message_value}".strip()
    flags = list(quality_flags or [])
    if "�" in combined:
        flags.append("encoding_issue")
    if not message_value:
        flags.append("missing_message")
    if not combined:
        flags.append("missing_content")
    original_key = clean(original_id) or stable_hash("row", combined)
    record_id = f"{source.name}:{original_key}"
    return {
        "id": record_id,
        "message": message_value,
        "subject": subject_value,
        "sender": clean(sender),
        "recipient": clean(recipient),
        "url": clean(url),
        "phone": clean(phone),
        "channel": channel,
        "language": language or "unknown",
        "date": clean(date),
        "is_phishing": int(is_phishing),
        "phishing_type": phishing_type,
        "attack_objective": clean(attack_objective),
        "source_dataset": source.name,
        "original_id": original_key,
        "original_label": clean(original_label),
        "label_status": label_status,
        "license": source.license,
        "source_file": source.relative_path,
        "exact_group_id": stable_hash("exact", combined),
        "related_group_id": stable_hash("related", related_text(combined)),
        **_feature_counts(subject_value, message_value),
        "quality_flags": "|".join(dict.fromkeys(flags)),
    }


def normalize_email_50k(spec: SourceSpec) -> tuple[pd.DataFrame, list[dict[str, object]]]:
    raw = read_source(spec, strings=True)
    records = []
    for row in raw.itertuples(index=False):
        malicious = clean(row.label).casefold() == "phishing"
        flags = ["unverified_provenance", "license_unknown", "suspected_synthetic"]
        records.append(make_record(
            source=spec, original_id=row.email_id, message=row.email_body, subject=row.subject,
            sender=row.sender_email, recipient=row.recipient_email, url=row.url_domain,
            channel="email", language=language_code(row.language, row.email_body), date=f"{row.sent_date} {row.sent_time}",
            is_phishing=int(malicious), phishing_type="unknown" if malicious else "not_applicable",
            original_label=row.label, label_status="provisional", quality_flags=flags,
        ))
    return pd.DataFrame(records), []


def normalize_spaphish(spec: SourceSpec) -> tuple[pd.DataFrame, list[dict[str, object]]]:
    raw = read_source(spec, strings=True)
    records = []
    for row in raw.itertuples(index=False):
        malicious = int(row.target) == 1
        records.append(make_record(
            source=spec, original_id=row.record_id, message=row.text_original, channel="email",
            language=language_code(row.language, row.text), is_phishing=int(malicious),
            phishing_type="unknown" if malicious else "not_applicable", original_label=row.target,
            label_status="verified", quality_flags=[],
        ))
    return pd.DataFrame(records), []


def normalize_spear(spec: SourceSpec) -> tuple[pd.DataFrame, list[dict[str, object]]]:
    raw = read_source(spec, strings=True)
    records = []
    for row in raw.itertuples(index=False):
        malicious = int(row.etiqueta) == 1
        records.append(make_record(
            source=spec, original_id=f"{row.hash}:{row.id_original}", message=row.cuerpo_sanitizado,
            subject=row.asunto, recipient=row.destinatario_normalizado, url=row.urls_desactivadas,
            channel="email", language="es", date=row.fecha, is_phishing=int(malicious),
            phishing_type="spear_phishing" if malicious else "not_applicable",
            attack_objective="targeted_recipient" if malicious else "", original_label=row.etiqueta,
            label_status="verified", quality_flags=["sanitized_content"],
        ))
    return pd.DataFrame(records), []


def normalize_sms_5971(spec: SourceSpec) -> tuple[pd.DataFrame, list[dict[str, object]]]:
    raw = read_source(spec, strings=True)
    records: list[dict[str, object]] = []
    excluded: list[dict[str, object]] = []
    for index, row in raw.iterrows():
        label = clean(row["LABEL"])
        folded = label.casefold()
        if folded == "spam":
            excluded.append({"source_dataset": spec.name, "original_id": index, "original_label": label, "reason": "spam_no_equivale_a_phishing"})
            continue
        malicious = folded == "smishing"
        flags = ["unverified_provenance", "license_unknown"]
        records.append(make_record(
            source=spec, original_id=index, message=row["TEXT"],
            url="present" if clean(row["URL"]).casefold() == "yes" else "",
            phone="present" if clean(row["PHONE"]).casefold() == "yes" else "",
            channel="sms", language=language_heuristic(row["TEXT"]), is_phishing=int(malicious),
            phishing_type="smishing" if malicious else "not_applicable", original_label=label,
            label_status="provisional", quality_flags=flags,
        ))
    return pd.DataFrame(records), excluded


def normalize_phishling(spec: SourceSpec) -> tuple[pd.DataFrame, list[dict[str, object]]]:
    raw = read_source(spec, strings=True)
    columns = list(raw.columns)
    id_col, date_col, subject_col, sender_col, domain_col = columns[:5]
    attack_col, language_col, verdict_col = columns[6], columns[11], columns[14]
    records: list[dict[str, object]] = []
    excluded: list[dict[str, object]] = []
    for _, row in raw.iterrows():
        verdict = clean(row[verdict_col])
        if "phishing confirmado" not in normalize_text(verdict):
            excluded.append({
                "source_dataset": spec.name, "original_id": clean(row[id_col]),
                "original_label": verdict, "reason": "veredicto_no_confirmado",
            })
            continue
        records.append(make_record(
            source=spec, original_id=row[id_col], message="", subject=row[subject_col],
            sender=row[sender_col], url=row[domain_col], channel="email",
            language=language_code(row[language_col], row[subject_col]), date=row[date_col], is_phishing=1,
            phishing_type="unknown", attack_objective=row[attack_col], original_label=verdict,
            label_status="verified", quality_flags=["subject_only"],
        ))
    return pd.DataFrame(records), excluded


def normalize_imc25(spec: SourceSpec) -> tuple[pd.DataFrame, list[dict[str, object]]]:
    raw = read_source(spec, strings=True)
    records = []
    for index, row in raw.iterrows():
        text = row["text"]
        records.append(make_record(
            source=spec, original_id=index, message=text, sender=row["sender_id"], channel="sms",
            language=language_code(row["language"], text), date=row["time"], is_phishing=1,
            phishing_type="smishing", attack_objective=row["scam_type"], original_label=row["scam_type"],
            label_status="verified", quality_flags=[],
        ))
    return pd.DataFrame(records), []


NORMALIZERS: dict[str, Callable[[SourceSpec], tuple[pd.DataFrame, list[dict[str, object]]]]] = {
    "email_detection_50k": normalize_email_50k,
    "spaphish_v5": normalize_spaphish,
    "spearphishmx_v1": normalize_spear,
    "sms_spam_5971": normalize_sms_5971,
    "phishling_es": normalize_phishling,
    "imc25_smishing": normalize_imc25,
}


def build_master() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    frames: list[pd.DataFrame] = []
    exclusions: list[dict[str, object]] = []
    summaries: list[dict[str, object]] = []
    for spec in SOURCES:
        if spec.name not in NORMALIZERS:
            exclusions.append({
                "source_dataset": spec.name, "original_id": "*", "original_label": "*",
                "reason": spec.decision,
            })
            continue
        frame, source_exclusions = NORMALIZERS[spec.name](spec)
        frame = frame.reindex(columns=MASTER_COLUMNS)
        frames.append(frame)
        exclusions.extend(source_exclusions)
        summaries.append({
            "source_dataset": spec.name,
            "source_records": len(read_source(spec)),
            "integrated_records": len(frame),
            "excluded_records": len(source_exclusions),
            "decision": spec.decision,
        })
    master = pd.concat(frames, ignore_index=True)
    return master, pd.DataFrame(exclusions), pd.DataFrame(summaries)
