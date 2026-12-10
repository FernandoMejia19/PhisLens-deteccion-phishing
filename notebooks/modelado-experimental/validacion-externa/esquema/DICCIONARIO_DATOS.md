# Esquema del corpus externo

Cada fila representa un mensaje independiente y verificado. La plantilla no contiene ejemplos para evitar que un
registro ilustrativo se confunda con una observación real.

## Identidad y contenido

| Campo | Obligatorio | Descripción |
| --- | --- | --- |
| `record_id` | Sí | Identificador interno único. No se usa como predictor. |
| `subject_original` | Sí | Asunto original; puede estar vacío si el mensaje no tiene asunto. |
| `text_original` | Sí | Texto de referencia antes de OCR. |
| `verified_label` | Sí | `0` legítimo o `1` phishing, confirmado externamente. |

## Metadatos de evaluación

| Campo | Obligatorio | Descripción |
| --- | --- | --- |
| `channel` | Sí | `email`, `sms`, `whatsapp`, `text` u `other`. |
| `source_name` | Sí | Procedencia independiente. No se usa como predictor. |
| `language` | Sí | Código de idioma documentado. |
| `capture_type` | Sí | Texto pegado o tipo de captura. |
| `collection_date` | No | Fecha de recolección cuando esté disponible. |
| `source_reference` | Sí | Referencia que permite auditar la procedencia. |
| `message_length_reported` | No | Longitud declarada por la fuente; el evaluador calcula la longitud usada. |
| `notes` | No | Observaciones de curación. |

## OCR y transformaciones

| Campo | Obligatorio | Descripción |
| --- | --- | --- |
| `passed_ocr` | Sí | `true` o `false`. |
| `subject_ocr` | Condicional | Asunto reconstruido por OCR, si existe. |
| `text_ocr` | Condicional | Texto extraído; obligatorio cuando `passed_ocr=true`. |
| `ocr_engine` | Condicional | Motor de OCR. |
| `ocr_engine_version` | Condicional | Versión o identificador del motor. |
| `transformations_applied` | Sí | Pasos previos documentados; escribir `none` solo si realmente no hubo ninguno. |

## Verificación de etiqueta

| Campo | Obligatorio | Descripción |
| --- | --- | --- |
| `label_verification_status` | Sí | Debe ser `verified`. |
| `label_verification_method` | Sí | Método de confirmación de la etiqueta. |
| `label_verifier_id` | Sí | Identificador interno del verificador, sin datos personales innecesarios. |
| `label_verified_at` | Sí | Fecha y hora ISO 8601. |

## Separación de metadatos y predictores

El evaluador construye para B3 únicamente:

1. `subject`.
2. `message`.
3. `model_text` con `ASUNTO {subject}\nMENSAJE {message}`.
4. `message_length`.
5. `url_count`.
6. `special_char_count`.
7. `urgency_term_count`.
8. `credential_term_count`.

La fuente, canal, ID, idioma, tipo de captura, estado de OCR y etiqueta se conservan para auditoría y métricas, pero
no se entregan al pipeline como características.

