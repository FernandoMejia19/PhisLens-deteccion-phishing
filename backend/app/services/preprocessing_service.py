from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[3]
VALIDATION_ROOT = PROJECT_ROOT / "notebooks" / "modelado-experimental" / "validacion-externa"
if str(VALIDATION_ROOT) not in sys.path:
    sys.path.insert(0, str(VALIDATION_ROOT))

from validation_lib.preprocessing import prepare_model_frame  # noqa: E402


def prepare_input(subject: str, message: str) -> pd.DataFrame:
    source = pd.DataFrame([{"evaluation_subject": subject, "evaluation_text": message}])
    return prepare_model_frame(source)
