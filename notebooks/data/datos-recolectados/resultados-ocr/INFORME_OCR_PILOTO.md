# Informe de la primera extracción OCR del piloto

Fecha de extracción: 2026-12-10T23:15:59-05:00.

## 1. Alcance

Se ejecutó OCR local sobre las cinco evidencias EXT-001 a EXT-005. Las imágenes se leyeron desde su ubicación
original y no se recortaron, comprimieron, convirtieron, sobrescribieron ni copiaron. No se asignaron etiquetas y no
se ejecutaron B3, Joblib, inferencias, predicciones, métricas de clasificación ni entrenamiento.

## 2. Verificaciones previas

Antes de la extracción se revisaron el protocolo OCR, el diccionario de datos y el JSON Schema de validación externa.
También se comparó el SHA-256 de cada imagen con `manifest_piloto.csv`; las cinco coincidieron.

El proyecto ya disponía de EasyOCR y de los modelos locales necesarios. No se instalaron dependencias ni se descargaron
modelos. El entorno virtual existente solo requirió autorización para ejecutarse debido al aislamiento de Windows.

## 3. Herramienta y configuración

- Motor: EasyOCR 1.7.2.
- Idiomas: español e inglés (`es`, `en`).
- Dispositivo: CPU; GPU desactivada.
- Descargas: desactivadas (`download_enabled=false`).
- Entrada: imagen original, sin transformaciones (`transformations=none`).
- Decodificador: `greedy`.
- Salida: detecciones independientes (`detail=1`, `paragraph=false`) conservadas en el orden devuelto por el motor y
  separadas por saltos de línea.
- Transcripción humana: vacía en todos los registros.

## 4. Resultados por imagen

| ID | Estado OCR | Regiones | Caracteres | Confianza media | Confianza mínima | Advertencia |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| EXT-001 | success | 25 | 878 | 0.783295 | 0.137266 | Existe al menos una región menor a 0.30. |
| EXT-002 | success | 36 | 2090 | 0.856242 | 0.611374 | Ninguna advertencia automática. |
| EXT-003 | success | 13 | 412 | 0.730213 | 0.082184 | Existe al menos una región menor a 0.30. |
| EXT-004 | success | 11 | 394 | 0.712386 | 0.131145 | Existe al menos una región menor a 0.30. |
| EXT-005 | success | 31 | 713 | 0.825851 | 0.150729 | Existe al menos una región menor a 0.30. |

La confianza del motor es un diagnóstico interno y no demuestra exactitud. La calidad real solo podrá determinarse al
comparar el OCR con una transcripción humana independiente.

## 5. Calidad observada y problemas

- EXT-001: se obtuvo texto en todos los bloques principales detectados. La región de baja confianza exige revisar
  manualmente texto pequeño, signos y enlaces.
- EXT-002: fue la extracción más extensa y no activó el umbral de advertencia. Aun así, códigos, enlaces y elementos de
  interfaz deben verificarse manualmente.
- EXT-003: la disposición de conversación puede afectar el orden de lectura. Los números y el texto breve requieren
  especial revisión por la baja confianza mínima.
- EXT-004: el tamaño de algunos elementos y el enlace de contacto pueden producir sustituciones de caracteres. Existe
  al menos una región de baja confianza.
- EXT-005: el diseño de boletín contiene varios bloques y elementos de interfaz. Debe revisarse el orden y la posible
  mezcla entre contenido e interfaz.

Durante la ejecución, PyTorch informó que ciertas operaciones cuantizadas quedarán obsoletas en una versión futura y
que `pin_memory` no aporta beneficio sin acelerador. Estos avisos no interrumpieron la extracción.

## 6. Separación de datos y privacidad

`resultados_ocr_piloto.csv` conserva el texto OCR exacto sin correcciones. `reference_transcription` permanece vacío y
`verification_status` permanece `pending` en las cinco filas. El CSV está excluido específicamente por `.gitignore`
porque puede contener correos, teléfonos, nombres, códigos o enlaces visibles en las evidencias.

Este informe no reproduce el contenido de los mensajes ni datos personales. El script y el informe tampoco contienen
texto OCR extraído.

## 7. Verificaciones finales

- Cinco filas OCR, una por cada ID EXT-001 a EXT-005.
- Cinco estados `success`.
- Cinco valores `reference_transcription` vacíos.
- Cinco estados de verificación `pending`.
- Los cinco SHA-256 siguen coincidiendo con el manifiesto.
- Las cinco imágenes siguen excluidas de Git.
- El CSV con texto OCR también está excluido de Git.
- B3 conserva el SHA-256 `7a78487a2ee1e495096001bd8f810e900815b45c6df32defd991f99377545a99`.

## 8. Limitaciones

- No existe todavía una transcripción humana de referencia, por lo que no se calculó exactitud OCR.
- La confianza de EasyOCR no equivale a una probabilidad calibrada de que el texto sea correcto.
- El orden devuelto por el motor puede diferir del orden semántico en conversaciones y diseños con varias columnas.
- Las URL, teléfonos, códigos, caracteres especiales y saltos de línea son especialmente sensibles a errores.
- No se evaluaron variantes de preprocesamiento para evitar introducir decisiones adicionales en esta primera pasada.

## 9. Próximo paso recomendado

Realizar una revisión humana separada, completar `reference_transcription` sin alterar `text_ocr` y documentar las
discrepancias. Esa revisión no debe asignar todavía una etiqueta binaria ni ejecutar B3. Después podrá decidirse si es
necesario evaluar una segunda configuración OCR de forma controlada.
