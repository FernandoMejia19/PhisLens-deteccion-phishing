# Fase 0. Diagnóstico técnico y arquitectónico de PhisLens

## 1. Resumen ejecutivo

PhisLens ya tiene un flujo de análisis por capas para texto manual y capturas. FastAPI reúne predicción, remitente, inspección local de URLs y evidencia. La clasificación que se destaca sigue siendo la salida binaria del modelo de contenido. Las señales de identidad, reputación y calidad aún carecen de una política común de decisión.

El modelo predeterminado que selecciona el código es **RF-012 / features_005**. **B3 / b3_word_char** permanece como referencia congelada y puede seleccionarse explícitamente. El resultado interno de ambos y la capacidad del producto para cargar un pipeline son cuestiones distintas de su rendimiento con mensajes reales.

La prioridad propuesta para Fase 1 es acordar e introducir el contrato de entrada, procedencia y disponibilidad. El principal problema de coherencia es que corregir la transcripción OCR actualiza contenido y URLs, mientras parte de la identidad y evidencia puede proceder de la lectura anterior.

## 2. Alcance de la auditoría

Instantánea de trabajo sobre commit `fa12003`. Se inventariaron los archivos versionados, el estado local, la API, la interfaz, los servicios, las pruebas, la configuración y los registros de experimentos y datasets. Los CSV y notebooks se trataron como artefactos de investigación. Se consultaron manifiestos, reportes y código de preparación sin recorrer registros personales ni ejecutar notebooks. El caché de noticias ya estaba modificado y existían `datos_recolectados/` y `docs/evidence/` sin seguimiento al inicio. Los paquetes instalados y las copias de campañas se trataron como dependencias o referencia histórica.

**Criterio de estado.** IMPLEMENTADA Y VERIFICADA exige una ejecución en esta fase y se limita al escenario observado. IMPLEMENTADA, NO VERIFICADA indica un camino conectado visto en el código. IMPLEMENTACIÓN PARCIAL indica cobertura incompleta. NO IMPLEMENTADA indica ausencia del flujo solicitado. NO SE PUDO DETERMINAR indica que el dato depende de evidencia operativa que no estuvo disponible.

## 3. Arquitectura actual

```mermaid
flowchart LR
    UI["Astro y TypeScript"] -->|Texto y canal| API["FastAPI /api/v1"]
    UI -->|Imagen| OCR["Validación, OCR y extracción"]
    OCR -->|Transcripción editable e ID| UI
    UI -->|Confirmación| API
    OCR -->|Metadatos originales| API
    API --> ML["Predicción y reglas de contenido"]
    API --> ID["Remitente y DNS opcional"]
    API --> URL["Inspección local de URLs"]
    UI -->|Consulta con consentimiento| SB["Endpoint Safe Browsing"]
    API --> N["Noticias RSS y caché"]
```

| Área | Evidencia y responsabilidad |
| --- | --- |
| Aplicación | `backend/main.py` exporta la app y agrega compatibilidad. `backend/app/main.py` define middleware, lifespan y errores. `api/v1/`, `schemas/`, `services/`, `ml/` y `core/` dividen HTTP, contrato e implementación. |
| Interfaz | `frontend/src/pages/index.astro`, `scripts/app.ts`, `scripts/sender-view.ts` y `styles/global.css`. |
| OCR | `backend/ocr_service.py` adapta `ocr-phishing/structured_ocr_extraction.py`. `ocr-phishing/results/` y `OCR_EVALUATION.md` conservan trabajo previo. |
| Datos | `notebooks/dataset-maestro/` construye y valida corpus. `notebooks/datasets-entrenamiento/manifest_general.json` inventaría paquetes y particiones por canal y tarea. `notebooks/validacion-datasets/`, `notebooks/reports/` y `notebooks/_fuera_alcance_phislens/` mantienen investigación y modalidades separadas. |
| ML | `notebooks/modelado-experimental/` conserva prototipos, robustez y validación externa. `experiments/random_forest/` conserva runners, registros, campañas y congelación. |
| Noticias | `information_extraction/` tiene servicio, esquemas, configuración, refresco y ASGI autónomo. FastAPI reutiliza el servicio. |
| Organización | `experiments/random_forest/campaigns/*/source/` contiene snapshots repetidos para reproducibilidad. El lock raíz `package-lock.json` queda fuera del paquete frontend que usa `frontend/pnpm-lock.yaml`. `docs/` ya contenía diagnósticos y entregas anteriores con alcances distintos. |

## 4. Tecnologías y dependencias

Python con FastAPI, Uvicorn, Pydantic y python-multipart, NumPy, pandas, SciPy, scikit-learn, Joblib, EasyOCR, PyTorch, torchvision, OpenCV, Pillow, phonenumbers, requests, feedparser y Beautiful Soup. MLflow, Jupyter y bibliotecas de evaluación coexisten en `requirements.txt`. Frontend Astro 5 y TypeScript 5, Node según `engines`, pnpm 11.25.0 según `frontend/package.json`, Playwright para E2E. Pytest y HTTPX soportan las pruebas Python. Las versiones declaradas describen el contrato del repositorio.

Arranque documentado con `python -m uvicorn backend.main:app` y `pnpm dev` dentro de `frontend`. Entradas auxiliares en `instalar.ps1`, `instalar.cmd`, `frontend/iniciar.ps1`, `frontend/iniciar.cmd` e `information_extraction/refresh_news.py`. Configuración en `.env.example`, `frontend/.env.example`, `frontend/astro.config.mjs`, `frontend/tsconfig.json` y los manifiestos de ML.

| Configuración | Efecto comprobable en código |
| --- | --- |
| `PUBLIC_API_URL` | URL de API en Astro. Por defecto localhost:8000. |
| `PHISLENS_ALLOWED_ORIGINS` | CORS de la aplicación. Por defecto orígenes locales en 4321, GET/POST y sin credenciales. |
| `PHISLENS_MAX_IMAGE_BYTES` | Límite de la ruta moderna, 10 MiB por defecto. El navegador y la ruta antigua fijan su propio límite. |
| `PHISLENS_MAX_TEXT_CHARS` | Se lee en configuración, pero los esquemas fijan 50.000 independientemente. |
| `PHISLENS_MODEL_ID` | RF-012 por defecto, B3 como alternativa. |
| `PHISLENS_DNS_ENABLED`, `PHISLENS_TRUSTED_DOMAINS` | DNS desactivado por defecto. Lista de dominios opcional para comparaciones. |
| `PHISLENS_SAFE_BROWSING_ENABLED`, `GOOGLE_SAFE_BROWSING_API_KEY` | Ambas condiciones son necesarias para la consulta con consentimiento. No se inspeccionaron valores de claves. |
| `NEWS_ALLOWED_ORIGINS` | CORS de la aplicación autónoma de noticias. |

La API lee el entorno del proceso. El ejemplo de configuración por sí solo no carga variables. El flujo local depende de los artefactos congelados y, para OCR, de pesos disponibles en caché o descargables.

## 5. Diagnóstico del backend

Rutas registradas por `backend/app/api/v1/router.py`, `endpoints/`, `backend/app/main.py` y `backend/main.py`.

| Método y ruta | Contrato y ejecución |
| --- | --- |
| GET `/api/v1/health`, GET `/health` | Estado de servicio y modelo, con ruta de compatibilidad. |
| GET `/api/v1/model/status?load=true` | Identidad, disponibilidad e integridad. El parámetro pide cargar el modelo configurado. |
| POST `/api/v1/analyze/text` | `TextAnalysisRequest` JSON con mensaje obligatorio, asunto opcional y canal general/email/sms/whatsapp. Extrae estructura y despacha análisis al pool de hilos. Devuelve `AnalysisResponse`. |
| POST `/api/v1/analyze/image` | Multipart `image`, PNG/JPEG/WEBP. Devuelve `OcrResponse` e ID pendiente. |
| POST `/api/v1/analyze/image/confirm` | `ImageConfirmationRequest` con ID, texto editado y asunto. Predice, agrega capas y consume sesión tras éxito. |
| POST `/api/v1/analyze/urls` | `UrlLookupRequest`, consentimiento booleano, máximo 20 cadenas de hasta 2048 caracteres. Devuelve diccionario con estado e ítems. |
| GET `/api/v1/cyber-news` | Límite de 1 a 6, `refresh` booleano. El ASGI autónomo `information_extraction/api.py` ofrece además filtro de idioma/modalidad y `GET /api/v1/cyber-news/methods`. |
| POST `/api/v1/analyze-image` | Ruta anterior oculta en OpenAPI, OCR con envoltorio `ok/analysis`. Usa validación y errores propios. |
| GET `/docs`, `/redoc`, `/openapi.json` | Documentación generada por FastAPI. |

`schemas/analysis.py` recorta texto y rechaza mensajes vacíos. El máximo de asunto es 500 caracteres y el de texto 50.000. `PredictionResult` limita clase y puntuaciones. `RiskIndicator` tipa título, detalle y evidencias. Los bloques de OCR, modelo y capas son diccionarios abiertos. Las validaciones Pydantic devuelven 422 con `error.code/message/details`. `PhisLensError` normaliza errores de dominio. Sesión expirada produce 404. Inferencia u OCR indisponibles pueden producir 503. La ruta antigua usa también `HTTPException.detail`.

Texto, correo copiado, SMS y WhatsApp se reciben como el mismo JSON con distinto canal. No hay procesamiento de archivos .eml/.msg, MIME, adjuntos de correo, buzones ni conectores de mensajería. Las capturas pasan primero por OCR y necesitan confirmación para inferir. `multilayer_analysis_service.py` separa asunto/cuerpo por heurísticas, llama al predictor y agrega remitente, URLs y evidencia después de una predicción exitosa. El bloque superior `structured_extraction` queda vacío para texto aunque el endpoint calcula estructura y usa partes de ella dentro de `multilayer`.

## 6. Diagnóstico del frontend

`index.astro` concentra la página, navegación, formularios, revisión OCR, resultado y noticias. `app.ts` implementa pestañas, selector de canal, validación de texto no vacío y de MIME/tamaño en imágenes, arrastre, vista previa, edición de transcripción y reinicio. Usa `fetch` al backend real para las tres rutas de análisis, reputación, estado del modelo y noticias. Muestra estados de carga y errores del contrato con respaldo a `detail`. Un contador descarta respuestas antiguas en análisis. No se identificó validación de esquema de respuesta en el cliente.

| Resultado | API | Interfaz conectada |
| --- | --- | --- |
| Clase y puntuación | `prediction` y metadatos del modelo | Clase binaria, ambos porcentajes, aviso de puntuación no calibrada, identificador, versión y duración. No muestra todo el metadato devuelto ni el input procesado completo. |
| Modalidad de phishing | No hay etiqueta predicha de modalidad | Canal, tipo de documento y categorías de noticias no representan una predicción de modalidad. |
| Remitente, dominio y teléfono | `multilayer.sender` y OCR estructurado | `sender-view.ts` muestra sintaxis, dominio, resultados y registros DNS, señales y advertencias. Para teléfonos, prefijo, región, E.164, validez, tipo y candidatos. |
| URLs | `multilayer.urls` y respuesta independiente de reputación | URL original, dominio, protocolo, ruta, señales, estado, fuente, fecha y limitaciones. El botón con aviso envía las primeras 20. No muestra todos los campos como elegibilidad y tipos de amenaza por separado. |
| Evidencia y recomendaciones | `indicators[].evidence`, `multilayer.evidence`, `recommendations` | Coincidencias de reglas y recomendaciones visibles. No hay vista de evidencia multicapa con origen y confianza por elemento. Algunos campos estructurados se muestran en OCR y en el resultado final. |
| OCR | Transcripción, estado, confianza, regiones, campos y avisos | Texto original y editable, confianza media, resumen y tarjetas. Coordenadas y evidencia completa no tienen vista dedicada. |

La cabecera cambia según el ID del modelo. Las tarjetas del bloque de contenido fijan RF-012, de modo que seleccionar B3 puede producir etiquetas contradictorias. El reporte diferencia representación conectada por lectura del código y ejecución real en navegador.

## 7. Diagnóstico de remitentes e identidad

`multilayer_analysis_service.py::_sender_layer` busca encabezados de correo y evita atribuir direcciones del cuerpo cuando no hay evidencia de remitente. `sender_checks.py::email_checks` verifica una sintaxis admitida, convierte el dominio a IDNA, conserva estado desconocido y emite señales por similitud ≥0,85 con referencias configuradas, IDN y ausencia de ciertos registros. La similitud no identifica una organización ni confirma suplantación. Los nombres de instituciones de la extracción son heurísticos.

Si está habilitado, `dns_checks` consulta Google Public DNS por HTTPS, A, MX, TXT SPF y TXT DMARC, sin redirecciones, con timeout de 2 s por consulta en secuencia. Distingue NXDOMAIN, respuesta sin registros y fallo por comprobación. A no cubre AAAA. La presencia de SPF/DMARC no valida sus políticas ni el mensaje. No se verifican DKIM, alineación, propietario, reputación integral ni cadena de recepción.

Para WhatsApp y SMS se intenta atribuir un número del encabezado o de la extracción OCR. Una lista con varios candidatos mantiene la incertidumbre. `phone_checks` usa phonenumbers para estimar formato, posibilidad, validez según el plan, E.164, prefijo, región y tipo. Sin prefijo internacional explícito no presupone país en esa capa. El auxiliar `backend/ocr_service.py::phone_details` sí usa EC por defecto al enriquecer WhatsApp y ofrece metadatos adicionales. Ninguna ruta verifica al titular ni consulta reputación telefónica.

Se distinguen señales sospechosas, información insuficiente y ausencia de señales en el alcance de la revisión. Identidad y reputación quedan desconocidas o no disponibles, aunque el estado técnico sea `completed`. No hay estado respaldado por prueba de identidad legítima o remitente malicioso confirmado. La coincidencia externa de URL es una evidencia distinta del remitente.

## 8. Diagnóstico de URLs

`structured_extraction_service.py::_urls` extrae evidencia estructurada. `url_reputation_service.py::inspect_text` extrae de asunto y mensaje actuales, incluidos los confirmados tras OCR, con patrón HTTP(S)/www y deduplicación por literal. Conserva `original_url`, agrega esquema HTTPS para consultar formas www, normaliza hostname a minúsculas/IDNA y desglosa protocolo, ruta y dominio. No repara separaciones OCR ni limpia de modo general todo delimitador final. La atribución de subdominio depende de referencias configuradas. La lista cerrada detecta seis acortadores conocidos. Detecta IP, IDN y parecido a referencia como características locales. Excluye de consulta formatos y destinos no admitidos. La extracción estructurada sí genera un candidato normalizado cuando puede corregir espacios OCR. Su `source_text` conserva el literal y el extractor de reputación no consume ese candidato. Ninguno abre ni expande el enlace.

La consulta separada usa Google Safe Browsing Lookup v4, endpoint HTTPS fijo con POST, timeout conexión/lectura 3/5 s, sin redirecciones, caché ni reintentos. Requiere consentimiento explícito y configuración. Envía el enlace completo y devuelve estado, amenazas reportadas, fuente y fecha para respuestas válidas. Distingue `not_queried`, `unavailable`, `error`, `no_threat_found` y `malicious` como reporte del proveedor. Un timeout, 429 o respuesta inválida no cambia la clase de ML. Una coincidencia es evidencia de reputación externa en ese momento. Ausencia de coincidencias y rasgos locales no acreditan legitimidad. VirusTotal figura como alternativa histórica en `docs/REPUTACION_URLS.md`; el servicio actual no lo integra.

## 9. Diagnóstico de OCR

`ocr_workflow_service.py` valida MIME, extensión, bytes, formato real y archivo con Pillow. `backend/ocr_service.py` carga el adaptador por ruta, inicializa un lector EasyOCR en CPU para español e inglés, con OpenCV/PyTorch en el flujo, usa un archivo temporal y lo elimina en `finally`. `ocr-phishing/structured_ocr_extraction.py` usa `readtext` con detalle por región, conserva coordenadas y confianza, ordena y aplica reglas para correo, vista de conversación y lista de chats de WhatsApp. Las categorías heurísticas sirven de contexto.

Si no hay texto legible, responde 422. Un fallo de motor puede resultar en 503. Si hay texto de baja calidad, se entregan advertencias y se permite revisar. La imagen se clasifica sólo tras enviar texto confirmado y asunto al predictor. La sesión queda en memoria 30 minutos, con limpieza oportunista, y expira o se elimina al completar. El canal final se toma del tipo OCR original y se reduce a email, whatsapp o general. Los campos y evidencias anteriores a la edición pueden persistir en el resultado. Los prototipos, casos y métricas OCR de `ocr-phishing/OCR_EVALUATION.md` son históricos.

## 10. Diagnóstico de Machine Learning

| Modelo | Evidencia y papel |
| --- | --- |
| RF-012 features_005 | Predeterminado en `backend/app/ml/model_loader.py`. Usa `experiments/random_forest/extended_campaigns/20261219T134600Z-0df05465/RF-012/features_005/pipeline.joblib`, su `experiment.json` y `experiments/random_forest/consolidation/20261219/freeze_manifest.json`. Run MLflow `0f52d07413b144bab8ccb1765f832ce9`. |
| B3 b3_word_char | Referencia congelada seleccionable con `PHISLENS_MODEL_ID=B3`. Artefacto en `notebooks/modelado-experimental/robustez-generalizacion/modelos/candidate_for_external_validation.joblib`. Lock en `notebooks/modelado-experimental/validacion-externa/candidate/candidate_lock.json`. |
| Otros pipelines | `notebooks/modelado-experimental/artifacts/binary_best_pipeline.joblib` y `types_best_pipeline.joblib` son artefactos anteriores. Las campañas en `experiments/random_forest/` incluyen otras variantes y evaluaciones. No hay ruta de producción hacia el pipeline de tipos. |

FastAPI carga una vez por proceso en su lifespan. El cargador compara hash, metadatos y versiones congeladas de NumPy, pandas, SciPy, scikit-learn y Joblib. Deserializa usando compatibilidad de clases de `experiments/random_forest/original.py`, comprueba clases 0 y 1 y guarda el objeto con un lock. Un error impide el arranque normal y no produce sustitución automática. El servicio no necesita servidor MLflow.

`preprocessing_service.py` importa `validation_lib.preprocessing.prepare_model_frame` desde la carpeta de validación externa. Construye una fila de DataFrame con asunto, mensaje, `ASUNTO {subject}\nMENSAJE {message}` y cinco campos de longitud, URLs, caracteres especiales, urgencia y credenciales. Antes de ello, `_content_parts` conserva asunto para email y reconoce marcadores de cuerpo. Para general, SMS y WhatsApp envía el mensaje completo recortado y asunto vacío. RF-012 emplea normalizador de marcadores, TF-IDF de palabras y caracteres, escalador estructural, SelectKBest de 2.000 y Random Forest. El lock de B3 documenta TF-IDF de palabras 1–2 y caracteres 3–5, selección de 2.000, semilla fijada y 5.631 filas de entrenamiento. El reporte de RF-012 documenta `max_features=0.05`, `min_samples_split=8` y `bootstrap=false` para features_005.

`prediction_service.py` busca la clase positiva por identidad, llama a `predict_proba`, comprueba rango y aplica umbral inclusivo 0,5. Devuelve clase, etiqueta, puntuación phishing y complemento redondeados, avisos, modelo, texto procesado y tiempo. Las explicaciones e indicadores de `explanation_service.py` vienen de reglas de texto. No son atribuciones causales del modelo.

**Evidencia histórica.** `notebooks/modelado-experimental/robustez-generalizacion/reportes/INFORME_TECNICO.md` informa para B3 en validación original precisión 0,9799, recall 0,9789, F1 0,9794 y AP 0,9981. `experiments/random_forest/extended_campaigns/20261219T134600Z-0df05465/RF-012/features_005/report.md` informa en validación 0,983069, 0,982030, 0,982549 y 0,998396 respectivamente, con 16 FP y 17 FN. Son registros internos, no nuevas mediciones. El reporte de B3 documenta dependencia de fuente y marcadores de corpus. El estado del cargador declara validación interna únicamente. `mlflow_logger.py` registra parámetros, métricas y artefactos. `historical_mlflow_audit.json` en la campaña extendida vincula runs históricos con sus parámetros. La disponibilidad de un servidor MLflow activo no se determinó.

## 11. Estado de las pruebas

Se ejecutó esta selección local con el entorno existente, `PYTHONDONTWRITEBYTECODE=1`, caché de pytest desactivada, DNS y Safe Browsing desactivados en el proceso y sin sobreescritura de `PHISLENS_MODEL_ID`. Los casos seleccionados de proveedores usan dobles. El test de noticias sustituye la lectura del servicio. Las imágenes de API seleccionadas son generadas en memoria y las pruebas de OCR usan dobles.

```powershell
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider tests/test_backend_api.py tests/test_backend_analysis.py tests/test_rf012_integration.py tests/test_structured_extraction_service.py tests/test_sender_checks.py tests/test_multilayer_analysis_service.py tests/test_url_reputation_service.py
```

**Resultado: 93 aprobadas, 6 fallidas y 2 advertencias de deprecación en 65,02 s.**

| Fallos | Resultado observado |
| --- | --- |
| Paridad RF-012, dos casos | La API respondió 200. Puntuaciones API/directa de 0,958712/0,958048 y 0,837440/0,760692. El test prepara el asunto y lo envía sin canal explícito. La API usa general y elimina el asunto antes del predictor. Ambos casos siguen por encima del umbral. |
| Reintento OCR, un caso | `test_ocr_confirmation_metadata_and_retry` busca `analyze.analyze_text`, símbolo que ya no exporta ese endpoint. Falla antes de comprobar el reintento. Otra prueba sí confirma la propagación de texto editado con dobles. |
| Extracción, tres casos | El origen textual conserva una coma que el test asume excluida, el dominio conserva `www` contra la expectativa y la extracción de WhatsApp introduce `a. m` como elemento adicional. Los dos primeros muestran semánticas en disputa. El tercero afecta el contenido estructurado. |

Pasaron la carga de RF-012, la carga explícita de B3, el bloqueo por integridad o versiones, la inferencia sin ajuste, la API de texto, la validación de imágenes, los fallos OCR simulados, comprobaciones de identidad y URLs y la respuesta simulada de noticias. `tests/test_model_audit.py`, `test_model_experiments.py`, `test_rf_optimization.py`, `test_rf_extension.py`, `test_robustness_generalization.py`, `test_external_validation_infrastructure.py` y `test_master_dataset.py` cubren investigación y datos. `tests/test_information_extraction.py` y `test_structured_ocr_extraction.py` amplían cobertura fuera de la selección.

`frontend/e2e/analysis.spec.ts`, `sender.spec.ts` y `ui-ux.spec.ts` tienen cobertura de navegador. No se ejecutaron en esta fase porque el flujo normal de arranque llama a noticias y puede escribir el caché o consultar RSS, y OCR puede descargar pesos. `docs/INTEGRACION_RF012.md` informa históricamente 42 pruebas backend y 5 E2E aprobadas, además de un falso positivo en un recordatorio ficticio. Tampoco se ejecutaron OCR real, consultas externas ni evaluación de datasets en esta fase.

## 12. Problemas identificados

| ID y prioridad | Descripción y evidencia | Archivos | Impacto actual | Consecuencia | Propuesta posterior |
| --- | --- | --- | --- | --- | --- |
| P1 Alta | El formulario siempre admite asunto. Fuera de email se descarta en `_content_parts`. Dos pruebas de paridad fallan. | `frontend/src/scripts/app.ts`, `backend/app/services/multilayer_analysis_service.py`, `tests/test_rf012_integration.py` | Dos puntuaciones difieren de la inferencia con asunto. | Cambios de predicción difíciles de explicar. | Fase 1, decidir y probar reglas de enrutamiento por canal conservando el pipeline. |
| P2 Alta | Confirmación conserva estructura y contexto previos, pero vuelve a extraer URLs del texto corregido. | `backend/app/api/v1/endpoints/analyze.py`, `ocr_workflow_service.py`, `multilayer_analysis_service.py` | Remitente, evidencia o canal pueden entrar en conflicto con la revisión. | Decisiones basadas en versiones incompatibles del mismo dato. | Fase 1, versionar original y confirmado, definir precedencia y recalcular campos derivados. |
| P3 Alta | Clase final depende del clasificador. Los módulos usan estados heterogéneos y falta una política de fusión. | `schemas/analysis.py`, `prediction_service.py`, `multilayer_analysis_service.py` | Identidad, reputación y calidad no influyen en el titular de resultado. | El usuario puede extrapolar una predicción de contenido al riesgo global. | Fase 1, definir contrato. Fase posterior, motor con abstención y trazabilidad. |
| P4 Alta | La integración se apoya en validación interna. Se documenta un falso positivo histórico y dependencia de fuente. | `docs/INTEGRACION_RF012.md`, `notebooks/modelado-experimental/robustez-generalizacion/reportes/INFORME_TECNICO.md` | Calidad real sin estimación independiente. | Riesgo de extrapolar resultados del corpus a fuentes nuevas. | Validación independiente por canal y calidad OCR con conjuntos separados, sin ajustar con test. |
| P5 Alta antes de publicar | OCR mantiene sesiones en memoria sin cuota explícita por usuario, y el tamaño comprimido es el límite propio principal. Lectura y consumo no son atómicos. | `backend/app/services/ocr_workflow_service.py`, `backend/app/api/v1/endpoints/analyze.py` | Confirmación depende del proceso y comparte el pool con operaciones costosas. | Fallos en despliegue con varios workers y saturación por concurrencia. | Definir topes de píxeles, sesiones y concurrencia. Revisar expiración, aislamiento y consumo atómico. |
| P6 Alta antes de activar proveedores | Consentimiento de URL existe, DNS es global cuando se activa y las URLs enviadas pueden contener identificadores. `refresh` queda público y puede escribir caché. | `url_reputation_service.py`, `sender_checks.py`, `endpoints/news.py`, `information_extraction/service.py` | DNS agrega hasta cuatro operaciones secuenciales y las noticias pueden disparar salida a red. | Mayor latencia, exposición de datos, consumo de cuota y cambios de estado local desde navegador. | Acordar minimización, control de salida, límites, acceso a refresco y registros. Aislar noticias en pruebas. |
| P7 Media | Dos extractores de URL usan reglas distintas. El auxiliar `_links_layer` ya no se llama. Hay dos criterios para región telefónica. | `structured_extraction_service.py`, `url_reputation_service.py`, `multilayer_analysis_service.py`, `backend/ocr_service.py` | Un enlace o teléfono puede tener representaciones diferentes. | Tarjetas discordantes y normalizaciones difíciles de auditar. | Un contrato canónico con literal, candidato normalizado, procedencia y elegibilidad. Unificar política de prefijos. |
| P8 Media | Contratos abiertos, tarjetas que fijan RF-012 y estado de extracción vacío para texto. Puntuación no calibrada se presenta como porcentaje con aviso. | `schemas/analysis.py`, `frontend/src/scripts/app.ts`, `prediction_service.py` | Etiquetas contradictorias con B3 y campos sin representación común. | Cambios de backend pueden romper o confundir resultados visuales. | Tipar módulos, enlazar identidad real y cubrir el contrato en navegador. |
| P9 Media | Prueba OCR parchea un símbolo antiguo y hay tres desacuerdos en extracción. | `tests/test_rf012_integration.py`, `tests/test_structured_extraction_service.py`, `structured_extraction_service.py` | Reintento incompletamente verificado y suite seleccionada roja. | Menor confianza al migrar contratos. | Acordar semántica primero. Reparar criterios de prueba y cubrir marcas horarias multipartes y expiración. |
| P10 Media | Arranque depende de código de investigación, versiones exactas y deserialización de artefactos. Metadatos y archivo residen en el mismo árbol de confianza. | `model_loader.py`, `preprocessing_service.py`, `experiments/random_forest/original.py`, `requirements.txt` | Entorno pesado y despliegue acoplado a notebooks y experimentos. | Un paquete incompleto impide arrancar. Sustituir artefacto y manifiesto comprometería la frontera de confianza. | Documentar procedencia, verificar distribución de artefactos y diseñar adaptador de inferencia aislado y compatible. |
| P11 Media | Rutas OCR moderna y antigua validan de forma distinta. Límite de texto no conecta a esquemas. No hay archivos de correo ni identidad autenticada. | `backend/main.py`, `core/config.py`, `schemas/analysis.py`, `ocr_workflow_service.py` | Diferencias entre clientes y huecos para correo real. | Mayor costo al ampliar formatos y riesgo de asumir que datos visibles están autenticados. | Inventariar consumidores, deprecar con transición y diseñar adaptación MIME con trazabilidad de encabezados. |

## 13. Funcionalidades reutilizables

| Funcionalidad | Estado en Fase 0 y alcance |
| --- | --- |
| Entrada manual y clasificación binaria | IMPLEMENTADA Y VERIFICADA. API con RF-012 real y entradas ficticias. La paridad con asunto en canal general falla. |
| Selección de RF-012 y B3, integridad y compatibilidad | IMPLEMENTADA Y VERIFICADA. Carga por pruebas y simulación de error. Modelo efectivo de un despliegue que opere fuera de esta prueba, NO SE PUDO DETERMINAR. |
| Captura, validación y confirmación corregida | IMPLEMENTADA Y VERIFICADA para contratos con dobles y formatos. Motor OCR real español/inglés, IMPLEMENTADA, NO VERIFICADA en esta fase. |
| Flujo visual Astro y tarjetas | IMPLEMENTADA, NO VERIFICADA en navegador durante Fase 0. Las peticiones y renderizado se trazaron en `app.ts` y `sender-view.ts`. |
| Sintaxis, prefijo y señales de identidad | IMPLEMENTADA Y VERIFICADA por pruebas locales. DNS conectado y verificado con dobles. DNS real, IMPLEMENTADA, NO VERIFICADA. |
| URLs locales y consulta con consentimiento | IMPLEMENTADA Y VERIFICADA con casos locales y dobles de proveedor. Reputación externa real, IMPLEMENTADA, NO VERIFICADA. |
| Noticias | Contrato de HTTP IMPLEMENTADA Y VERIFICADA con servicio simulado. Feeds reales y caché durante navegación, IMPLEMENTADA, NO VERIFICADA. |

## 14. Funcionalidades que necesitan mejoras

| Funcionalidad | Estado y brecha |
| --- | --- |
| Normalización de correo, SMS y WhatsApp pegados | IMPLEMENTACIÓN PARCIAL. Canales declarados y reglas de extracción. No hay contrato común de procedencia. |
| OCR estructurado revisado | IMPLEMENTACIÓN PARCIAL. Correcciones llegan a RF-012 y URLs. Parte de la evidencia mantiene la versión original. |
| Evidencias en pantalla | IMPLEMENTACIÓN PARCIAL. Se muestran coincidencias de reglas y datos seleccionados. Falta vincular evidencia a origen, confianza y versión. |
| Calidad y disponibilidad | IMPLEMENTACIÓN PARCIAL. Hay `null`, listas vacías, `unavailable_fields`, avisos y estados de cada servicio. No hay contrato por campo para los cinco estados requeridos. |
| Resiliencia y separación de módulos | IMPLEMENTACIÓN PARCIAL. Existe orquestación y se manejan errores externos previstos. La predicción exitosa es condición para entregar todas las capas. |

## 15. Funcionalidades que deben desarrollarse

| Funcionalidad | Estado |
| --- | --- |
| Ingestión .eml/.msg, MIME, adjuntos y conectores externos de correo o mensajería | NO IMPLEMENTADA. |
| Clasificación activa de modalidad de phishing | NO IMPLEMENTADA. Existe un artefacto experimental de tipos que el backend no consume. |
| Identidad autenticada del mensaje, reputación independiente de remitente/dominio/teléfono y legitimidad verificada | NO IMPLEMENTADA. DNS y validación de formato cubren comprobaciones técnicas. |
| Decisión global con política explícita de evidencia y abstención | NO IMPLEMENTADA. |
| Despliegue con configuración real de DNS, cuenta/cuota de Safe Browsing o MLflow activo | NO SE PUDO DETERMINAR. Esta fase inspeccionó la implementación y ensayó escenarios controlados. |

## 16. Arquitectura propuesta y su justificación

La separación es viable. Los módulos actuales aportan adaptadores y comprobaciones, mientras la compatibilidad de los contratos y el origen de cada evidencia requieren acordarse antes de usar las capas para decisiones.

| Decisión propuesta | Problema y evidencia | Alternativas | Selección e impacto esperado | Riesgos | Fase |
| --- | --- | --- | --- | --- | --- |
| A. Normalización y extracción común | `analyze.py` combina texto vigente con campos previos de OCR. | Adaptadores por canal bajo contrato común, o ampliar el diccionario actual en cada endpoint. | Adaptadores con evidencia literal, valor normalizado y procedencia. Permiten probar qué versión alimenta a cada consumidor. | Perder orden, contexto o compatibilidad con clientes. | 1, primero las entradas actuales. |
| B. Identidad y remitente independiente | `sender_checks.py` ya verifica formato y DNS, mientras OCR y teléfono difieren en su región por defecto. | Reglas locales separadas de proveedores, o proveedor externo como dependencia central. | Reusar reglas locales y aislar verificadores externos detrás de su contrato. Conservar estados desconocidos y atribución. | Datos personales, latencia, atribución heurística y planes de numeración cambiantes. | Posterior a 1. |
| C. Adaptador de contenido congelado | `model_loader.py` prueba carga de dos candidatos. La diferencia de puntuación observada está antes de inferencia. | Mantener un adaptador compatible o sustituir/reentrenar. | Mantener RF-012 como candidato integrado y B3 como referencia, preservar artefactos y contrato de características. | Deriva involuntaria de entradas y falsa confianza en métricas internas. | Fase 1 para contrato. Evaluación independiente posterior. |
| D. Evidencia y reputación de URLs independientes | Dos extractores y un endpoint optativo ya conectado. | Consolidar extracción y conservar consulta separada, o automatizar consulta dentro de toda predicción. | Conservar literal y candidato de consulta, extraer desde la revisión vigente y aislar autorización y proveedor. | Diferencias de cobertura, cuota, privacidad y límites de proveedor. | Contrato en 1. Consolidación posterior. |
| E. Calidad y disponibilidad por campo | `null`, listas vacías y `unavailable_fields` no distinguen causa. | Campo con estado y procedencia, o mantener valores vacíos y avisos libres. | Contrato tipado con estado, motivo y evidencia. Permite mostrar y probar por qué falta un dato. | Migración de UI y ambigüedad al traducir estados antiguos. | 1. |
| F. Motor de decisión explícito | La clasificación actual usa solamente el score de contenido y el panel de reputación se actualiza por separado. | Reglas auditables con abstención, o fusión aprendida tras conseguir datos apropiados. | Empezar con política versionada de reglas, con explicación y posibilidad de abstención. Los resultados individuales siguen observables. | Reglas rígidas, señales correlacionadas y sobreponderación de coincidencias. | Posterior a contratos y validación independiente. |

| Estado requerido | Representación actual y brecha |
| --- | --- |
| `available` | Hay valores no nulos y algunos estados `completed`. Este último puede significar que la comprobación técnica terminó aunque la identidad siga desconocida. |
| `not_provided` | Con frecuencia aparece como vacío, `null` o `unavailable_fields`, sin causa uniforme. |
| `not_applicable` | Existe en OCR de texto, identidad general y algunas capas. No se aplica uniformemente por campo. |
| `not_visible` | La ausencia por recorte o falta de visibilidad se deduce de contexto y avisos. Carece de estado común. |
| `extraction_failed` | OCR tiene errores HTTP globales y advertencias. Falta estado por campo y se debe distinguir de fallo de verificación externa. |

## 17. Riesgos y dependencias externas

- **OCR.** Preparar pesos de español e inglés y confirmar disponibilidad para ejecución sin red. Presupuestar memoria y concurrencia CPU, y revisar el ciclo de vida de archivos y sesiones.
- **Google Public DNS.** Valorar su activación sólo tras acordar qué dominios pueden salir del proceso, latencia y semántica de resultados. Consultar registros no autentica mensajes.
- **Google Safe Browsing.** Antes de una prueba real, preparar proyecto, habilitación, clave en configuración, límites aplicables y un conjunto de URLs expresamente autorizado. Verificar los términos y la cuota vigentes en esa fase. El código actual usa Lookup v4 y envía URLs completas.
- **Feeds RSS/Atom.** `information_extraction/config.py` configura CISA, NCSC UK, FTC, Microsoft, INCIBE, ESET y Kaspersky. `service.py` utiliza caché y recuperación parcial ante fuentes fallidas. Preparar red y caché aislado al hacer E2E. La interfaz puede solicitar imágenes remotas de las noticias.
- **MLflow y distribución ML.** Conservar registros, versiones y procedencia. Un servidor de seguimiento sólo sería necesario para trabajo experimental que lo requiera. El riesgo del producto es arrancar con un entorno o artefactos incompatibles.
- **Datos para validación.** Preparar fuentes independientes y etiquetas verificadas para distinguir capacidad funcional, exactitud por canal y deterioro por OCR. El conjunto de prueba histórico permanece reservado.

## 18. Recomendaciones para la Fase 1

Comenzar con el contrato de normalización, procedencia y disponibilidad para texto e imagen. Definir un ejemplo representativo de cada canal y una matriz de campos con los cinco estados. Acordar cuál es el asunto efectivo, cuándo la revisión OCR invalida una extracción anterior y cuál es el dato que usa cada capa. Mantener el predictor congelado detrás de su entrada actual.

A continuación, estabilizar la suite funcional. Ajustar cobertura de paridad al contrato acordado y proteger con casos explícitos los cambios de asunto, correcciones de remitente y enlace, URLs con delimitadores, marcas horarias, expiración y reintento. Preparar un E2E aislado de noticias y proveedores antes de ampliar formatos.

## 19. Criterios de aceptación para iniciar la siguiente fase

- El usuario revisa y aprueba el diagnóstico y el alcance de Fase 1.
- Se acuerda la lista de entradas iniciales, el tratamiento de asunto y la precedencia de evidencia confirmada.
- Se acuerda que la Fase 1 tendrá contratos y pruebas sin ajustar B3 o RF-012, y que los fallos de esta auditoría serán una referencia reproducible de partida.
- Se identifican consumidores de rutas antiguas y se acuerda la estrategia de compatibilidad.
- Quedan acordados los límites de uso de red y datos de prueba si se amplía la verificación.

| Criterio de Fase 0 | Resultado |
| --- | --- |
| 1. Backend inspeccionado | Cumplido, secciones 3–5. |
| 2. Frontend inspeccionado | Cumplido, sección 6. |
| 3. Integración documentada | Cumplido, secciones 3, 5, 6 y 11. |
| 4. Estado real del modelo identificado | Cumplido para configuración del repositorio, carga e inferencia local, secciones 10–11. |
| 5. Identidad, URLs y OCR auditados | Cumplido, secciones 7–9 y 11. Límites de verificación indicados. |
| 6. Dependencias externas identificadas | Cumplido, secciones 4 y 17. |
| 7. Problemas documentados con evidencia | Cumplido, sección 12. |
| 8. Arquitectura multicapa evaluada | Cumplido, secciones 13–16. |
| 9. Dos Markdown creados | Cumplido, este informe y el [README](../README.md). |
| 10. Recomendación para Fase 1 | Cumplido, sección 18. Fase 1 queda pendiente de aprobación. |
