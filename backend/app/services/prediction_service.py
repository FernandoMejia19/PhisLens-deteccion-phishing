from __future__ import annotations

from uuid import uuid4

from backend.app.ml.model_loader import model_loader
from backend.app.services.explanation_service import detected_indicators, recommendations, user_explanation
from backend.app.services.preprocessing_service import prepare_input


EXPERIMENTAL_NOTICE = (
    "Resultado experimental de apoyo: B3 sólo cuenta con validación interna y puede equivocarse. "
    "No sustituye la verificación humana ni demuestra rendimiento en mensajes reales."
)
SCORE_NOTICE = (
    "La puntuación es la salida del clasificador con umbral 0,5; no es una probabilidad calibrada "
    "de que el mensaje sea realmente fraudulento."
)


def analyze_text(subject: str, message: str, source_type: str) -> dict[str, object]:
    frame = prepare_input(subject, message)
    model = model_loader.get()
    classes = list(model.named_steps["classifier"].classes_)
    probability = float(model.predict_proba(frame)[0, classes.index(1)])
    predicted_class = int(probability >= 0.5)
    indicators = detected_indicators(f"{subject}\n{message}".strip())
    return {
        "analysis_id": uuid4().hex,
        "source_type": source_type,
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
        "explanation": user_explanation(bool(predicted_class), indicators),
        "recommendations": recommendations(bool(predicted_class), indicators),
        "experimental_notice": EXPERIMENTAL_NOTICE,
    }
