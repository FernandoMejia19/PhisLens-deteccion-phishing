# Diccionario del corpus externo

Cada fila representa un mensaje independiente. La plantilla permanece vacía para evitar que un ejemplo se confunda
con una observación real. Los campos de metadatos nunca se incorporan a las características de B3.

## Identidad y contenido

| Campo | Obligación | Descripción |
| --- | --- | --- |
| `record_id` | Siempre | Identificador interno único sin datos personales. |
| `subject_original` | Opcional | Asunto original; vacío cuando el canal no tiene asunto. |
| `text_original` | Entrada textual | Contenido exacto recibido mediante texto nativo o pegado. |
| `reference_transcription` | Imagen/captura | Transcripción humana revisada contra la evidencia original. No es la salida OCR. |
| `language` | Siempre | Código de idioma documentado, por ejemplo `es`. |

Para entradas `native_text`, `pasted_text` u `other`, `text_original` es obligatorio. Para `screenshot`, `photo` o
`image_file`, son obligatorios `reference_transcription`, `capture_reference` y `capture_sha256`.

## Canal, entrada y ataque

| Campo | Valores | Descripción |
| --- | --- | --- |
| `channel` | `email`, `sms`, `whatsapp`, `other`, `unknown` | Medio original del mensaje. Un correo pegado sigue siendo `email`. |
| `capture_type` | `native_text`, `pasted_text`, `screenshot`, `photo`, `image_file`, `other` | Forma en que el registro ingresa al corpus. |
| `attack_type` | `credential_phishing`, `payment_fraud`, `account_takeover`, `malware_delivery`, `impersonation`, `other`, `unknown` | Campo obligatorio. Describe el ataque sin reemplazar la etiqueta binaria; usar `unknown` cuando no se conozca el tipo. |

`attack_type=unknown` es válido aunque la etiqueta binaria esté verificada. Nunca debe inferirse automáticamente con
B3.

## Procedencia

| Campo | Obligación | Descripción |
| --- | --- | --- |
| `source_name` | Siempre | Nombre interno o seudónimo de la fuente. |
| `provenance_type` | Siempre | `recipient_submission`, `institutional_incident`, `public_report`, `organization_confirmation`, `other` o `unknown`. |
| `source_reference` | Siempre | Referencia interna que permite auditar la procedencia. |
| `collection_date` | Siempre | Fecha ISO 8601 `YYYY-MM-DD`. |
| `notes` | Opcional | Observaciones de curación, sin datos personales innecesarios. |

## Captura y OCR

| Campo | Obligación | Descripción |
| --- | --- | --- |
| `capture_reference` | Imagen/captura | Ruta relativa bajo el almacén privado de evidencias. No usar rutas absolutas ni URLs con tokens. |
| `capture_sha256` | Imagen/captura | SHA-256 de 64 caracteres hexadecimales del archivo original. |
| `passed_ocr` | Siempre | `true` o `false`. |
| `subject_ocr` | Opcional | Asunto reconstruido por OCR cuando corresponda. |
| `text_ocr` | Si pasó por OCR | Salida OCR sin corrección manual. |
| `ocr_engine` | Si pasó por OCR | Motor utilizado. |
| `ocr_engine_version` | Si pasó por OCR | Versión o identificador reproducible. |
| `transformations_applied` | Siempre | Transformaciones de imagen separadas por `;`, por ejemplo `crop;rotate`, o `none`. |

OCR solo es válido para `screenshot`, `photo` o `image_file`. Una imagen verificada sin OCR puede conservarse y
auditarse, pero no queda elegible para inferencia.

## Etiqueta final y evidencia

| Campo | Obligación | Descripción |
| --- | --- | --- |
| `label_verification_status` | Siempre | `pending`, `verified`, `ambiguous` o `rejected`. |
| `verified_label` | Solo `verified` | `1` phishing confirmado o `0` legítimo confirmado. Vacío en cualquier otro estado. |
| `label_verification_method` | Solo `verified` | Procedimiento humano o documental utilizado. No puede ser B3 ni otra predicción. |
| `label_evidence_type` | Solo `verified` | `official_confirmation`, `security_report`, `header_analysis`, `domain_analysis`, `incident_documentation` u `other`. `unknown` solo se admite fuera de `verified`. |
| `label_evidence_reference` | Solo `verified` | Identificador interno de la evidencia; no incluir secretos ni URLs privadas. |
| `label_verified_at` | Solo `verified` | Momento ISO 8601 en que se resolvió la etiqueta final. |

Significado de los estados:

- `pending`: falta evidencia o revisión; etiqueta final vacía.
- `verified`: evidencia suficiente y etiqueta final 0/1.
- `ambiguous`: evidencia o revisiones discrepantes; etiqueta final vacía.
- `rejected`: registro fuera de alcance, corrupto o no auditable; etiqueta final vacía.

## Revisores independientes

| Campo | Obligación | Descripción |
| --- | --- | --- |
| `verifier_1_id` | Para `verified` | Identificador interno del primer revisor. |
| `verifier_1_label` | Para `verified` | Dictamen 0/1 del primer revisor. |
| `verifier_1_reviewed_at` | Para `verified` | Fecha y hora ISO 8601 de la primera revisión. |
| `verifier_2_id` | Opcional | Segundo revisor independiente; dejar vacío si no existe. |
| `verifier_2_label` | Con segundo revisor | Dictamen 0/1. |
| `verifier_2_reviewed_at` | Con segundo revisor | Fecha y hora ISO 8601. |

Si ambos revisores coinciden, la etiqueta final debe coincidir con ellos y el estado será `verified`. Si discrepan, el
estado será `ambiguous` y `verified_label` quedará vacío hasta la resolución. No se simula un segundo revisor.

## Elegibilidad para evaluación

Solo es elegible un registro que:

1. tenga estado `verified` y etiqueta 0/1;
2. supere todas las validaciones del esquema;
3. disponga de una entrada reproducible: texto original para entradas textuales o salida OCR para imágenes;
4. no coincida exacta o normalizadamente con el dataset maestro;
5. tenga procedencia y evidencia trazables.

Los registros `pending`, `ambiguous` y `rejected` se conservan para trazabilidad, pero se excluyen de inferencia y
métricas.

## Separación de metadatos y predictores

El evaluador construye para B3 únicamente `subject`, `message`, `model_text`, `message_length`, `url_count`,
`special_char_count`, `urgency_term_count` y `credential_term_count`. Canal, captura, ataque, procedencia, revisores,
evidencia, IDs, OCR y etiquetas permanecen como metadatos.

## Evidencias privadas

Las capturas y documentos de respaldo deben almacenarse fuera del repositorio, en un directorio con acceso
restringido. En el CSV se guardan rutas relativas o identificadores internos. Los reportes de auditoría no reproducen
mensajes, teléfonos, correos, tokens ni URLs privadas.
