# Backend de PhisLens

FastAPI modular bajo `backend/app`:

- `api/v1/endpoints`: rutas del sistema, modelo, análisis y noticias.
- `core`: configuración por entorno y errores.
- `schemas`: validación Pydantic.
- `ml/model_loader.py`: verificación SHA-256 y carga singleton del modelo configurado.
- `services/preprocessing_service.py`: adaptador al preprocesamiento oficial auditado.
- `services/prediction_service.py`: inferencia con clase positiva 1 y umbral 0,5.
- `services/ocr_workflow_service.py`: archivo temporal y confirmación efímera.
- `services/explanation_service.py`: indicadores explícitos que no alteran la predicción.

Ejecuta desde la raíz:

```powershell
python -m uvicorn backend.main:app --reload --port 8000
```

La documentación interactiva queda en `http://localhost:8000/docs`. Las respuestas de error usan `{ "error": { "code", "message" } }`. No se registran cuerpos de mensajes ni imágenes.

## Privacidad

El OCR escribe los bytes en un temporal, invoca EasyOCR y elimina el archivo en un bloque `finally`. Sólo conserva en memoria el identificador y metadatos mínimos de una transcripción pendiente durante 30 minutos. La confirmación consume esa sesión. Reiniciar el backend elimina todas las sesiones.

## Integridad del modelo

RF-012 es el modelo predeterminado. Antes de cargar el Joblib se comprueban hash, metadatos, versiones del entorno científico y umbral 0,5. El lifespan de FastAPI lo carga una vez por proceso; una incompatibilidad impide iniciar el servicio. `PHISLENS_MODEL_ID=B3` permite seleccionar el baseline en una ejecución controlada.
## Contrato de análisis

`POST /api/v1/analyze/text` recibe `subject` (opcional), `message` y `source_type` (general, email, sms o whatsapp).

`POST /api/v1/analyze/image` recibe el archivo multipart `image` (PNG/JPEG/WEBP hasta 10 MB). Devuelve `analysis_id`, texto editable, asunto sugerido, advertencias OCR y `processing_ms`. No ejecuta el clasificador.

`POST /api/v1/analyze/image/confirm` recibe `analysis_id`, `confirmed_text` y `subject`. Usa exactamente el mismo preprocesamiento e inferencia que el texto manual. La sesión se consume únicamente al completar la inferencia; permite reintentar un fallo temporal.

Las respuestas finales incluyen:
- `analysis_id`, `status`, `input_type` (text/image), `source_type`.
- `original_text` y `processed_input` para la consulta actual.
- `prediction.predicted_class`: 0 = legítimo según el clasificador; 1 = phishing.
- `prediction.label`: no_phishing_indications / possible_phishing.
- `phishing_score`, `legitimate_score`, `threshold=0.5` y aviso de puntuación no calibrada.
- `model`: model_id, version, sha256, mlflow_run_id y estado de validación.
- `ocr.status`: not_applicable o confirmed.
- `warnings`, `processing_ms`, indicadores, explicación y recomendaciones.

En imagen, `processing_ms` suma OCR e inferencia; excluye el tiempo de revisión humana y la transferencia de red. No se atribuye un tipo de ataque a partir del clasificador binario.

Los errores devuelven `error.code` y `error.message`: 422 para entradas inválidas o sin texto legible, 413 para tamaño excesivo, 415 para formato no admitido, 404 para sesión inexistente/expirada y 503 para fallo de modelo/OCR/inferencia. Un fallo no devuelve puntuaciones simuladas.

Las rutas de salud, estado del modelo y noticias continúan disponibles. OpenAPI es la referencia ejecutable de los contratos.

Las variables del backend se leen del entorno del proceso; copiar `.env.example` a `.env` no las carga automáticamente. Usa `$env:PHISLENS_MODEL_ID="RF-012"` en PowerShell. Las sesiones OCR en memoria requieren un único worker mientras no exista un almacén compartido.
