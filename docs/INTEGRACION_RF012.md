# Integración funcional de RF-012 en PhisLens

Fecha: 19 de diciembre de 2026.

Estado: candidato experimental integrado, con validación externa pendiente.

## Diagnóstico previo

La aplicación ya tenía FastAPI modular, Astro/TypeScript, entrada manual, extracción OCR y confirmación editable. Los endpoints de análisis se reutilizaron. El cargador estaba fijado a B3 y la interfaz mostraba ese nombre de forma estática.

RF-012 se identificó en la campaña extendida y se contrastó con el manifiesto de consolidación y el registro del experimento. Su carga se comprobó antes de implementar la integración: contiene el pipeline completo y clases numéricas [0, 1].

No fue necesario reemplazar el OCR ni el preprocesamiento. Se amplió el cargador existente para seleccionar modelos, verificar sus dependencias y cargarlos durante el inicio de FastAPI.

## Artefacto e identidad

| Campo | Valor |
|---|---|
| Modelo predeterminado | RF-012 |
| Variante | features_005 |
| Versión | 20261219T134600Z-0df05465/features_005 |
| Run MLflow | 0f52d07413b144bab8ccb1765f832ce9 |
| Umbral | 0,5 |
| Clase positiva | 1 |
| Clases | 0 = legítimo según el clasificador; 1 = phishing |
| Estado | Validación interna; sin validación externa completada |

Artefacto:

`experiments/random_forest/extended_campaigns/20261219T134600Z-0df05465/RF-012/features_005/pipeline.joblib`

SHA-256 verificado antes y después de la implementación:

```text
f28b2be17ae2dcb3f162dddcc99e4d1bbabe41a19cfa2e2f05606e7029bf2ba3
```

Referencias de integridad:

- `experiment.json` en la misma carpeta del artefacto.
- `experiments/random_forest/consolidation/20261219/freeze_manifest.json`.

B3 permanece disponible mediante `PHISLENS_MODEL_ID=B3`. Su SHA-256 se conserva:

```text
7a78487a2ee1e495096001bd8f810e900815b45c6df32defd991f99377545a99
```

El loader obtiene las rutas desde la raíz del repositorio, sin depender de las rutas absolutas del equipo registradas en los experimentos. RF-012 estaba ignorado por una regla general: se añadió una excepción exacta en `.gitignore` para poder incluirlo en una futura publicación. El Joblib original no fue modificado ni reserializado.

## Pipeline de inferencia

1. Se validan asunto, mensaje y tipo de entrada.
2. Se utiliza `validation_lib.preprocessing.prepare_model_frame`, ya auditado para el pipeline original: `ASUNTO {subject}\nMENSAJE {message}` y cinco variables estructurales.
3. Se ejecuta el Joblib original: normalizador de marcadores raw, TF-IDF de palabras y caracteres, escalador estructural, SelectKBest de 2.000 características y Random Forest.
4. Se localiza la columna de la clase positiva en `classes_`; no se presupone su posición.
5. Se aplica el umbral 0,5 y se añaden indicadores de apoyo y avisos.

El modelo se carga una vez por proceso en el lifespan de FastAPI. Un modelo ausente, hash incorrecto, versión incompatible o clases incorrectas impiden su carga. Se registran ID, versión y hash; no se registran cuerpos de mensajes.

La inferencia no ejecuta fit, no crea vectorizadores y no consulta MLflow en red. Las versiones comprobadas son NumPy 2.5.4, pandas 3.1.1, SciPy 1.18.1, scikit-learn 1.9.1 y Joblib 1.6.0, ya presentes en requirements.txt.

## Texto e imágenes

Texto manual y texto OCR confirmado comparten preprocesamiento y clasificador. Las imágenes se validan por tamaño, extensión, MIME y formato real. Se admiten PNG/JPEG y se conserva WEBP como formato adicional.

EasyOCR devuelve una transcripción editable. El frontend muestra sus advertencias; después de la confirmación se clasifica únicamente el texto. El archivo temporal se elimina y el servidor conserva sólo estado y metadatos OCR durante 30 minutos. Si falla la inferencia, la sesión sigue disponible para reintentar; se consume al completar el análisis.

La interfaz consulta el modelo activo, muestra resultados reales y permite reiniciar. Las respuestas tardías de solicitudes anteriores se descartan cuando se inicia o reinicia otro análisis.

## Endpoints y contrato

| Método y ruta | Uso |
|---|---|
| GET /api/v1/health | Salud del servicio/modelo |
| GET /api/v1/model/status | Identidad, versión, hash y disponibilidad |
| POST /api/v1/analyze/text | Texto manual |
| POST /api/v1/analyze/image | Extracción OCR sin clasificar |
| POST /api/v1/analyze/image/confirm | Clasificar transcripción revisada |
| GET /api/v1/cyber-news | Noticias existentes |

Se mantienen las rutas de compatibilidad anteriores.

La respuesta final contiene ID de análisis, tipo de entrada, canal declarado/detectado, texto analizado, clase binaria, puntuación, umbral, identidad/version/hash del modelo, estado OCR, advertencias y tiempo de procesamiento. Los errores usan `error.code` y `error.message`.

La puntuación no se presenta como probabilidad calibrada. Los indicadores por reglas son observaciones auxiliares, no una clasificación de modalidad ni una explicación causal del Random Forest.

En imágenes el tiempo suma OCR e inferencia; excluye revisión humana y transporte de red.

## Archivos creados y modificados

Nuevos:

- `tests/test_rf012_integration.py`: carga, hash, configuración, clases, inferencia, paridad con pipeline, errores y OCR.
- `frontend/playwright.config.ts`: servidores aislados y Chromium.
- `frontend/e2e/analysis.spec.ts`: integración real desde el navegador.
- `docs/INTEGRACION_RF012.md`: este reporte.

Modificados:

- `backend/app/ml/model_loader.py`: selección RF-012/B3, integridad, dependencias y caché.
- `backend/app/main.py`: carga al iniciar FastAPI.
- `backend/app/services/prediction_service.py`: respuesta trazable y errores de inferencia.
- `backend/app/services/preprocessing_service.py`: reutilizado sin cambios.
- `backend/app/services/explanation_service.py`: nombre dinámico del modelo.
- `backend/app/services/ocr_workflow_service.py`: tiempos, formato real, metadatos y reintentos.
- `backend/app/api/v1/endpoints/analyze.py`: confirmación y estado OCR.
- `backend/app/schemas/analysis.py`: contrato ampliado.
- `frontend/src/pages/index.astro` y `frontend/src/scripts/app.ts`: identidad dinámica, advertencias y reinicio.
- `frontend/package.json` y `frontend/pnpm-lock.yaml`: Playwright y tipos de Node.
- `tests/test_backend_analysis.py`: expectativas del modelo predeterminado.
- `.env.example`, `.gitignore`, `README.md`, `backend/README.md` y `frontend/README.md`.

Había cambios ajenos a esta tarea en el caché de noticias, informes y carpetas experimentales. Las pruebas de navegador pueden actualizar el caché de noticias mediante su flujo normal.

## Pruebas y resultados

La batería seleccionada tiene 42 pruebas aprobadas (11,82 segundos en la última ejecución). Comprueba carga única, hashes, selección de B3, versiones, clases, entradas inválidas, formato real de imagen, fallos de OCR, ausencia de texto, reintentos, contrato API y coincidencia entre API y pipeline original. Un test bloquea explícitamente Pipeline.fit durante carga e inferencia.

La última ejecución de Playwright terminó con 5 pruebas aprobadas en 44,1 segundos. La compilación final de Astro/TypeScript terminó correctamente, con 0 errores, 0 advertencias y 0 sugerencias. Se añadió @types/node como dependencia de desarrollo para comprobar los archivos de configuración y pruebas.

Las pruebas E2E ejecutan Chromium con servidores reales en los puertos 8001 y 4322. No interceptan ni simulan respuestas de análisis. Se comprobaron los cinco casos:

| Caso | Resultado funcional | Puntuación phishing observada | Observación |
|---|---|---:|---|
| Recordatorio legítimo ficticio | Flujo completo | 0,958048 | Falso positivo conservado y documentado |
| Mensaje phishing ficticio | Flujo completo | 0,760692 | Clasificado como phishing |
| Captura de correo de ejemplo | OCR y confirmación completos | 0,834913 | 456 caracteres OCR; sin etiqueta científica asignada |
| Captura de WhatsApp de ejemplo | OCR y confirmación completos | 0,880564 | 125 caracteres OCR; sin etiqueta científica asignada |
| Entrada vacía | Validación de interfaz | No aplica | No se envió una petición de inferencia |

Las capturas utilizadas son `ocr-phishing/data/ejcorreo.png` y `ocr-phishing/data/ejwpp.jpg`. No se utilizaron EXT-001 a EXT-005. Los adjuntos de resultados sólo conservan puntuaciones, clases, conteos y metadatos del modelo, sin transcripciones.

**Aprobar un test funcional no significa acertar la clasificación.** Los cuatro ejemplos produjeron clase 1; el recordatorio legítimo es un falso positivo. No se eligieron nuevos ejemplos para ocultar ese error ni se ajustó el umbral. Las capturas son ejemplos de OCR, no un conjunto etiquetado para validar el clasificador.

El reporte automático local queda en `frontend/test-results/e2e-results.json`, excluido de Git. Los avisos de deprecación de OpenTelemetry/Starlette y de PyTorch/CPU no impidieron las pruebas.

## Ejecución local

Instalar según el README raíz. Desde la raíz, iniciar el backend:

```powershell
$env:PHISLENS_MODEL_ID="RF-012"
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

En otra terminal:

```powershell
cd frontend
pnpm dev
```

Abrir http://127.0.0.1:4321. Para reproducir las pruebas:

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_rf012_integration.py tests/test_backend_analysis.py tests/test_backend_api.py tests/test_structured_ocr_extraction.py tests/test_information_extraction.py
cd frontend
pnpm exec playwright install chromium
pnpm test:e2e
pnpm build
```

## Limitaciones y pendientes

- RF-012 sigue sin validación externa independiente. Estas pruebas no constituyen nueva validación científica.
- El falso positivo del mensaje legítimo requiere evaluación posterior de generalización; la integración no lo corrige.
- La confianza OCR y la puntuación del clasificador no son probabilidades calibradas.
- Las sesiones OCR viven en un único proceso: para múltiples workers se necesitaría un almacén compartido.
- La primera ejecución OCR puede descargar pesos; conviene preparar la caché antes de una demostración sin Internet.
- No se entrenaron modelos, no se modificaron artefactos ni etiquetas y no se usó el conjunto test para decisiones.
- Los cambios quedan locales: al publicarlos se debe incluir el Joblib de RF-012 habilitado por la excepción de Git.
