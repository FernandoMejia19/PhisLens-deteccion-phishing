from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from validation_lib.audit import audit_external_corpus


ROOT = Path(__file__).resolve().parent


def main() -> None:
    parser = argparse.ArgumentParser(description="Audita el corpus externo sin cargar ni ejecutar B3")
    parser.add_argument("--input", type=Path, required=True, help="CSV conforme al esquema externo")
    parser.add_argument(
        "--output", type=Path, default=ROOT / "resultados-auditoria",
        help="Carpeta exclusiva para resultados de auditoría",
    )
    parser.add_argument(
        "--evidence-root", type=Path,
        help="Directorio privado usado para resolver capture_reference y comprobar SHA-256",
    )
    args = parser.parse_args()
    frame = pd.read_csv(args.input, dtype=str, keep_default_na=False)
    status = audit_external_corpus(frame, args.output, evidence_root=args.evidence_root)
    print(json.dumps(status, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
