# Backend de PhisLens

FastAPI modular bajo `backend/app`:

- `api/v1/endpoints`: rutas del sistema, modelo, análisis y noticias.
- `core`: configuración por entorno y errores.
- `schemas`: validación Pydantic.
- `ml/model_loader.py`: verificación SHA-256 y carga singleton del modelo configurado.
- `services/preprocessing_service.py`: adaptador al preprocesamiento oficial auditado.
- `services/prediction_service.py`: inferencia con clase positiva 1 y umbral 0,5.
- `services/ocr_workflow_service.py`: coordina extracción OCR y confirmación.
- `services/ocr_store.py`: persistencia SQLite y publicación transaccional del OCR canónico.
- `services/explanation_service.py`: indicadores explícitos que no alteran la predicción.

Ejecuta desde la raíz:

```powershell
python -m uvicorn backend.main:app --reload --port 8000
```

La documentación interactiva queda en `http://localhost:8000/docs`. Las respuestas de error usan `{ "error": { "code", "message" } }`. No se registran cuerpos de mensajes ni imágenes.

## Privacidad

El OCR v1 usa un temporal eliminado en `finally` y una sesión en memoria que se consume tras confirmar. El OCR `normalized-v1` decodifica la imagen en memoria y conserva texto, borrador y resultado en SQLite durante 30 minutos desde el primer borrador. Se puede recuperar una confirmación durante hasta 10 minutos dentro de ese plazo. Configura `PHISLENS_OCR_DB` para cambiar la ubicación privada por defecto. Consulta la [operación del almacenamiento OCR](../docs/evolucion-arquitectura/fase-01-contrato-normalizacion/persistencia-ocr-1b2.md).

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

Las variables del backend se leen del entorno del proceso; copiar `.env.example` a `.env` no las carga automáticamente. Usa `$env:PHISLENS_MODEL_ID="RF-012"` en PowerShell. Las sesiones OCR v1 requieren el mismo worker. Los workers del OCR canónico deben compartir el archivo SQLite local del mismo host.
