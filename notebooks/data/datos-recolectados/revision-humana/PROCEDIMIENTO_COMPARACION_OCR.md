# Procedimiento de comparación entre OCR y transcripción humana

## 1. Condiciones de inicio

La comparación se mantiene pendiente hasta que las cinco transcripciones estén completas y revisadas. El proceso debe
leer, sin sobrescribir:

- la plantilla privada de transcripción humana;
- el CSV OCR privado;
- el manifiesto del piloto para comprobar ID, referencia y SHA-256.

La unión se realiza exclusivamente por `external_id`. Antes de comparar se debe comprobar que cada ID aparece una sola
vez en cada archivo, que `capture_reference` coincide con `source_file` y que las evidencias conservan su SHA-256.

## 2. Conservación de las entradas

- `reference_transcription` se toma únicamente de la revisión humana finalizada.
- `text_ocr` se lee sin correcciones ni normalizaciones persistentes.
- Ninguna comparación escribe en los archivos de entrada.
- Cualquier resultado con texto o fragmentos se guarda en un CSV privado dentro de `revision-humana/`, ubicación ya
  excluida de Git.
- Los informes versionables contienen solo recuentos y ejemplos sintéticos, nunca datos personales ni fragmentos reales.

## 3. Comparación cualitativa obligatoria

Para cada ID se revisan ambos textos en paralelo y se documentan:

1. **Omisiones:** caracteres, palabras, líneas o bloques presentes en la referencia y ausentes del OCR.
2. **Inserciones:** contenido generado por OCR que no aparece en la referencia, incluido texto de interfaz incorporado
   en una posición incorrecta.
3. **Sustituciones:** caracteres o términos reemplazados, con atención a `0/O`, `1/l/I`, puntuación y tildes.
4. **Números, códigos y enlaces:** comparación exacta carácter por carácter, sin abrir enlaces ni validar destinos.
5. **Saltos de línea:** líneas combinadas, divididas o desplazadas.
6. **Orden de lectura:** bloques, columnas o mensajes que aparecen en una secuencia distinta.
7. **Marcadores humanos:** `[ILEGIBLE]` y `[INCIERTO]` se reportan por separado y no se atribuyen automáticamente como
   errores del OCR.

Cada diferencia debe clasificarse por el fragmento mínimo necesario. No se publican los valores reales; para reportes
se usan conteos por categoría.

## 4. Metodología técnica propuesta

La comparación debe conservar dos vistas temporales:

- **Vista exacta:** Unicode NFC y saltos de línea unificados a `\n`; conserva mayúsculas, puntuación, espacios internos,
  números y signos.
- **Vista de apoyo:** espacios consecutivos reducidos y líneas vacías normalizadas, utilizada solo para localizar
  bloques semejantes. No reemplaza la vista exacta.

Se propone obtener una secuencia de operaciones mediante distancia de Levenshtein o un diff equivalente y agrupar las
operaciones contiguas como omisión, inserción o sustitución. Los enlaces, números y códigos se comparan también como
tokens exactos para evitar que una puntuación global oculte un error crítico. El orden se revisa sobre la secuencia de
líneas y bloques, no solo sobre una cadena reordenada.

## 5. Métricas OCR propuestas, todavía no calculadas

Solo después de que todas las transcripciones estén `completed` y revisadas se podrán calcular:

- **CER exacto:** `(S + D + I) / N`, donde `S`, `D` e `I` son sustituciones, eliminaciones e inserciones de caracteres,
  y `N` es el número de caracteres de la referencia exacta.
- **WER de apoyo:** la misma fórmula sobre tokens separados por espacio Unicode. La puntuación permanece unida al token
  para no ocultar cambios en enlaces, códigos o números.
- **Tasa de coincidencia de tokens críticos:** proporción de enlaces, números y códigos de la referencia recuperados de
  forma exacta por el OCR.

Estas medidas no son métricas de clasificación y no evalúan B3. No deben calcularse con transcripciones incompletas,
con registros `needs_review` ni tratando `[ILEGIBLE]` como texto conocido. Los fragmentos ilegibles se excluyen del
denominador y se reportan como cobertura no evaluable.

## 6. Salida futura

La salida futura debe contener por ID únicamente recuentos de omisiones, inserciones, sustituciones, errores críticos,
diferencias de orden y cobertura ilegible. Cualquier archivo con pares de texto o fragmentos reales debe permanecer
privado y excluido de Git.

No se ejecuta esta comparación en la presente fase.
