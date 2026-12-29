# Fase 1A. Compatibilidad y migración v1

## Decisión B. Selección del contrato

| Alternativa | Claridad y compatibilidad | Complejidad y mantenimiento |
| --- | --- | --- |
| Query `?contract=normalized-v1` | Petición explícita y fácil de inspeccionar, incluso al subir multipart. Un backend anterior puede ignorarla; el cliente debe exigir el marcador de respuesta y el esquema. | Reutiliza las rutas modernas y no exige una cabecera nueva en CORS. Rama de transporte explícita, con pruebas de ambas representaciones. Recomendada para Fase 1B. |
| Cabecera de negociación | `Accept` permite expresar formatos HTTP y aparece entre las cabeceras que ya admite CORS. Un servidor anterior también podría ignorarla. Una cabecera propia exigiría revisar CORS. | Requiere definir tipos de medios, respuesta negociada y `Vary` donde haya caché. Menos visible en pruebas manuales de multipart. |
| API independiente | Ruta nueva expresa contrato y un servidor anterior fallaría de forma visible. Facilita retiro futuro por versión. | Amplía rutas, documentación y despliegue para tres operaciones con la misma semántica de análisis. Puede evaluarse cuando haya motivo para separar clientes externos. |

El selector optativo se recomienda para `/api/v1/analyze/text`, `/api/v1/analyze/image` y `/api/v1/analyze/image/confirm`. Sin selector se usa v1. Un selector desconocido responde 422. La sesión queda ligada al modo desde la creación. Un cruce de modos que el servidor pueda identificar y autorizar responde 409. Una sesión desconocida o vencida responde 404. Se recomienda `Cache-Control: no-store` para las respuestas canónicas.

El éxito canónico tiene `contract: "normalized-v1"`, `schema_version: "1.0"` y `kind: draft/snapshot`. El resultado publicado reúne snapshot tipado y un bloque de resultados con predicción, datos del modelo, indicadores y recomendaciones, sin copiar evidencia de v1. La respuesta 202 tiene el mismo marcador y versión con `kind: "confirmation_pending"` y demora de reenvío. El cliente valida en ejecución marcador, versión, clase de respuesta y forma mínima de lo que consume antes de actualizar pantalla. Una respuesta 200 con forma v1, marcador incorrecto o versión desconocida se trata como incompatibilidad. Los errores siguientes conservan `error.code/message` o el formato heredado de su ruta. Una respuesta ambigua jamás activa un reenvío automático con otro modo.

## Superficies y adaptación

| Superficie | Evidencia y contrato a preservar en v1 | Proyección o adaptación recomendada |
| --- | --- | --- |
| POST `/api/v1/analyze/text` | `TextAnalysisRequest` usa `message/source_type/subject`; lo llama `app.ts`. `AnalysisResponse` conserva ID, estado, tipo, canal, modelo, OCR, estructura, capas, avisos, tiempos, textos, predicción, indicadores, explicación y recomendaciones con sus tipos actuales. | En canónico, recibir canal y cuerpo, más asunto sólo para email. Omitido fuera de email → `not_applicable`; aceptar blanco de clientes de transición como omisión de transporte; valor no blanco → 422 `subject_not_applicable` antes de cualquier analizador. |
| POST `/api/v1/analyze/image` | `OcrResponse` conserva ID, estado, nombre, texto extraído y normalizado, asunto sugerido, tipo detectado, OCR, estructura, avisos, privacidad y tiempo. Mantiene PNG/JPEG/WEBP y multipart. | Canónico entrega borrador y sesión. Para reintentar la misma captura acepta, junto al archivo, análisis, sesión previa y versión esperada. Los tres son obligatorios juntos. Para otra captura se omiten y se inicia un análisis nuevo. |
| POST `/api/v1/analyze/image/confirm` | `ImageConfirmationRequest` usa ID, texto y asunto. `confirm_image_endpoint` usa tipo OCR previo. Preservar tipos de respuesta, `AnalysisResponse` y 404 legacy después de consumir sesión. | Canónico requiere análisis, sesión, canal confirmado, clave de confirmación, versión esperada y texto confirmado. Asunto conforme al canal confirmado. Una corrección de un snapshot usa la misma sesión activa y una clave nueva. |
| POST `/api/v1/analyze/urls` | `UrlLookupRequest` y `lookup_urls` usan literales y consentimiento, devuelven estado e ítems. | Ruta y contrato intactos. La UI captura contexto de análisis/versión/observación por lote y aplica resultados sólo a sus literales vigentes. |
| POST `/api/v1/analyze-image` | Alias en `backend/main.py::legacy_analyze_image`; `tests/test_backend_api.py` lo cubre. Respuesta `ok/analysis`, errores `detail`. No lo usa Astro. | Intacto, sólo extracción. |
| GET `/health`, `/api/v1/health`, `/api/v1/model/status`, `/api/v1/cyber-news` | Alias y servicios en `app/main.py` y `endpoints/`. Usados por pruebas, frontend o documentación. `information_extraction/api.py` tiene su propia salud. | Intactos. No usar salud o disponibilidad del modelo como prueba de soporte canónico. |

### Tratamiento del asunto en la transición

La forma v1 se preserva. Se recomienda una **corrección de comportamiento delimitada**, que necesita aprobación: aceptar la solicitud v1 de un cliente antiguo aunque envíe un asunto separado no aplicable, excluir ese valor de todos los analizadores y emitir un aviso sin incluir el dato privado. Esto corta el recorrido actual del asunto crudo hacia URLs. En un correo manual v1 sigue admitiéndose el asunto. En la confirmación OCR v1 no existe un mecanismo para confirmar explícitamente el canal email; el tipo detectado puede continuar orientando el análisis legado, pero un asunto separado o candidato OCR no se promociona al asunto efectivo. Mostrar aviso si se recibió un valor separado y dirigir la edición de asunto al flujo canónico. El análisis del texto confirmado conserva su alcance, incluida cualquier línea de encabezado que forme parte de la transcripción. El cambio puede afectar señales de URL v1 y puntuación de imágenes de correo que antes usaban un asunto sin confirmación explícita del canal. La sugerencia en la respuesta de extracción v1 permanece informativa, con el tipo string heredado, y no habilita un editor en el frontend migrado.

Los clientes pueden seguir enviando blanco en v1 por compatibilidad de transporte. El contrato canónico nunca devuelve un string vacío como representación de ausencia. El único blanco que consume el modelo se construye en el adaptador privado. El fallback de encabezado en email canónico se limita a omisión; un borrado deliberado lo bloquea.

### Una sola ruta de análisis

Usar adaptadores de entrada por representación para resolver canal, texto y asunto efectivo antes de ejecutar el núcleo. Extraer identidad y una colección de observaciones URL desde la versión vigente. Reutilizar comprobaciones locales de `sender_checks.py` e `inspect_url` sobre entradas ya atribuidas y validadas. Conservar para v1 un proyector de claves y tipos, no una segunda implementación de inferencia. Mantener las diferencias heredadas inevitables (consumo de sesión, envoltorios y formas de respuesta) en el límite de transporte. Canonicalizar literales con un solo extractor de observaciones por flujo canónico y reutilizar la inspección de elegibilidad. No enviar automáticamente a proveedores candidatos reparados por OCR. Si se usan resultados DNS actuales, ligarlos a la versión y dominio en esa misma operación.

`prepare_input(subject, message)` y `predict_proba` se reutilizan una vez por publicación. Comparar las ocho columnas, sus tipos y valores, marcadores, clase ordenada por `classes_` y puntuación positiva sin redondear, además del redondeo de API. Comparar sobre entradas efectivas idénticas, incluidos el canal general sin asunto y email con asunto, para RF-012 `features_005` predeterminado y B3 `b3_word_char` seleccionable. No se alteran parámetros, modelos, preprocesamiento ni umbral.

### Orden de migración y aprobación

1. Publicar primero el backend optativo y mantener v1 como modo por defecto. Documentar ejemplos y el único cambio de comportamiento v1 propuesto para asunto.
2. Habilitar el modo canónico mediante selección del despliegue del frontend. Migrar juntos carga, confirmación y corrección OCR para evitar sesiones cruzadas. Migrar representación de identidad y disponibilidad, y mantener predicción, explicaciones y recomendaciones.
3. Cuando el backend no devuelva el marcador o forma esperados, mostrar un error de compatibilidad. Ofrecer modo legado solamente como elección explícita antes de un análisis nuevo, con aviso de capacidades y sin editor OCR de asunto. No mezclar un borrador canónico con una confirmación v1.
4. Inventariar consumidores externos antes de cambiar defaults o retirar rutas. Sólo se ubicaron usos versionados de los aliases en pruebas y documentación; el uso fuera del repositorio permanece desconocido. Revisar métricas sin payload sobre uso de modo, errores y conflictos antes de retirar compatibilidad.

La coexistencia añade mantenimiento y requiere fijar contratos por modo. El plan cubre C01–C09, A05, O04 y M01–M04. La activación y el ajuste deliberado de v1 quedan pendientes de aprobación.
