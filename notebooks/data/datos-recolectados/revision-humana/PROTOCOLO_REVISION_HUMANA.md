# Protocolo de revisión humana de transcripciones

## 1. Propósito

Este protocolo permite crear una transcripción de referencia directamente desde cada imagen del piloto. La
transcripción humana se mantiene separada de `text_ocr` y no determina si un mensaje es phishing o legítimo.

La plantilla es un archivo de preparación privado. No modifica el esquema oficial ni debe incorporarse al corpus
externo hasta que sus campos hayan sido revisados.

## 2. Preparación del revisor

1. Trabajar sin conexión a servicios externos y con acceso local a las evidencias.
2. Cerrar `resultados_ocr_piloto.csv` y no consultar `text_ocr` antes de terminar la transcripción del registro.
3. Abrir únicamente la imagen indicada en `capture_reference`.
4. Confirmar que el ID visible en el nombre coincide con `external_id`.
5. No editar, recortar, convertir, reenviar ni sobrescribir la imagen.

## 3. Campos de la plantilla

| Campo | Regla |
| --- | --- |
| `external_id` | No modificar. Identificador EXT asignado en el inventario. |
| `capture_reference` | No modificar. Nombre relativo de la imagen original. |
| `reference_transcription` | Transcripción manual completa basada solo en la imagen. |
| `transcription_status` | `pending`, `in_progress`, `needs_review` o `completed`. |
| `reviewer_id` | Seudónimo o identificador interno del revisor, sin nombre personal. |
| `transcription_datetime` | Fecha y hora ISO 8601 con zona, por ejemplo `2026-12-11T09:30:00-05:00`. |
| `unreadable_regions` | Ubicación visual de fragmentos ilegibles o inciertos; `none` si no existen. |
| `reviewer_notes` | Notas estructurales mínimas. No incluir etiquetas, intenciones ni datos duplicados. |

`transcription_status` es independiente de `label_verification_status`. Completar una transcripción no cambia el
estado de etiquetado, que permanece `pending`.

## 4. Reglas de transcripción

- Transcribir únicamente el contenido visible.
- Respetar mayúsculas, minúsculas, errores ortográficos, puntuación y saltos de línea observables.
- Conservar enlaces, números, códigos y signos cuando sean legibles. No abrir enlaces ni comprobarlos en Internet.
- Usar `[ILEGIBLE]` para un fragmento que no pueda leerse y `[INCIERTO]` cuando los caracteres visibles no permitan una
  lectura segura. No escribir una posible palabra dentro del marcador.
- Describir la ubicación de cada marcador en `unreadable_regions`, por ejemplo por bloque, línea y posición relativa.
- Mantener el orden visual de arriba hacia abajo y de izquierda a derecha. En conversaciones, conservar el orden de los
  mensajes y los cambios de interlocutor visibles.
- Separar bloques de interfaz y contenido mediante líneas en blanco cuando la imagen muestre esa separación. Documentar
  límites dudosos en `reviewer_notes` sin agregar rótulos que no aparezcan en la imagen.
- No completar palabras por contexto, corregir ortografía, normalizar URL, sustituir nombres ni agregar placeholders.
- No inferir intención, autenticidad, tipo de ataque o etiqueta binaria.
- No consultar el OCR para resolver dudas. Un fragmento dudoso continúa como `[ILEGIBLE]` o `[INCIERTO]`.

## 5. Flujo por registro

1. Cambiar `transcription_status` de `pending` a `in_progress`.
2. Completar `reviewer_id` con el identificador interno asignado.
3. Transcribir desde la imagen en `reference_transcription`.
4. Registrar todas las zonas no legibles en `unreadable_regions`; usar `none` cuando no haya ninguna.
5. Añadir solo notas necesarias sobre orden, columnas, interfaz o conversación.
6. Revisar nuevamente la imagen sin abrir el CSV OCR.
7. Si persisten dudas, usar `needs_review`. Si la revisión termina, usar `completed` y completar
   `transcription_datetime`.
8. Guardar el CSV localmente. No copiar su contenido a informes ni commits.

## 6. Control previo a comparación

Un registro puede pasar a comparación OCR únicamente cuando:

- `external_id` y `capture_reference` conservan sus valores iniciales;
- `reference_transcription` no está vacío;
- `transcription_status` es `completed`;
- `reviewer_id` y `transcription_datetime` están completos;
- `unreadable_regions` contiene una descripción o `none`;
- el revisor confirma que no utilizó `text_ocr` como fuente.

La comparación no autoriza etiquetado, inferencia ni evaluación externa.
