# Informe de implementación de la revisión humana

## Resumen

Se preparó un flujo privado para transcribir las cinco evidencias directamente desde sus imágenes y comparar el
resultado con EasyOCR en una fase posterior. No se completaron transcripciones ni se modificó `text_ocr`.

## Inspección realizada

Se revisaron el esquema oficial, el diccionario de datos, el protocolo OCR, el manifiesto del piloto y las columnas del
CSV OCR. El diseño mantiene `reference_transcription` separado de `text_ocr` y utiliza `external_id` para la alineación.

El esquema oficial no fue modificado. La plantilla es un archivo de preparación previo al eventual ingreso de una
transcripción revisada al corpus externo.

## Archivos preparados

- `plantilla_transcripcion_humana.csv`: cinco filas EXT-001 a EXT-005, con referencias de captura y campos humanos
  vacíos. Todos los estados de transcripción comienzan en `pending`.
- `PROTOCOLO_REVISION_HUMANA.md`: reglas y flujo de trabajo sin acceso previo al OCR.
- `PROCEDIMIENTO_COMPARACION_OCR.md`: controles, categorías de error y metodología futura.
- `INFORME_IMPLEMENTACION_REVISION_HUMANA.md`: trazabilidad de esta implementación.

## Protección de privacidad

Se añadió una regla específica a `.gitignore` para todos los CSV de `revision-humana/`. Esto protege tanto la plantilla
cuando sea completada como cualquier comparación futura que contenga fragmentos. No se modificaron las reglas ya
existentes para imágenes ni para el CSV OCR.

Los archivos Markdown no incluyen transcripciones, correos, teléfonos, nombres, códigos ni enlaces reales.

## Estado actual

- Cinco registros con `transcription_status=pending`.
- Cinco valores `reference_transcription` vacíos.
- Ninguna etiqueta asignada.
- Los cinco valores `verification_status` del inventario y del CSV OCR permanecen `pending`.
- Comparación OCR pendiente.

## Uso

La persona revisora debe completar únicamente `plantilla_transcripcion_humana.csv`, un registro a la vez y mirando la
imagen indicada en `capture_reference`. Debe mantener cerrado el CSV OCR hasta terminar cada transcripción. Después de
una revisión final puede cambiar el estado a `completed`; si existe cualquier duda, debe usar `needs_review`.

No se debe ejecutar todavía la comparación, etiquetar los registros ni iniciar la evaluación externa.
