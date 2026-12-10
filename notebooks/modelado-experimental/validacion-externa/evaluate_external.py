from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from validation_lib.evaluator import evaluate_external


ROOT = Path(__file__).resolve().parent


def main() -> None:
    parser = argparse.ArgumentParser(description="Evalúa B3 con un corpus externo sin reajuste")
    parser.add_argument("--input", type=Path, required=True, help="CSV conforme al esquema externo")
    parser.add_argument("--output", type=Path, default=ROOT / "resultados", help="Carpeta de resultados")
    args = parser.parse_args()
    frame = pd.read_csv(args.input, dtype=str, keep_default_na=False)
    status = evaluate_external(frame, args.output)
    print(json.dumps(status, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

