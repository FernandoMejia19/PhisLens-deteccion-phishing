from __future__ import annotations

import re
from typing import Iterable

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.feature_extraction.text import TfidfVectorizer


URL_TOKEN_RE = re.compile(r"(?i)<URL>")
HXXP_URL_RE = re.compile(r"(?i)\bhxxps?://[^\s<>]+")
HTTP_URL_RE = re.compile(r"(?i)\bhttps?://[^\s<>]+")
DOMAIN_RE = re.compile(r"(?i)\b[\w.-]+(?:\[\.\]|\.)(?:com|net|org|co|io|mx|ec|info|es|uk)\b")
NAMED_ENTITY_RE = re.compile(r"(?i)(?:<\s*)?NAMED_ENTITY(?:\s*>)?")
PHONE_PLACEHOLDER_RE = re.compile(
    r"(?i)<(?:PHONE(?:_NUMBER)?|TELEFONO|TELÉFONO|US_BANK_NUMBER)>"
)
GENERIC_PLACEHOLDER_RE = re.compile(r"<[A-ZÁÉÍÓÚÑ_]{3,}>")


def normalize_markers(text: object, mode: str) -> str:
    value = "" if text is None or pd.isna(text) else str(text)
    if mode == "raw":
        return value
    if mode not in {"normalized", "masked"}:
        raise ValueError(f"Modo de marcadores no reconocido: {mode}")

    if mode == "normalized":
        value = URL_TOKEN_RE.sub(" URL_NORMALIZADA ", value)
        value = HXXP_URL_RE.sub(" URL_NORMALIZADA ", value)
        value = HTTP_URL_RE.sub(" URL_NORMALIZADA ", value)
        value = DOMAIN_RE.sub(" URL_NORMALIZADA ", value)
        value = NAMED_ENTITY_RE.sub(" ENTIDAD_NORMALIZADA ", value)
        value = PHONE_PLACEHOLDER_RE.sub(" TELEFONO_NORMALIZADO ", value)
        value = GENERIC_PLACEHOLDER_RE.sub(" MARCADOR_NORMALIZADO ", value)
        value = value.replace("[.]", ".")
    else:
        value = URL_TOKEN_RE.sub(" ", value)
        value = HXXP_URL_RE.sub(" ", value)
        value = HTTP_URL_RE.sub(" ", value)
        value = DOMAIN_RE.sub(" ", value)
        value = NAMED_ENTITY_RE.sub(" ", value)
        value = PHONE_PLACEHOLDER_RE.sub(" ", value)
        value = GENERIC_PLACEHOLDER_RE.sub(" ", value)
        value = value.replace("[.]", " ")
    return re.sub(r"\s+", " ", value).strip()


class MarkerNormalizer(BaseEstimator, TransformerMixin):
    def __init__(self, mode: str = "raw") -> None:
        self.mode = mode

    def fit(self, X: Iterable[object], y: object = None) -> "MarkerNormalizer":
        return self

    def transform(self, X: Iterable[object]) -> np.ndarray:
        values = np.asarray(X, dtype=object).reshape(-1)
        return np.asarray([normalize_markers(value, self.mode) for value in values], dtype=object)

    def get_feature_names_out(self, input_features: object = None) -> np.ndarray:
        return np.asarray(["texto_normalizado"], dtype=object)


class BlockTfidfVectorizer(BaseEstimator, TransformerMixin):
    """Vectoriza asunto y bloques del cuerpo y agrega cada documento mediante máximo."""

    def __init__(
        self,
        block_chars: int = 1200,
        overlap_chars: int = 200,
        max_features: int = 20000,
        min_df: int = 3,
        max_df: float = 0.95,
        marker_mode: str = "raw",
    ) -> None:
        self.block_chars = block_chars
        self.overlap_chars = overlap_chars
        self.max_features = max_features
        self.min_df = min_df
        self.max_df = max_df
        self.marker_mode = marker_mode

    def _rows(self, X: object) -> list[tuple[str, str]]:
        if isinstance(X, pd.DataFrame):
            values = X.iloc[:, :2].fillna("").astype(str).to_numpy()
        else:
            values = np.asarray(X, dtype=object)
            if values.ndim == 1:
                values = values.reshape(-1, 2)
        return [(str(row[0] or ""), str(row[1] or "")) for row in values]

    def _blocks(self, subject: str, message: str) -> list[str]:
        blocks = []
        subject_value = normalize_markers(subject, self.marker_mode).strip()
        message_value = normalize_markers(message, self.marker_mode).strip()
        if subject_value:
            blocks.append(f"ASUNTO {subject_value}")
        step = max(1, self.block_chars - self.overlap_chars)
        if message_value:
            for start in range(0, len(message_value), step):
                block = message_value[start:start + self.block_chars]
                if block:
                    blocks.append(f"MENSAJE {block}")
                if start + self.block_chars >= len(message_value):
                    break
        return blocks or ["MENSAJE"]

    def fit(self, X: object, y: object = None) -> "BlockTfidfVectorizer":
        all_blocks = [
            block
            for subject, message in self._rows(X)
            for block in self._blocks(subject, message)
        ]
        self.vectorizer_ = TfidfVectorizer(
            lowercase=True,
            sublinear_tf=True,
            norm="l2",
            dtype=np.float32,
            ngram_range=(1, 2),
            min_df=self.min_df,
            max_df=self.max_df,
            max_features=self.max_features,
            token_pattern=r"(?u)\b\w[\w@./:?&%#=-]+\b",
        )
        self.vectorizer_.fit(all_blocks)
        return self

    def transform(self, X: object) -> sparse.csr_matrix:
        rows = []
        for subject, message in self._rows(X):
            matrix = self.vectorizer_.transform(self._blocks(subject, message))
            pooled = sparse.csr_matrix(matrix.max(axis=0))
            rows.append(pooled)
        return sparse.vstack(rows, format="csr")

    def get_feature_names_out(self, input_features: object = None) -> np.ndarray:
        return self.vectorizer_.get_feature_names_out()

