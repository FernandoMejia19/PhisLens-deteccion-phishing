from __future__ import annotations

import hashlib
import json
import sys
import threading
from pathlib import Path
from typing import Any

import joblib
import sklearn

from backend.app.core.exceptions import PhisLensError


PROJECT_ROOT = Path(__file__).resolve().parents[3]
ROBUSTNESS_ROOT = PROJECT_ROOT / "notebooks" / "modelado-experimental" / "robustez-generalizacion"
ARTIFACT_PATH = ROBUSTNESS_ROOT / "modelos" / "candidate_for_external_validation.joblib"
LOCK_PATH = PROJECT_ROOT / "notebooks" / "modelado-experimental" / "validacion-externa" / "candidate" / "candidate_lock.json"


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class ModelLoader:
    """Verifica y carga B3 una sola vez, sin modificar el artefacto."""

    def __init__(self) -> None:
        self._model: Any | None = None
        self._lock = threading.Lock()

    def verify(self) -> dict[str, Any]:
        if not ARTIFACT_PATH.is_file() or not LOCK_PATH.is_file():
            raise PhisLensError("No se encontraron el artefacto B3 y su archivo de bloqueo.", status_code=503, code="model_unavailable")
        lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
        if file_sha256(ARTIFACT_PATH) != lock.get("artifact_sha256"):
            raise PhisLensError("La integridad del artefacto B3 no pudo verificarse.", status_code=503, code="model_integrity_error")
        expected = lock.get("runtime_versions", {}).get("scikit_learn")
        if expected and sklearn.__version__ != expected:
            raise PhisLensError(f"B3 requiere scikit-learn {expected}; el entorno usa {sklearn.__version__}.", status_code=503, code="model_runtime_incompatible")
        if lock.get("candidate_name") != "b3_word_char" or lock.get("decision_threshold") != 0.5:
            raise PhisLensError("El bloqueo de B3 no coincide con la configuración aprobada.", status_code=503)
        return lock

    def get(self) -> Any:
        if self._model is None:
            with self._lock:
                if self._model is None:
                    self.verify()
                    if str(ROBUSTNESS_ROOT) not in sys.path:
                        sys.path.insert(0, str(ROBUSTNESS_ROOT))
                    self._model = joblib.load(ARTIFACT_PATH)
        return self._model

    def status(self, *, load: bool = False) -> dict[str, Any]:
        try:
            lock = self.verify()
            if load:
                self.get()
            return {
                "available": True,
                "loaded": self._model is not None,
                "model_id": lock["candidate_name"],
                "positive_class": lock["positive_class"],
                "threshold": lock["decision_threshold"],
                "artifact_frozen": bool(lock["frozen"]),
                "integrity_verified": True,
                "validation_status": "internal_validation_only",
                "externally_validated": False,
            }
        except (PhisLensError, OSError, ValueError, json.JSONDecodeError) as exc:
            return {
                "available": False,
                "loaded": False,
                "model_id": "b3_word_char",
                "validation_status": "internal_validation_only",
                "externally_validated": False,
                "error": str(exc),
            }


model_loader = ModelLoader()
