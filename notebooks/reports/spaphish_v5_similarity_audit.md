# Auditoría de candidatos de similitud — SpaPhish V5

**Fecha:** 21 de noviembre de 2026

**Rama:** `auditoria-similitud-spaphish`

**Alcance:** auditoría y preparación de revisión humana. No se modificaron el corpus, las etiquetas, los grupos ni las particiones. No se entrenaron modelos.

## 1. Archivos inspeccionados

- `notebooks/preparacion-datos/prepare_spaphish_v5.py`
- `notebooks/data/spanish-dataset/SpanishDataset.csv`
- `notebooks/data/processed/spaphish_v5/spaphish_v5_corpus.csv`
- `notebooks/data/processed/spaphish_v5/manifest.json`
- `notebooks/data/processed/spaphish_v5/group_review.csv`
- `notebooks/data/processed/spaphish_v5/near_duplicate_candidates.csv`
- `notebooks/reports/spaphish_v5_preparation.md`

## 2. Metodología

La auditoría se implementó en `notebooks/preparacion-datos/similarity-review/audit_similarity_candidates.py`.

Se verificaron:

1. hashes del origen, corpus, candidatos, grupos y script de preparación;
2. cantidad y unicidad de los 1.395 `record_id`;
3. existencia de ambos identificadores de cada par;
4. ausencia de autopares y pares duplicados sin considerar el orden;
5. correspondencia de `target`, `group_id` y `split` con el corpus;
6. correspondencia entre los hashes de los `record_id` y SpaPhish V5 original;
7. coincidencia del asunto normalizado con la función documentada;
8. recálculo completo de los candidatos usando TF-IDF de caracteres y coseno;
9. concordancia entre el manifiesto, el archivo de candidatos y las cantidades críticas.

La configuración recalculada fue:

- `TfidfVectorizer(analyzer="char_wb", ngram_range=(3,5), min_df=2, max_features=60000, sublinear_tf=True, dtype=float32)`;
- distancia coseno mediante búsqueda exhaustiva;
- umbral de candidato 0,90;
- similitud registrada a seis decimales.

## 3. Cantidades verificadas

| Control | Resultado |
|---|---:|
| Registros del corpus | 1.395 |
| Pares candidatos totales | 486 |
| Pares ya agrupados | 161 |
| Pares pendientes | 325 |
| Pendientes que cruzan particiones | 142 |
| Pendientes dentro de la misma partición | 183 |
| Pares duplicados | 0 |
| Autopares | 0 |
| Referencias a registros inexistentes | 0 |
| Diferencia máxima al recalcular similitud | 0,000000 |

Las cantidades 325 y 142 coinciden con el manifiesto y el informe de preparación. No se encontró discrepancia lógica en los registros, etiquetas, grupos, particiones o similitudes.

## 4. Pares críticos entre particiones

Se creó un CSV separado con exactamente 142 filas. Todos parten con `review_decision=pending`; no se adjudicó ningún par automáticamente.

| Rango de similitud | Pares |
|---|---:|
| 0,90 a menos de 0,92 | 90 |
| 0,92 a menos de 0,95 | 36 |
| 0,95 a 1,00 | 16 |

Otros resultados:

- 56 pares tienen el mismo asunto normalizado.
- 0 pares tienen la misma plantilla normalizada exacta; de lo contrario ya formarían parte del agrupamiento conservador.
- 0 pares tienen etiquetas diferentes.
- 97 grupos actuales están involucrados.
- 128 pares corresponden a `target=1` en ambos extremos y 14 a `target=0` en ambos extremos.

Distribución por particiones:

| Cruce | Pares |
|---|---:|
| Train–validation | 77 |
| Train–test | 57 |
| Validation–test | 8 |

Los 16 pares con similitud >= 0,95 tienen asuntos normalizados diferentes. Esta observación confirma que el coseno alto no es suficiente para aprobar una agrupación: algunos mensajes pueden compartir bloques institucionales extensos.

## 5. Archivo de revisión

`notebooks/data/review/spaphish_v5_similarity/critical_cross_split_pairs.csv` contiene las columnas requeridas:

- `pair_id`;
- `record_id_a`, `record_id_b`;
- `target_a`, `target_b`;
- `split_a`, `split_b`;
- `group_id_a`, `group_id_b`;
- `similarity`;
- `same_normalized_subject`;
- `same_normalized_template`;
- `review_decision`;
- `review_reason`.

Además contiene `source_path`, índices de fila fuente y hashes originales para consultar los mensajes sin duplicar asuntos o cuerpos dentro del CSV de adjudicación.

## 6. Herramienta de comparación

El notebook `notebooks/preparacion-datos/similarity-review/spaphish-v5-human-review.ipynb` permite:

- seleccionar un `pair_id`;
- visualizar asunto y cuerpo completos de ambos mensajes;
- consultar etiquetas, grupos, particiones y similitud;
- mostrar diferencias de texto mediante `difflib.HtmlDiff`;
- guardar `group`, `separate` o `pending` con una justificación;
- revisar el progreso de adjudicación.

El notebook no muestra automáticamente todos los cuerpos, no ejecuta enlaces y no propone decisiones. Para `group` y `separate` exige una justificación no vacía. Solo modifica las dos columnas de adjudicación del CSV de revisión.

## 7. Análisis de los otros 183 pares

Estos pares permanecen pendientes, pero ambos registros ya están en la misma partición.

| Rango de similitud | Pares |
|---|---:|
| 0,90 a menos de 0,92 | 110 |
| 0,92 a menos de 0,95 | 63 |
| 0,95 a 1,00 | 10 |

- Similitud mínima: 0,900270.
- Mediana: 0,915205.
- Máxima: 0,995900.
- 96 pares tienen el mismo asunto normalizado.
- 0 pares tienen la misma plantilla normalizada exacta.
- 0 pares tienen etiquetas diferentes.
- Participan 117 grupos y 100 pares únicos de grupos.

No se adjudicaron ni se reagruparon. Aunque no producen una fuga directa con la partición actual, pueden revelar familias incompletamente agrupadas y conviene revisarlos después de los 142 críticos.

## 8. Discrepancia encontrada

Los hashes byte a byte del corpus procesado, candidatos, revisión de grupos y script difieren de los guardados en el manifiesto cuando los archivos se materializan en Windows. `core.autocrlf=true` convirtió LF a CRLF.

Al normalizar exclusivamente `CRLF -> LF`, los cuatro hashes coinciden exactamente con el manifiesto. Los DataFrames, cantidades y similitudes recalculadas también coinciden. Por tanto, no se detectó un cambio lógico de datos; sí existe una limitación de portabilidad del esquema de hashes actual.

No se corrigieron ni regeneraron los resultados originales. Para futuras versiones se recomienda definir finales de línea mediante `.gitattributes` o registrar explícitamente un hash canónico de texto junto al hash byte a byte.

## 9. Limitaciones

- La herramienta apoya la inspección humana, pero no determina si dos mensajes comparten origen real.
- La comparación de plantilla depende de expresiones regulares para correos, URL, teléfonos y números.
- `HtmlDiff` resalta diferencias textuales, no equivalencia semántica ni intención.
- Los cuerpos pueden contener datos personales; deben revisarse solo en el entorno autorizado.
- Las decisiones todavía no han sido tomadas: los 142 pares permanecen `pending`.
- Los 183 pares no críticos se analizaron de forma agregada, no se adjudicaron individualmente.

## 10. Propuesta posterior a la revisión

Cuando el investigador termine la adjudicación:

1. validar vocabulario, justificación y ausencia de decisiones pendientes no autorizadas;
2. añadir como aristas únicamente los pares marcados `group`;
3. combinar esas aristas con los grupos actuales mediante componentes conectados;
4. detener el proceso ante cualquier componente con etiquetas distintas;
5. generar nuevos `group_id` estables desde sus `record_id`;
6. registrar pares `separate` y `pending` en el nuevo manifiesto;
7. regenerar 70/15/15 mediante separación estratificada por grupos y semilla 42;
8. comprobar cero grupos compartidos y documentar las desviaciones de proporción;
9. publicar una nueva versión derivada sin sobrescribir el corpus actual.

Esta propuesta no se ejecutó en esta tarea.

## 11. Decisiones pendientes del investigador

- Adjudicar cada uno de los 142 pares como `group`, `separate` o `pending`.
- Definir si un `pending` puede permanecer en conjuntos distintos o debe forzar agrupación conservadora/exclusión temporal del experimento.
- Aprobar la revisión posterior de los 183 pares no críticos.
- Aprobar el protocolo de actualización y la nueva partición antes de construir una nueva versión del corpus.
