# Extracción estructurada del OCR

El OCR existente ya producía regiones con texto, coordenadas y confianza. Se añadió `backend/app/services/structured_extraction_service.py` para organizar esa salida sin modificar el texto original.

## Flujo

```text
imagen -> validación -> EasyOCR -> clasificación específica -> contrato común
       -> revisión en frontend -> RF-012 recibe texto confirmado
```

El servicio usa reglas locales y expresiones regulares. Identifica tipo de contenido, remitente, destinatario, asunto, fechas, horas, teléfonos, correos, URLs, instituciones, códigos, referencias, montos, acciones, advertencias, adjuntos y campos no disponibles.

La respuesta de `POST /api/v1/analyze/image` incluye `extracted_text`, `normalized_text`, `ocr`, `structured_data`, `document_type`, `warnings` y `analysis_id`. Los valores no identificados quedan en `null`, listas vacías o `unavailable_fields`.

Una dirección de correo dentro de un texto no convierte por sí sola el contenido en email. La clasificación usa encabezados o marcadores de interfaz; el texto corto sin esos marcadores se trata como SMS.

La extracción y la inferencia son procesos separados. El usuario revisa la transcripción y confirma el texto; sólo entonces se ejecuta RF-012. La respuesta final conserva la extracción junto con la predicción.

## Trazabilidad y limitaciones

Cada enlace conserva `original_url`, dominio, método y confianza OCR disponible. `normalized_text` sólo normaliza espacios y Unicode; el OCR original sigue siendo la evidencia. La extracción es heurística y depende de la calidad, orden y recorte de la imagen. Un nombre visible no demuestra identidad SMTP.
