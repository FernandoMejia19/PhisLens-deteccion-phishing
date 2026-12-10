# Protocolo de evaluación OCR

## Pares requeridos

Cada observación OCR debe conservar dos versiones alineadas bajo el mismo `record_id`:

- `text_original`: transcripción de referencia validada contra la captura o la fuente original.
- `text_ocr`: salida sin corrección manual del motor OCR identificado.

Si el asunto está disponible, se registran también `subject_original` y `subject_ocr`.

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

## Aspectos a revisar

1. Pérdida o inserción de saltos de línea.
2. Confusión entre `.` y `[.]` o entre `:` y `;`.
3. Pérdida de caracteres de una URL.
4. Sustituciones como `0/O`, `1/l/I` y signos de puntuación.
5. Orden incorrecto de bloques, asunto, remitente y cuerpo.
6. Texto decorativo o de interfaz incorporado al mensaje.

Los placeholders de los datasets, como `<URL>` o `NAMED_ENTITY`, no se agregan al texto OCR. Solo se conservarían si
aparecen literalmente en la captura.

