# Revisión técnica final de la infraestructura de validación externa

Fecha: 10 de diciembre de 2026.

## 1. Resumen de la revisión

Se realizó una revisión independiente y de solo lectura de la infraestructura preparada para el piloto externo. No se
incorporaron mensajes, no se ejecutó la evaluación externa, no se deserializó B3 y no se modificaron código, esquema,
plantilla, datasets, particiones ni preprocesamiento. El único archivo creado durante esta revisión es este informe.

El flujo ejecutable basado en `audit_external.py` y `validation_lib/schema.py` aplica las reglas esenciales de
etiquetado, revisores, evidencia, elegibilidad, hashes y duplicados. La auditoría está aislada del cargador del modelo y
puede procesar una plantilla vacía.

Se encontraron diferencias entre el JSON Schema y el validador Python. El JSON coincide en campos, nulabilidad básica
y vocabularios, pero no expresa todas las reglas cruzadas entre revisores ni la prohibición de usar B3 como evidencia.
Por ello el JSON Schema no es suficiente como único control de entrada: para el piloto debe ejecutarse siempre
`audit_external.py`.

## 2. Archivos inspeccionados

Archivos solicitados:

1. `reportes/IMPLEMENTACION_ESQUEMA_PILOTO.md`.
2. `esquema/DICCIONARIO_DATOS.md`.
3. `esquema/corpus_external_template.csv`.
4. `esquema/external_corpus.schema.json`.
5. `PROTOCOLO_OCR.md`.
6. `audit_external.py`.
7. `validation_lib/audit.py`.
8. `tests/test_external_validation_infrastructure.py`.
9. `resultados-auditoria/STATUS_AUDITORIA.json`.

Archivos auxiliares inspeccionados para comprobar el comportamiento real:

- `validation_lib/schema.py`.
- `validation_lib/preprocessing.py`.
- `candidate/candidate_lock.json`.
- `tests/test_robustness_generalization.py`, únicamente para determinar si la suite completa cargaría B3.

## 3. Tabla de verificaciones

| Área | Verificación | Estado | Evidencia concreta |
| --- | --- | --- | --- |
| A | Campos del CSV, Python y JSON | APROBADO | La comparación automática produjo diferencias vacías entre la cabecera, `REQUIRED_COLUMNS` y `required`. |
| A | Vocabularios | APROBADO | Los conjuntos de canal, captura, ataque, procedencia, estado y evidencia coinciden entre `schema.py` y el JSON. |
| A | Nulabilidad de la etiqueta final | APROBADO | `schema.py:165-179` y el primer condicional del JSON permiten 0/1 solo en `verified`; una prueba JSON rechazó `pending` con etiqueta 1. |
| A | Exclusión de estados no verificados | APROBADO | `schema.py:262-268` exige estado `verified`, etiqueta válida, entrada lista y ausencia de errores. La prueba de `pending` y `ambiguous` confirmó `evaluation_eligible=false`. |
| A | Reglas completas en JSON Schema | OBSERVACIÓN | El JSON aceptó un registro `verified` con revisores discrepantes y aceptó `label_verification_method="prediction B3"`; Python los rechaza. |
| B | Un revisor | APROBADO | Comprobación temporal: estado `valid` y `evaluation_eligible=true`; prueba base en `test_verified_record_requires_human_evidence_and_becomes_eligible`. |
| B | Dos revisores coincidentes | APROBADO | Comprobación temporal: dos etiquetas 1, estado `verified` y etiqueta final 1 produjeron registro válido y elegible. |
| B | Dos revisores discrepantes | APROBADO | `schema.py:188-201`; `ambiguous` con etiqueta final vacía fue válido y no elegible. El mismo desacuerdo marcado `verified` fue rechazado con `unresolved_disagreement`. |
| B | Prohibición de B3 como etiqueta | APROBADO | `schema.py:40-43` y `181-186`; la prueba con método `prediction B3` produjo `model_used_as_label_evidence`. |
| C | Imports de la auditoría | APROBADO | `audit_external.py` solo importa biblioteca estándar, pandas y `validation_lib.audit`. `audit.py` solo importa pandas, `preprocessing` y `schema`; no importa `candidate`, evaluator, Joblib ni sklearn. |
| C | Ausencia de inferencia | APROBADO | No existe llamada a `predict`, `predict_proba` o `joblib.load` en los dos módulos de auditoría. La prueba estática también lo comprueba. |
| C | Ausencia de métricas | APROBADO | `audit.py:118-171` solo genera auditorías, resumen y estado. La prueba comprobó que no aparecen `metricas.csv` ni `predicciones.csv`. |
| C | Corpus vacío | APROBADO | `schema.py:101-103` devuelve `pending`; `STATUS_AUDITORIA.json` registra `model_loaded=false`, `predictions_calculated=false` y `metrics_calculated=false`. |
| D | Resolución bajo `evidence-root` | APROBADO | `audit.py:69` resuelve la raíz y `94-98` resuelve la captura y exige que permanezca dentro de ella. |
| D | Evidencia inexistente | APROBADO | Comprobación temporal: una referencia ausente produjo estado `blocked` y código `capture_not_found`. |
| D | SHA-256 | APROBADO | `audit.py:21-26` calcula SHA-256 por bloques y `103-106` compara sin distinguir mayúsculas. Hash correcto aprobado; hash incorrecto produjo `capture_hash_mismatch`. |
| D | Escape del directorio | APROBADO | `audit.py:87-99` rechaza rutas absolutas, unidades, `..` y escapes después de `resolve`. La prueba temporal con `../escape.png` produjo `unsafe_capture_reference`. |
| D | Separación de textos | APROBADO | Diccionario y protocolo separan `text_original`, `reference_transcription` y `text_ocr`; `audit.py:35-41` audita la transcripción de imágenes y OCR como variantes distintas. |
| E | Hash exacto | APROBADO | `preprocessing.py:69-74` crea `exact_group_id` y SHA-256 del contenido combinado. La coincidencia con una fila real del maestro produjo un match exacto. |
| E | Duplicado normalizado | APROBADO | `preprocessing.py:54-61` normaliza Unicode, mayúsculas, espacios, URL, correo, teléfono y números. Dos textos con URLs/números distintos produjeron `internal_related_duplicate=true` y no duplicado exacto. |
| E | Duplicados internos | APROBADO | `audit.py:56-63`; la prueba unitaria con dos IDs y el mismo mensaje produjo estado `blocked`. |
| E | Coincidencias históricas | APROBADO | `audit.py:29-32` carga hashes del maestro y `50-51` cuenta coincidencias. Una fila reconstruida del maestro produjo `master_exact_matches=1`, `master_related_matches=1` y estado `blocked`. |
| E | Independencia semántica | OBSERVACIÓN | El mecanismo no detecta de forma general paráfrasis, traducciones, recortes ni capturas parciales. La documentación lo reconoce y no debe afirmarse independencia semántica. |
| F | SHA-256 de B3 | APROBADO | Hash calculado directamente sobre el Joblib: `7a78487a2ee1e495096001bd8f810e900815b45c6df32defd991f99377545a99`, igual al lock. |
| F | Umbral y clase positiva | APROBADO | `candidate_lock.json`: umbral `0.5`, clase positiva `1`. |
| F | Datos y particiones históricas | APROBADO | `git diff --name-only` no mostró cambios en dataset maestro, splits ni modelos de robustez. |
| Pruebas | Suite específica | APROBADO | `13 passed in 4.51s`. No se cargó el Joblib. |
| Pruebas | Suite completa en esta revisión | OBSERVACIÓN | No se repitió: `tests/test_robustness_generalization.py:59` usa `joblib.load` sobre B3, lo que contradice la restricción de no cargar el candidato. El informe de implementación conserva el resultado previo de 46 pruebas, pero esta revisión no lo reproduce. |

## 4. Evidencia de comportamiento adicional

Las comprobaciones negativas se ejecutaron con registros sintéticos temporales fuera del corpus y sin persistirlos en
el repositorio:

| Caso | Resultado observado |
| --- | --- |
| Captura inexistente | `blocked`, `capture_not_found`. |
| Ruta `../escape.png` | `blocked`, `unsafe_capture_reference`. |
| Archivo existente con hash incorrecto | `blocked`, `capture_hash_mismatch`. |
| Dos mensajes equivalentes tras normalizar URL y números | `blocked`, duplicado relacionado interno. |
| Mensaje reconstruido desde el dataset maestro | `blocked`, una coincidencia exacta y una relacionada. |
| Un revisor con evidencia completa | válido y elegible. |
| Dos revisores coincidentes | válido y elegible. |
| Dos revisores discrepantes con estado `ambiguous` | válido y no elegible. |
| Dos revisores discrepantes con estado `verified` | inválido. |

La comparación automática confirmó que los 33 campos de la plantilla coinciden con los campos requeridos por Python y
por el JSON Schema, y que no quedan diferencias en los vocabularios controlados.

## 5. Defectos encontrados

### D1. El JSON Schema no contiene todas las reglas semánticas

Severidad: media.

El JSON Schema valida estructura, tipos y varias condiciones, pero acepta al menos:

- `verified` con segundo revisor discrepante;
- un método de etiquetado denominado `prediction B3`;
- un segundo dictamen incompatible con la resolución final, siempre que cumpla los tipos básicos.

El validador Python rechaza correctamente estos casos. El defecto aparece si otro consumidor interpreta el JSON como
contrato completo o evita `audit_external.py`.

### D2. Inconsistencia menor sobre `attack_type`

Severidad: baja.

El diccionario lo describe como una “descripción opcional”, pero la columna es obligatoria y Python exige un valor. La
intención real parece ser “obligatorio, con `unknown` cuando no se conoce”.

### D3. Validación temporal menos estricta en Python

Severidad: baja.

`valid_datetime` usa `datetime.fromisoformat`, que puede aceptar una fecha sin hora, mientras el JSON declara
`date-time`. Además, los formatos de JSON Schema solo se aplican si el consumidor habilita un comprobador de formato.

### D4. Cobertura incompleta de regresión

Severidad: baja.

Las pruebas versionadas cubren hash correcto, duplicado exacto interno, estados y aislamiento, pero no contienen casos
específicos para archivo ausente, hash incorrecto, escape de ruta, duplicado normalizado, coincidencia con el maestro o
acuerdo de dos revisores. Todos esos comportamientos se comprobaron manualmente en esta revisión, pero podrían sufrir
regresiones futuras sin ser detectadas por la suite específica.

## 6. Riesgos que permanecen

- La normalización no demuestra independencia semántica. Paráfrasis, traducciones, fragmentos y capturas parciales
  pueden pasar la auditoría.
- Una procedencia marcada `unknown` necesita revisión documental; aprobar hashes no demuestra que la fuente sea
  independiente.
- `status=passed` significa que la auditoría técnica pasó, no que existan registros elegibles ni que B3 esté validado.
  Debe revisarse `evaluation_eligible_records`.
- Si se omite `--evidence-root`, las capturas quedan en `review_required`; su hash declarado no se comprueba contra un
  archivo físico.
- La detección de datos sensibles en referencias es heurística y no garantiza encontrar todos los teléfonos, secretos
  o URLs privadas.
- El archivo maestro es una dependencia local fija. Si falta o cambia sin trazabilidad, la comprobación histórica no
  podrá considerarse reproducible.

## 7. Recomendaciones

Antes de una validación externa formal:

1. Tratar `audit_external.py` como entrada obligatoria; no aceptar registros basándose únicamente en el JSON Schema.
2. Incorporar las reglas cruzadas de revisores y método de etiquetado al contrato formal, o declarar expresamente que
   el JSON es solo estructural y que Python es normativo.
3. Corregir la descripción de `attack_type` a “obligatorio; usar `unknown`”.
4. Alinear la validación de fechas y horas entre JSON y Python.
5. Convertir las comprobaciones negativas realizadas aquí en pruebas unitarias versionadas.
6. Para toda captura piloto, proporcionar `--evidence-root` y exigir `capture_hash_verified`.
7. Revisar manualmente procedencia y posibles equivalencias semánticas antes de aceptar independencia.
8. Mantener los primeros 5 a 10 ejemplos fuera de evaluación y métricas; usarlos solo para probar recopilación y
   auditoría.

## 8. Veredicto final

**APTO PARA PILOTO**, con la condición operativa de que todos los registros se procesen mediante
`audit_external.py` y se revisen sus salidas antes de cualquier evaluación.

Este veredicto autoriza únicamente la comprobación del proceso con pocos ejemplos y evidencias privadas. No valida el
rendimiento de B3, no autoriza inferencia ni métricas, y no demuestra independencia semántica. El JSON Schema por sí
solo no constituye una barrera suficiente hasta resolver o documentar el defecto D1.
