from __future__ import annotations

from uuid import uuid4
from time import perf_counter
import math

from backend.app.core.exceptions import PhisLensError

from backend.app.ml.model_loader import model_loader
from backend.app.services.explanation_service import detected_indicators, recommendations, user_explanation
from backend.app.services.preprocessing_service import prepare_input


EXPERIMENTAL_NOTICE = (
    "Candidato experimental integrado: sólo cuenta con validación interna y puede equivocarse. "
    "No sustituye la verificación humana ni demuestra rendimiento en mensajes reales."
)
SCORE_NOTICE = (
    "La puntuación es la salida del clasificador con umbral 0,5; no es una probabilidad calibrada "
    "de que el mensaje sea realmente fraudulento."
)


def analyze_text(subject: str, message: str, source_type: str) -> dict[str, object]:
    started = perf_counter()
    if not isinstance(message, str) or not message.strip() or not isinstance(subject, str):
        raise PhisLensError("El mensaje debe contener texto válido.", status_code=422, code="invalid_text")
    frame = prepare_input(subject, message)
    model = model_loader.get()
    try:
        classes = list(model.named_steps["classifier"].classes_)
        if len(classes) != 2 or set(classes) != {0, 1}:
            raise ValueError("Clases incompatibles")
        probability = float(model.predict_proba(frame)[0, classes.index(1)])
        if not math.isfinite(probability) or not 0 <= probability <= 1:
            raise ValueError("Puntuación inválida")
    except Exception as exc:
        raise PhisLensError("No fue posible analizar el mensaje. Intenta nuevamente.", status_code=503, code="inference_error") from exc
    metadata = model_loader.metadata()
    predicted_class = int(probability >= 0.5)
    indicators = detected_indicators(f"{subject}\n{message}".strip())
    return {
        "analysis_id": uuid4().hex,
        "source_type": source_type,
        "input_type": "text",
        "model": metadata,
        "ocr": {"status": "not_applicable"},
        "structured_extraction": {},
        "warnings": [EXPERIMENTAL_NOTICE],
        "processing_ms": round((perf_counter() - started) * 1000, 3),
        "original_text": message,
        "processed_input": str(frame.iloc[0]["model_text"]),
        "prediction": {
            "label": "possible_phishing" if predicted_class else "no_phishing_indications",
            "predicted_class": predicted_class,
            "phishing_score": round(probability, 6),
            "legitimate_score": round(1.0 - probability, 6),
            "threshold": 0.5,
            "score_notice": SCORE_NOTICE,
        },
        "indicators": indicators,
        "explanation": user_explanation(bool(predicted_class), indicators, metadata["model_id"]),
        "recommendations": recommendations(bool(predicted_class), indicators),
        "experimental_notice": EXPERIMENTAL_NOTICE,
    }
