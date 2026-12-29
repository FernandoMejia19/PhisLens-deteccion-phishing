# Estado consolidado de PhisLens tras el piloto 1B.3

La Etapa 1B.3 está aprobada para el piloto optativo. La observación de atribución de remitente en el caso **pilot-whatsapp** permanece abierta. El respaldo Git consolida el trabajo acumulado sobre la referencia fa12003. Los archivos compartidos entre contrato y persistencia se agrupan según su responsabilidad, ya que el árbol local carecía de commits por subetapa.

## Arquitectura y alcance verificado

| Componente | Estado | Evidencia del repositorio |
| --- | --- | --- |
| FastAPI y Astro/TypeScript | Implementados y verificados en un host. Las rutas de texto, imagen y confirmación mantienen v1 como predeterminado; el contrato canónico se selecciona explícitamente con ?contract=normalized-v1. V1 admite campos multipart adicionales sin activar reintentos canónicos. | [API](../../backend/app/api/v1/endpoints/analyze.py), [selector](../../frontend/src/pages/index.astro), [adaptadores](../../frontend/src/scripts/analysis-api.ts) |
| Normalización y OCR | EasyOCR en español e inglés produce un borrador. Se confirman canal y texto; el asunto es exclusivo de email. La corrección genera un snapshot con identidad y URLs recalculadas desde la versión confirmada. Se conservan estados de disponibilidad y referencias de procedencia. | [Esquema](../../backend/app/schemas/normalized.py), [normalización](../../backend/app/services/normalization_service.py), [flujo](../../backend/app/services/ocr_workflow_service.py) |
| Persistencia y recuperación | SQLite de aplicación independiente de MLflow guarda intentos, reservas, operaciones y snapshots canónicos. La versión esperada y el token de reserva se verifican antes de publicar atómicamente. Cada sesión vence a los 30 minutos y el replay de la misma clave y contenido dura hasta 10 minutos dentro del TTL. V1 usa sesiones en memoria. La corrupción lógica devuelve un error controlado distinto del almacenamiento temporalmente indisponible. El navegador permite el replay explícito de una confirmación. | [Almacén](../../backend/app/services/ocr_store.py), [recuperación](../../frontend/src/scripts/ocr-recovery.ts), [retención](fase-01-contrato-normalizacion/persistencia-ocr-1b2.md) |
| Identidad y URLs | La atribución distingue el remitente de contactos citados. Se inspeccionan datos de correo, dominio, teléfono y URLs. Los metadatos telefónicos describen el plan de numeración. DNS y Safe Browsing son opcionales y quedaron desactivados en las ejecuciones de navegador. La consulta de URLs exige consentimiento. La autenticidad, la titularidad y la cobertura de proveedores no se comprobaron en el piloto. | [Identidad](../../backend/app/services/sender_checks.py), [URLs](../../backend/app/services/url_reputation_service.py) |
| Presentación y decisión | Se muestran clase, puntuación textual, recomendaciones, evidencias, disponibilidad y fuentes. La decisión principal sigue siendo la clasificación del modelo textual. Falta combinar capas con reglas verificadas, gestionar evidencia insuficiente y evaluar la explicación con usuarios. | [Agregación](../../backend/app/services/multilayer_analysis_service.py), [resultados](../../frontend/src/scripts/result-view.ts) |

Las pruebas de concurrencia cubren un archivo local de SQLite. Quedan por verificar las condiciones de un despliegue remoto, el aislamiento entre usuarios, la configuración efectiva de permisos y el comportamiento con proveedores habilitados. La persistencia tiene retención corta y no constituye un historial de usuario.

## Pruebas y observaciones

Resultados de ejecuciones anteriores. Esta consolidación recalcula hashes y verifica el contenido de Git, sin volver a ejecutar las suites.

| Ejecución | Resultado registrado |
| --- | --- |
| Backend completo en 1B.2-R, pytest -q --disable-warnings -p no:cacheprovider tests | 221 aprobadas, 4 fallidas |
| Ocho archivos de auditoría en 1B.2-R | 132 aprobadas, 3 fallidas |
| Persistencia y normalización en 1B.3 | 55 aprobadas. Incluye paridad con ambos Joblib reales y una prueba con EasyOCR real. La concurrencia usa SQLite temporal y dobles para controlar tiempos de inferencia. |
| Astro y TypeScript en 1B.3 | 17 archivos revisados, sin errores, advertencias ni sugerencias. Compilación aprobada. |
| Playwright en 1B.3 | 25 aprobadas y 1 fallida. Se probaron ambos contratos en Chromium con FastAPI, EasyOCR y SQLite temporal. |

Los tres fallos de extracción se reprodujeron en la referencia fa12003. El cuarto fallo es una discrepancia de manifiesto que ya existía en esa referencia.

- [Puntuación al final de URL](../../tests/test_structured_extraction_service.py#L26). La coma se conserva en la evidencia literal, pero el extractor la quita de original_url.
- [Prefijo www](../../tests/test_structured_extraction_service.py#L38). El extractor lo conserva y la expectativa de prueba lo omite.
- [Hora de WhatsApp](../../tests/test_structured_extraction_service.py#L84). La expresión para a. m. con espacios deja un mensaje adicional.
- [Manifiesto externo](../../tests/test_external_validation_infrastructure.py#L356). La entrada del README tiene un tamaño desactualizado.
- [pilot-whatsapp](../../frontend/e2e/sender.spec.ts#L34). Se esperaba «Ecuador» y la respuesta v1 dejó el país indeterminado. Comparar esa misma respuesta en los dos renderizadores produjo el mismo resultado. Falta contrastar la atribución con evidencia de la captura y reproducir el recorrido OCR completo en la referencia. Este caso y dos de correo dependen de capturas privadas locales. En una copia pública que carece de esas capturas no se puede reproducir el resultado 25/1 con el mismo conjunto de entradas.

## Integridad experimental y evidencia de tesis

RF-012 features_005 es el modelo predeterminado y B3 b3_word_char se puede seleccionar al arrancar el backend. Los SHA-256 recalculados coinciden con el [manifiesto congelado](../../experiments/random_forest/consolidation/20261219/freeze_manifest.json) y el [bloqueo de B3](../../notebooks/modelado-experimental/validacion-externa/candidate/candidate_lock.json).

| Artefacto | SHA-256 |
| --- | --- |
| RF-012 features_005 | f28b2be17ae2dcb3f162dddcc99e4d1bbabe41a19cfa2e2f05606e7029bf2ba3 |
| B3 b3_word_char | 7a78487a2ee1e495096001bd8f810e900815b45c6df32defd991f99377545a99 |

La [prueba de paridad](../../tests/test_normalized_analysis.py#L320) previa comparó las ocho características, sus tipos y valores y las puntuaciones sin redondear con tolerancia absoluta de 1e-12. El umbral congelado es 0.5. El piloto demuestra funcionamiento e integración. Los resultados experimentales internos y las capturas funcionales no constituyen validación externa.

## Siguiente etapa propuesta, pendiente de autorización

Preparar y auditar el corpus externo antes de ejecutar una evaluación pareada. El [protocolo y esquema existentes](../../notebooks/modelado-experimental/validacion-externa/README.md) ya ofrecen el punto de partida. El estado registrado sigue pendiente por falta de un corpus independiente y verificado.

1. Registrar procedencia, fecha, permiso de uso y condiciones de redistribución por fuente. Mantener capturas y material de identificación en almacenamiento privado y publicar solo metadatos y resultados autorizados.
2. Definir etiquetas, unidad de análisis y reglas de adjudicación antes de inferir. Usar dos revisores independientes, registrar desacuerdos y separar los casos ambiguos de los elegibles. Las predicciones de los candidatos quedan fuera del etiquetado.
3. Inventariar cobertura por canal, clase y formato de entrada. Incluir casos legítimos y de phishing. Para OCR, preservar el vínculo entre captura, transcripción de referencia, texto bruto y texto corregido. Documentar estratos insuficientes y sesgos de selección.
4. Auditar duplicados exactos y cercanos, campañas o plantillas relacionadas y solapamientos con los datos de desarrollo. Documentar métodos, límites y adjudicaciones. Versionar y congelar el conjunto elegible, su esquema y sus hashes.
5. Aceptar el corpus solo cuando queden acreditados permisos, independencia, etiquetas adjudicadas, trazabilidad y cobertura suficiente para las comparaciones definidas. Fijar por adelantado las métricas, intervalos, comparaciones por estrato y reglas de inclusión. Reservar material independiente para evaluar una futura política multicapa.
6. Tras una autorización posterior, ejecutar [la comparación pareada](../../notebooks/modelado-experimental/validacion-externa/evaluate_external_pair.py) con ambos candidatos congelados sobre las mismas filas y reportar precisión, exhaustividad, F1, precisión promedio y errores por estrato. Medir el efecto del OCR donde exista una referencia humana. Esta propuesta no contempla entrenamiento ni ajuste de umbrales.

La preparación del corpus tiene prioridad porque de ella dependen la medición de generalización, la cuantificación del efecto del OCR y una comparación defendible entre el clasificador textual y un futuro motor multicapa.

## Respaldo local y publicaciones futuras

Las capturas y las salidas que pueden contener texto OCR permanecen locales. También se excluye del respaldo la modificación del caché de noticias que ya existía al comenzar. Es un archivo versionado, por lo que su modificación local puede seguir visible en git status. La publicación del piloto utiliza una rama de respaldo para preservar main.

Cada etapa aprobada debe limitarse al alcance autorizado, ejecutar las pruebas correspondientes, revisar su impacto, guardar los cambios en commits descriptivos y verificar Git. El cierre debe enumerar los hashes y los archivos incluidos. La publicación requiere comprobar el destino y preservar el historial remoto y los datos privados.
