# Auditoría del esquema para la prueba piloto externa

Fecha: 10 de diciembre de 2026.

Estado de las propuestas: **aprobadas para implementación el 10 de diciembre de 2026**. El diagnóstico se conserva
como justificación histórica; la implementación resultante se documenta en un informe separado.

## Alcance y decisión

Se revisaron el diccionario de datos, la plantilla CSV, el esquema JSON, el protocolo OCR, el contrato congelado de
B3, el informe técnico y la implementación del evaluador. No se ejecutó el modelo, no se calcularon métricas y no se
modificaron B3, su umbral, los datasets, la plantilla ni el evaluador.

**Decisión:** el esquema actual es suficiente para describir mensajes ya verificados en casos simples, pero requiere
ajustes mínimos antes de usarlo como formulario de recopilación. En su estado actual no permite conservar de forma
válida mensajes pendientes o ambiguos y no separa completamente canal, forma de entrada y tipo de ataque.

Las modificaciones descritas se aprobaron posteriormente. Este documento no debe usarse como diccionario vigente.

## Comprobación por escenario

| Escenario | Representación actual | Resultado de la auditoría |
| --- | --- | --- |
| Correo como texto | `channel=email`, `capture_type=pasted_text`, asunto y cuerpo | Suficiente para un mensaje verificado. |
| SMS como texto | `channel=sms`, `capture_type=pasted_text`, asunto vacío | Suficiente para un mensaje verificado. |
| WhatsApp como texto | `channel=whatsapp`, `capture_type=pasted_text`, asunto vacío | Suficiente para un mensaje verificado. |
| Texto pegado manualmente | Canal de origen más `capture_type=pasted_text` | Posible, pero `channel=text` puede confundirse con la forma de entrada. |
| Captura sin OCR | No existe una referencia específica a la imagen ni una transcripción de referencia diferenciada | Insuficiente para trazabilidad completa. |
| Imagen con OCR | `passed_ocr`, `text_ocr`, motor y versión | Parcial: falta referencia/hash de imagen y separar texto recibido de transcripción humana. |

El canal debe indicar el medio donde se recibió el mensaje. Un correo pegado manualmente sigue teniendo
`channel=email`; `pasted_text` describe su forma de entrada, no el canal.

## Campos actuales suficientes

- `record_id`: identidad interna única.
- `channel`: medio de comunicación, siempre que se aclare su semántica.
- `subject_original`: asunto cuando existe.
- `text_original`: permite conservar texto para entradas textuales; actualmente también se usa como transcripción de
  referencia en OCR.
- `language`: idioma documentado.
- `verified_label`: representa correctamente 0 legítimo y 1 phishing para registros confirmados.
- `source_name` y `source_reference`: documentan procedencia básica.
- `collection_date`: permite registrar la fecha, aunque hoy no se valida su formato.
- `passed_ocr`, `subject_ocr`, `text_ocr`, `ocr_engine` y `ocr_engine_version`: conservan la salida OCR sin corrección.
- `transformations_applied`: registra cambios previos a la evaluación.
- `label_verification_method`, `label_verifier_id` y `label_verified_at`: registran quién, cómo y cuándo verificó.
- `notes`: observaciones de curación.

## Campos faltantes

| Campo propuesto | Obligación propuesta | Justificación |
| --- | --- | --- |
| `attack_type` | Opcional | Distingue phishing de credenciales, smishing, suplantación, fraude de pago u otro patrón. Debe aceptar `unknown`. No es predictor. |
| `label_evidence_type` | Condicional para `verified` | Indica si la confirmación proviene de cabeceras, dominio confirmado, reporte institucional, análisis del enlace u otra evidencia. |
| `label_evidence_reference` | Condicional para `verified` | Referencia auditable a la evidencia sin colocar datos sensibles en el CSV. |
| `capture_reference` | Condicional para imagen/captura | Ruta o identificador controlado de la imagen original; no debe ser una URL pública con datos personales. |
| `capture_sha256` | Condicional para imagen/captura | Demuestra qué archivo fue transcrito y detecta cambios en la evidencia. |
| `reference_transcription` | Condicional para imagen/captura | Transcripción humana revisada contra la imagen, separada de la salida OCR sin corregir. |
| `provenance_type` | Sí | Diferencia envío de usuario, incidente institucional, fuente pública u otra procedencia y ayuda a revisar independencia. |

No se propone incorporar ninguno de estos campos a las características de B3.

## Campos que requieren ajuste semántico

### Estado y etiqueta

El esquema JSON exige `verified_label` 0/1 y `label_verification_status=verified`. El validador Python rechaza cualquier
otro estado. Esto impide conservar mensajes sospechosos o ambiguos dentro del proceso de recopilación.

Se propone:

- ampliar `label_verification_status` a `pending`, `verified`, `ambiguous` y `rejected`;
- permitir `verified_label` vacío cuando el estado no sea `verified`;
- exigir 0/1, evidencia y fecha de verificación únicamente cuando el estado sea `verified`;
- impedir que registros pendientes, ambiguos o rechazados lleguen a inferencia o métricas;
- prohibir expresamente usar la predicción de B3 como método o evidencia de etiquetado.

Interpretación de estados:

| Estado | Uso |
| --- | --- |
| `pending` | Aún no existe evidencia suficiente o falta revisión. |
| `verified` | La evidencia permite asignar 0 o 1. Es el único estado elegible para evaluación. |
| `ambiguous` | La evidencia disponible admite más de una interpretación. No se fuerza una etiqueta. |
| `rejected` | El registro no puede auditarse, está corrupto o no corresponde al alcance. |

### Canal, tipo de entrada y ataque

`channel` debe conservar solo el medio original: `email`, `sms`, `whatsapp`, `other` o `unknown`. El valor actual
`text` describe una representación, no un canal, y debería evitarse o redefinirse como canal desconocido.

`capture_type` mezcla entrada y canal mediante valores como `email_screenshot` y `sms_screenshot`. Para minimizar
cambios se propone conservar el nombre del campo, pero usar valores independientes del canal:

- `native_text`;
- `pasted_text`;
- `screenshot`;
- `photo`;
- `image_file`;
- `other`.

`attack_type` debe ser metadato descriptivo y opcional. No reemplaza la etiqueta binaria y no debe inferirse con B3.
Una lista inicial podría incluir `credential_phishing`, `payment_fraud`, `account_takeover`, `malware_delivery`,
`impersonation`, `other` y `unknown`.

## Campos redundantes o sobrecargados

- `message_length_reported` es redundante para el evaluador, que calcula la longitud exacta de la entrada. Puede
  eliminarse antes de iniciar la recopilación o conservarse solo como dato de la fuente con un nombre más explícito.
- `passed_ocr` podría derivarse de la presencia de `text_ocr`, pero conviene conservarlo porque activa validaciones
  condicionales y diferencia una imagen pendiente de OCR de una ya procesada.
- `source_reference` no debe utilizarse simultáneamente como procedencia, evidencia de etiqueta y ruta de imagen.
  Esa sobrecarga justifica `label_evidence_reference` y `capture_reference`.
- `text_original` está sobrecargado: en texto pegado es el contenido recibido; en el protocolo OCR actúa como
  transcripción humana. Se recomienda conservarlo para el texto recibido y usar `reference_transcription` para
  capturas.
- `subject_ocr` no es redundante para correos capturados; debe seguir siendo opcional en SMS y WhatsApp.

## Problemas específicos de capturas y OCR

1. No se puede demostrar qué imagen originó la transcripción porque no hay referencia ni SHA-256 de la captura.
2. `text_original` no distingue texto recibido directamente de una transcripción humana construida desde una imagen.
3. No se registra si la transcripción de referencia fue revisada por otra persona.
4. `transformations_applied` es texto libre; debe acordarse una sintaxis estable como `none`, `crop`, `rotate`,
   `deskew` o `contrast`, sin corregir el texto OCR.
5. No hay campos para versión de la captura o fecha de procesamiento OCR. Como ajuste opcional puede agregarse
   `ocr_processed_at` si se necesita reproducibilidad temporal.
6. La inferencia actual usa `text_ocr` cuando `passed_ocr=true`, mientras la comparación usa `text_original` como
   referencia. Si se agrega `reference_transcription`, el comparador deberá utilizar ese campo sin modificar B3.

## Independencia frente a los datos de B3

La implementación actual calcula hashes exactos y relacionados para el texto original y el texto OCR. Los compara
contra el dataset maestro completo y bloquea coincidencias exactas o normalizadas. También detecta duplicados entre
registros del corpus externo.

Limitaciones observadas:

- no detecta paráfrasis, traducciones, recortes o capturas parciales;
- una imagen visualmente equivalente no se compara por hash perceptual;
- `source_name` y `source_reference` requieren revisión documental manual;
- la auditoría de duplicados está acoplada a `evaluate_external`: si el corpus supera los controles, el mismo flujo
  carga B3 y genera predicciones y métricas.

Para el piloto se propone un modo separado de **auditoría sin modelo** que valide esquema, estados, duplicados,
hashes y procedencia, y termine antes de cargar el Joblib. No debe modificarse ninguna partición original.

## Modificaciones mínimas propuestas

Prioridad 1, necesarias antes de recopilar:

1. Permitir estados `pending`, `verified`, `ambiguous` y `rejected`, con etiqueta nullable salvo en `verified`.
2. Añadir `attack_type`, `label_evidence_type` y `label_evidence_reference`.
3. Añadir `capture_reference`, `capture_sha256` y `reference_transcription` para imágenes.
4. Clarificar `channel` como medio original y generalizar los valores de `capture_type`.
5. Añadir un comando de auditoría que no cargue ni ejecute B3.

Prioridad 2, recomendadas:

6. Añadir `provenance_type` y validar `collection_date` como ISO 8601.
7. Definir vocabularios controlados para evidencia, procedencia, ataque y transformaciones.
8. Documentar que datos personales, tokens y URLs privadas deben permanecer en almacenamiento restringido; el CSV
   puede guardar referencias internas.

No se propone cambiar el Joblib, el SHA-256, la clase positiva, el umbral 0,5 ni la construcción de la entrada de B3.

## Ejemplo ficticio completo

El siguiente ejemplo es únicamente documental. No debe copiarse al corpus ni contarse como observación real.

| Campo | Valor ilustrativo |
| --- | --- |
| `record_id` | `EXAMPLE-DO-NOT-IMPORT-001` |
| `channel` | `sms` |
| `capture_type` | `screenshot` |
| `attack_type` | `credential_phishing` |
| `subject_original` | vacío |
| `text_original` | vacío; la fuente es una captura |
| `reference_transcription` | `[MENSAJE FICTICIO] Su cuenta de ejemplo será suspendida. Visite hxxps://ejemplo.invalid/verificar` |
| `verified_label` | `1` solo para ilustrar un registro verificado |
| `language` | `es` |
| `source_name` | `pilot_internal_submission` |
| `provenance_type` | `recipient_submission` |
| `source_reference` | `CASE-FICTITIOUS-001` |
| `collection_date` | `2026-12-10` |
| `capture_reference` | `restricted://captures/EXAMPLE-DO-NOT-IMPORT-001.png` |
| `capture_sha256` | `SHA256-FICTICIO-NO-VALIDO` |
| `passed_ocr` | `true` |
| `subject_ocr` | vacío |
| `text_ocr` | `[OCR FICTICIO] Su cuenta de ejempIo sera suspendida. Visite hxxps://ejemplo.invalid/verificar` |
| `ocr_engine` | `example_ocr` |
| `ocr_engine_version` | `0.0-example` |
| `transformations_applied` | `crop;rotate` |
| `label_verification_status` | `verified` |
| `label_verification_method` | `manual_evidence_review` |
| `label_evidence_type` | `confirmed_malicious_domain` |
| `label_evidence_reference` | `EVIDENCE-FICTITIOUS-001` |
| `label_verifier_id` | `VERIFIER-EXAMPLE` |
| `label_verified_at` | `2026-12-10T10:00:00-05:00` |
| `message_length_reported` | vacío |
| `notes` | `Ejemplo ficticio; no importar.` |

## Diseño de la prueba piloto

La prueba de 5 a 10 mensajes debe comprobar el proceso, no el rendimiento del modelo.

1. Seleccionar mensajes reales de al menos dos canales y, si es posible, dos entradas de imagen.
2. Copiar las evidencias originales a almacenamiento restringido y calcular su SHA-256.
3. Asignar IDs internos que no revelen teléfono, correo ni identidad.
4. Registrar canal, tipo de entrada, procedencia y fecha antes de etiquetar.
5. Para imágenes, producir una transcripción humana de referencia y conservar por separado la salida OCR cruda.
6. Registrar la evidencia de etiquetado. Si no basta, usar `pending` o `ambiguous` y dejar la etiqueta vacía.
7. Revisar manualmente que ningún campo de metadatos termine dentro del texto que recibirá B3.
8. Ejecutar únicamente la futura auditoría de esquema e independencia sin modelo.
9. Corregir problemas del formulario y congelar la versión del esquema.
10. Solo después de aprobar el proceso, recopilar el corpus externo definitivo con ambas clases.

Con solo ejemplos de phishing no pueden calcularse de forma válida precision, especificidad, falsos positivos ni una
matriz de confusión completa. Los 5 a 10 mensajes sirven para probar captura, trazabilidad, etiquetado y OCR, no para
validar el rendimiento de B3.

## Aprobaciones requeridas antes de implementar

Se necesita decidir:

1. Si los estados propuestos son suficientes o se requiere revisión por dos verificadores.
2. Si `capture_type` se conserva con semántica corregida o se renombra a `input_type`.
3. El vocabulario inicial de `attack_type`, evidencia y procedencia.
4. Dónde se almacenarán las capturas y evidencias restringidas.
5. Si `message_length_reported` se elimina antes de iniciar el piloto.

Las decisiones fueron aprobadas: se conserva `capture_type`, se retira `message_length_reported`, se incorporan los
metadatos propuestos y se implementa una auditoría independiente sin modelo.
