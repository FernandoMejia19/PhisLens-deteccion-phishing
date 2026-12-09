from __future__ import annotations

import pandas as pd

from .config import ALLOWED_TYPES, MASTER_COLUMNS


def validate_master(frame: pd.DataFrame) -> dict[str, int]:
    errors: list[str] = []
    if list(frame.columns) != MASTER_COLUMNS:
        errors.append("El esquema no coincide con MASTER_COLUMNS")
    if not frame["id"].is_unique:
        errors.append("id contiene duplicados")
    invalid_binary = sorted(set(frame["is_phishing"].dropna().astype(int)) - {0, 1})
    if invalid_binary:
        errors.append(f"is_phishing contiene valores inválidos: {invalid_binary}")
    invalid_types = sorted(set(frame["phishing_type"].dropna()) - ALLOWED_TYPES)
    if invalid_types:
        errors.append(f"phishing_type contiene valores inválidos: {invalid_types}")
    legitimate_invalid = frame.loc[frame["is_phishing"].eq(0), "phishing_type"].ne("not_applicable").sum()
    if legitimate_invalid:
        errors.append(f"{legitimate_invalid} registros legítimos no usan not_applicable")
    malicious_invalid = frame.loc[frame["is_phishing"].eq(1), "phishing_type"].eq("not_applicable").sum()
    if malicious_invalid:
        errors.append(f"{malicious_invalid} registros maliciosos usan not_applicable")
    empty_content = frame["message"].fillna("").str.strip().eq("") & frame["subject"].fillna("").str.strip().eq("")
    if empty_content.any():
        errors.append(f"{int(empty_content.sum())} registros no tienen mensaje ni asunto")
    if errors:
        raise ValueError("; ".join(errors))
    return {
        "records": int(len(frame)),
        "legitimate": int(frame["is_phishing"].eq(0).sum()),
        "phishing": int(frame["is_phishing"].eq(1).sum()),
        "known_type": int(frame["phishing_type"].isin(ALLOWED_TYPES - {"unknown", "not_applicable"}).sum()),
        "unknown_type": int(frame["phishing_type"].eq("unknown").sum()),
        "needs_review": int(frame["label_status"].ne("verified").sum()),
    }
