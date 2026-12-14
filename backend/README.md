# Backend de PhisLens

FastAPI modular bajo `backend/app`:

- `api/v1/endpoints`: rutas del sistema, modelo, análisis y noticias.
- `core`: configuración por entorno y errores.
- `schemas`: validación Pydantic.
- `ml/model_loader.py`: verificación SHA-256 y carga singleton de B3.
- `services/preprocessing_service.py`: adaptador al preprocesamiento oficial auditado.
- `services/prediction_service.py`: inferencia con clase positiva 1 y umbral 0,5.
- `services/ocr_workflow_service.py`: archivo temporal y confirmación efímera.
- `services/explanation_service.py`: indicadores explícitos que no alteran B3.

Ejecuta desde la raíz:

```powershell
python -m uvicorn backend.main:app --reload --port 8000
```

La documentación interactiva queda en `http://localhost:8000/docs`. Las respuestas de error usan `{ "error": { "code", "message" } }`. No se registran cuerpos de mensajes ni imágenes.

## Privacidad

El OCR escribe los bytes en un temporal, invoca EasyOCR y elimina el archivo en un bloque `finally`. Sólo conserva en memoria el identificador y metadatos mínimos de una transcripción pendiente durante 30 minutos. La confirmación consume esa sesión. Reiniciar el backend elimina todas las sesiones.

## Integridad del modelo

Antes de cargar el Joblib se comprueban el hash congelado, `b3_word_char`, scikit-learn 1.9.1 y el umbral 0,5. Una incompatibilidad deja `/model/status` como no disponible y evita inferencias.
