from __future__ import annotations

import hashlib
import re
import unicodedata

import pandas as pd


URL_RE = re.compile(r"(?i)\b(?:https?://|www\.)\S+|\b[\w.-]+\.(?:com|net|org|co|io|mx|ec)\b")
PHONE_RE = re.compile(r"(?<!\w)(?:\+?\d[\d ()-]{6,}\d)(?!\w)")
URGENCY_WORDS = {
    "urgent", "urgente", "immediately", "inmediatamente", "today", "hoy",
    "expire", "vence", "suspend",
}
CREDENTIAL_WORDS = {
    "password", "contraseña", "credential", "credencial", "login",
    "inicia sesión", "verify", "verifica",
}
STRUCTURAL_COLUMNS = [
    "message_length", "url_count", "special_char_count",
    "urgency_term_count", "credential_term_count",
]
MODEL_INPUT_COLUMNS = ["subject", "message", "model_text", *STRUCTURAL_COLUMNS]


def clean(value: object) -> str:
    if value is None or pd.isna(value):
        return ""
    return str(value).strip()


def normalize_text(value: object) -> str:
    text = unicodedata.normalize("NFKC", clean(value)).casefold()
    return re.sub(r"\s+", " ", text).strip()


def feature_counts(subject: object, message: object) -> dict[str, int]:
    subject_value = clean(subject)
    message_value = clean(message)
    combined = f"{subject_value}\n{message_value}".strip()
    folded = normalize_text(combined)
    return {
        "message_length": len(combined),
        "url_count": len(URL_RE.findall(combined)),
        "special_char_count": sum(
            not char.isalnum() and not char.isspace() for char in combined
        ),
        "urgency_term_count": sum(folded.count(word) for word in URGENCY_WORDS),
        "credential_term_count": sum(folded.count(word) for word in CREDENTIAL_WORDS),
    }


def related_text(subject: object, message: object) -> str:
    combined = f"{clean(subject)}\n{clean(message)}".strip()
    text = normalize_text(combined)
    text = URL_RE.sub(" <url> ", text)
    text = re.sub(r"\b[\w.+-]+@[\w.-]+\b", " <email> ", text)
    text = PHONE_RE.sub(" <phone> ", text)
    text = re.sub(r"\d+", " <num> ", text)
    return re.sub(r"\s+", " ", text).strip()


def stable_hash(prefix: str, value: object, length: int = 24) -> str:
    digest = hashlib.sha256(normalize_text(value).encode("utf-8")).hexdigest()[:length]
    return f"{prefix}:{digest}"


def content_hashes(subject: object, message: object) -> dict[str, str]:
    combined = f"{clean(subject)}\n{clean(message)}".strip()
    return {
        "exact_group_id": stable_hash("exact", combined),
        "related_group_id": stable_hash("related", related_text(subject, message)),
        "text_sha256": hashlib.sha256(combined.encode("utf-8")).hexdigest(),
    }


def prepare_model_frame(
    frame: pd.DataFrame,
    subject_column: str = "evaluation_subject",
    message_column: str = "evaluation_text",
) -> pd.DataFrame:
    rows = []
    for row in frame.itertuples(index=False):
        subject = clean(getattr(row, subject_column))
        message = clean(getattr(row, message_column))
        counts = feature_counts(subject, message)
        rows.append({
            "subject": subject,
            "message": message,
            "model_text": f"ASUNTO {subject}\nMENSAJE {message}",
            **counts,
        })
    return pd.DataFrame(rows, columns=MODEL_INPUT_COLUMNS)


def preprocessing_audit(frame: pd.DataFrame, model_frame: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for source, prepared in zip(frame.itertuples(index=False), model_frame.itertuples(index=False)):
        hashes = content_hashes(prepared.subject, prepared.message)
        rows.append({
            "record_id": source.record_id,
            "evaluated_text_source": source.evaluated_text_source,
            "model_text_sha256": hashlib.sha256(prepared.model_text.encode("utf-8")).hexdigest(),
            **hashes,
            "message_length": prepared.message_length,
            "url_count": prepared.url_count,
            "special_char_count": prepared.special_char_count,
            "urgency_term_count": prepared.urgency_term_count,
            "credential_term_count": prepared.credential_term_count,
            "line_break_count": prepared.model_text.count("\n"),
        })
    return pd.DataFrame(rows)

