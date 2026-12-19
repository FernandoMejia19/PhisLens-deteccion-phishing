# Preparación de validación externa pareada B3–RF-012

**Estado verificado el 19 de diciembre de 2026:** `pending`. El archivo `notebooks/modelado-experimental/validacion-externa/resultados/STATUS.json` indica `external_validation_completed=false` y ninguna métrica calculada. La nueva prueba del evaluador pareado con la plantilla vacía devolvió `pending`, `models_loaded=false`. No se ha completado validación externa.

## Estado de EXT-001 a EXT-005

| Registro | Modalidad | Evidencia | OCR local | Transcripción humana | Etiqueta verificada |
| --- | --- | --- | --- | --- | --- |
| EXT-001 | email | captura PNG | success | pendiente | pendiente |
| EXT-002 | email | captura PNG | success | pendiente | pendiente |
| EXT-003 | WhatsApp | captura PNG | success | pendiente | pendiente |
| EXT-004 | email | captura JPEG | success | pendiente | pendiente |
| EXT-005 | email | captura JPEG | success | pendiente | pendiente |

El manifiesto del piloto marca los cinco como `pending`. Comprobé ahora que los cinco archivos originales existen y sus SHA-256 coinciden con el manifiesto. El CSV OCR tiene cinco estados `pending` y cinco referencias humanas vacías; la plantilla de revisión humana tiene cinco estados `pending` y cinco transcripciones vacías. La extracción EasyOCR local de diciembre produjo texto OCR en cinco casos, pero su confianza interna **no verifica** la transcripción. No se completaron etiquetas ni transcripciones en esta tarea. La descripción visual de un mensaje no autoriza etiquetarlo como phishing.

## Protocolo antes de inferencia

1. Conservar capturas originales y comprobar sus SHA-256 contra `manifest_piloto.csv`. Guardar transcripciones, OCR y referencias de evidencia en almacenamiento privado; no publicar contenido sensible.
2. Seguir `revision-humana/PROTOCOLO_REVISION_HUMANA.md`: cada revisor transcribe desde la imagen sin consultar antes el OCR; la revisión de transcripción es distinta de la de etiqueta. Marcar regiones ilegibles; no completarlas por contexto.
3. Verificar la etiqueta con evidencia independiente del modelo. Registrar método, tipo y referencia de evidencia, identificador y fecha del revisor. Si hay desacuerdo, usar `ambiguous`; `pending`, `ambiguous` y `rejected` mantienen etiqueta vacía y quedan fuera de métricas.
4. Preparar el CSV con el esquema externo. Usar `reference_transcription` para la referencia humana y `text_ocr` para la salida del motor; no insertar etiquetas, fuente o IDs dentro del texto que recibe el modelo. Confirmar ambas clases y varias fuentes independientes.
5. Ejecutar la auditoría sin modelos: esquema, elegibilidad, integridad de capturas, hashes, duplicados exactos y relacionados internos y coincidencias con el dataset maestro. Revisar manualmente la procedencia y posibles paráfrasis: los hashes no las detectan siempre.
6. Fijar **antes** de mirar predicciones el corpus, exclusiones, umbral 0.5 para ambos modelos, métricas y tamaño mínimo. El ejecutor preparado exige por defecto 50 registros verificados por clase y dos fuentes. Es un mínimo operativo descriptivo, **no un cálculo de potencia** ni prueba de independencia; una inferencia confirmatoria requiere un diseño muestral y potencia preespecificados.
7. Solo si la auditoría da `passed` y el corpus alcanza el mínimo, cargar los artefactos congelados, evaluar exactamente los mismos registros, registrar probabilidades y predicciones, matrices `[[TN,FP],[FN,TP]]`, FP/FN, Precision/Recall/F1 y transiciones de errores. Separar resultados por fuente, canal, longitud y procedencia con sus denominadores.
8. Documentar incertidumbre pareada y límites de representatividad. No reentrenar, cambiar umbrales ni incorporar mensajes externos a train/validation. Si se desea optimizar tras esta evaluación, reservar **otro** conjunto externo independiente.

## Herramientas ya disponibles

- `notebooks/modelado-experimental/validacion-externa/audit_external.py`: auditoría sin modelo.
- `.../validation_lib/schema.py` y `audit.py`: estados de revisión, integridad y duplicados.
- `.../evaluate_external.py`: evaluación congelada de B3.
- `.../evaluate_external_pair.py`: orquestación pareada preparada en esta tarea. Comprueba primero la auditoría y mínimos; si faltan registros sale con `pending` o `insufficient` sin cargar modelos. Verifica el SHA-256 de RF-012, reutiliza B3, mantiene el mismo umbral y produce `predicciones_pareadas.csv`, dos matrices, `metricas_pareadas.json`, reporte y `STATUS.json`. Su salida predeterminada está excluida de Git. No registra texto externo en MLflow.

## Comandos futuros, solo tras la revisión humana

Desde la raíz del proyecto, con un CSV **real** conforme al esquema y evidencia privada:

```powershell
.\.venv\Scripts\python.exe notebooks\modelado-experimental\validacion-externa\audit_external.py `
  --input C:\ruta_privada\corpus_externo_verificado.csv `
  --output C:\ruta_privada\auditoria `
  --evidence-root C:\ruta_privada\capturas

.\.venv\Scripts\python.exe notebooks\modelado-experimental\validacion-externa\evaluate_external_pair.py `
  --input C:\ruta_privada\corpus_externo_verificado.csv `
  --output C:\ruta_privada\comparacion_b3_rf012 `
  --evidence-root C:\ruta_privada\capturas `
  --min-per-class 50 --min-sources 2
```

El `STATUS.json` pareado es la fuente de verdad. Una salida `pending`, `blocked`, `review_required` o `insufficient` **no** constituye validación externa. Incluso `complete` acredita ejecución conforme al protocolo operativo, no por sí solo generalización a toda la población de mensajes.
