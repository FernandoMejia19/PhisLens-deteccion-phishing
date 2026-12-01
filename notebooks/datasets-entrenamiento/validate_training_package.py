"""Valida que el paquete activo de correo y SMS sea coherente antes de entrenar."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parent
EXPECTED = {
    "email/deteccion_binaria": ("is_phishing", {0, 1}),
    "email/spear_phishing": ("is_phishing", {0, 1}),
    "sms/clasificacion_tema": (
        "scam_theme",
        {"banking", "delivery", "government", "telecom", "family_emergency", "other"},
    ),
}


def validate_dataset(relative: str, target: str, labels: set[object]) -> list[str]:
    errors: list[str] = []
    folder = ROOT / relative
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    parts = {
        split: pd.read_csv(folder / "data" / f"{split}.csv")
        for split in ("train", "validation", "test")
    }
    frame = pd.concat(parts.values(), ignore_index=True)

    if set(frame["channel"].unique()) != {"email" if relative.startswith("email/") else "sms"}:
        errors.append(f"{relative}: canal inesperado")
    if not frame["record_id"].is_unique:
        errors.append(f"{relative}: record_id duplicado")
    if frame["text"].fillna("").str.strip().eq("").any():
        errors.append(f"{relative}: texto vacío")
    if set(frame[target].unique()) != labels:
        errors.append(f"{relative}: etiquetas {set(frame[target].unique())} != {labels}")
    if set(frame["split"].unique()) != {"train", "validation", "test"}:
        errors.append(f"{relative}: particiones incompletas")
    for left, right in (("train", "validation"), ("train", "test"), ("validation", "test")):
        overlap = set(parts[left]["group_id"]) & set(parts[right]["group_id"])
        if overlap:
            errors.append(f"{relative}: {len(overlap)} grupos cruzan {left}/{right}")
    if len(frame) != manifest["generated"]["records"]:
        errors.append(f"{relative}: total distinto del manifiesto")
    return errors


def main() -> None:
    catalog = pd.read_csv(ROOT / "catalogo_general.csv")
    active = set(catalog["folder"])
    if active != set(EXPECTED):
        raise SystemExit(f"Catálogo activo inesperado: {active}")
    if catalog.astype(str).apply(lambda col: col.str.contains("quishing|vishing", case=False).any()).any():
        raise SystemExit("El catálogo activo todavía menciona QR o voz")

    errors = []
    for relative, (target, labels) in EXPECTED.items():
        errors.extend(validate_dataset(relative, target, labels))
    if errors:
        raise SystemExit("\n".join(errors))
    print("OK: paquete de correo y SMS válido para las tareas declaradas.")


if __name__ == "__main__":
    main()
