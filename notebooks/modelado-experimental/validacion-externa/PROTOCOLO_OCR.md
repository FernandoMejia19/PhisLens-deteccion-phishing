# Protocolo de evaluación OCR

## Pares requeridos

Cada observación OCR debe conservar dos versiones alineadas bajo el mismo `record_id`:

- `reference_transcription`: transcripción humana validada contra la captura original.
- `text_ocr`: salida sin corrección manual del motor OCR identificado.

Si el asunto está disponible, se registran también `subject_original` y `subject_ocr`.

La imagen original se guarda fuera del repositorio. `capture_reference` contiene una ruta relativa bajo el almacén
privado y `capture_sha256` identifica exactamente el archivo auditado. Para comprobar ambos valores se ejecuta la
auditoría con `--evidence-root`.

## Comparaciones

El evaluador produce por registro:

- similitud de caracteres;
- cambio de longitud;
- cambio de saltos de línea;
- cambio de URLs detectadas;
- cambio de caracteres especiales;
- score B3 para texto original y OCR;
- cambio de predicción.

Cuando los pares contienen ambas clases, calcula métricas independientes para original y OCR. No ajusta el umbral ni
reentrena el modelo.

Durante el piloto no se ejecuta esta comparación. La auditoría sin modelo solo valida la transcripción, la referencia
de la captura, su hash, el motor OCR y la independencia respecto al dataset maestro.

## Aspectos a revisar

1. Pérdida o inserción de saltos de línea.
2. Confusión entre `.` y `[.]` o entre `:` y `;`.
3. Pérdida de caracteres de una URL.
4. Sustituciones como `0/O`, `1/l/I` y signos de puntuación.
5. Orden incorrecto de bloques, asunto, remitente y cuerpo.
6. Texto decorativo o de interfaz incorporado al mensaje.

Las transformaciones de imagen se registran con valores estables separados por `;`, por ejemplo `crop;rotate`,
`deskew`, `contrast` o `none`. Nunca se corrige manualmente `text_ocr`; cualquier corrección pertenece únicamente a
`reference_transcription`.

Los placeholders de los datasets, como `<URL>` o `NAMED_ENTITY`, no se agregan al texto OCR. Solo se conservarían si
aparecen literalmente en la captura.

Las capturas no se publican en el repositorio. Los reportes tampoco deben incluir correos, teléfonos, tokens, URLs
privadas ni el contenido íntegro del mensaje.

