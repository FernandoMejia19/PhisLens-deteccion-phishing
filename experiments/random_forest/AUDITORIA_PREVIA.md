# Auditoría previa de experimentación Random Forest

Fecha: 2026-12-17. Estado al realizar la auditoría inicial: **bloqueado por dependencia ausente**.

Actualización: el usuario autorizó instalar MLflow y continuar. Se instaló MLflow
3.18.2 y `pip check` no encontró dependencias incompatibles. El texto siguiente
conserva el diagnóstico inicial; la implementación y los comandos actuales están
en [README.md](README.md), y los resultados nuevos se conservan en `campaigns/`.

## Bloqueo comprobado

El Python de `.venv/Scripts/python.exe` tiene numpy 2.5.4, pandas 3.1.1,
scipy 1.18.1, scikit-learn 1.9.1, joblib 1.6.0, matplotlib 3.11.2 y pytest 9.2.0.
La consulta de distribuciones instaladas confirmó que **MLflow no está instalado**.
Tampoco está declarado en `requirements.txt`.

La sección 13 de la tarea indica: «Si encuentras problemas con el dataset, las
particiones o las dependencias, detente y explica el problema en lugar de producir
resultados metodológicamente incorrectos». Se detiene el trabajo antes de
implementar o entrenar. No se instalaron dependencias ni se modificó el entorno.
No existen ejecuciones nuevas, un candidato nuevo ni resultados de MLflow.

## Dataset y particiones identificados

Rutas relativas a la raíz del repositorio:

- Maestro: `notebooks/dataset-maestro/processed/phishing_master_binary_es.csv`.
- Versión documentada en `processed/manifest_es.json`: `spanish_content_filter_v1`.
- 8.042 registros, 1.737 legítimos y 6.305 phishing; 6.820 grupos según el manifiesto de splits.
- Particiones: `notebooks/modelado-experimental/splits/binary/`.
- Train: 5.631; validation: 1.208; test: 1.203.
- `src/prepare_splits.py` usa `StratifiedGroupKFold(20, shuffle=True, random_state=42)`;
  14 pliegues train, 3 validation y 3 test. Estratifica por etiqueta, fuente y canal.
- Grupo: `related_group_id`; asignaciones persistidas en `split_assignments.csv`.
- El manifiesto declara cero intersecciones de grupos. Esta revisión no repitió
  las comprobaciones fila a fila; deben ser precondición del futuro ejecutor.
- No hay que regenerar los splits ni convertir los 20 pliegues históricos en una
  nueva búsqueda cruzada que incorpore validation/test al entrenamiento.

Hashes SHA-256 recalculados en esta revisión; coinciden con las evidencias históricas:

| Entrada | SHA-256 |
| --- | --- |
| Maestro | `41655cc8ce75c46f10f526c5e089a742b7fe652d98858bae705fd0cba4fdeaeb` |
| Train | `3e81c4dafa105b5a50b6527953b5e6f5c10b0faa7f8a89429c4982abfb9a8568` |
| Validation | `beed8c6f5138de10bf56e96c4b9d405fa75f4ce704bb53f3ce8feba6120fb48c` |
| Test (solo hash, sin leerlo como datos de evaluación) | `b96a9d3ff65d0c179447283ac9050e8f9ce3b33a027d54fbfa2de4ac4f5f0555` |
| B3 | `7a78487a2ee1e495096001bd8f810e900815b45c6df32defd991f99377545a99` |

## Configuración B3 encontrada

Implementación: `notebooks/modelado-experimental/robustez-generalizacion/src/experiments.py`,
funciones `prepare_frame`, `feature_transformer` y `make_pipeline`.
Entrada de ejecución: `robustez-generalizacion/run_experiments.py`.
Artefacto: `robustez-generalizacion/modelos/candidate_for_external_validation.joblib`.
Contrato congelado: `validacion-externa/candidate/candidate_lock.json`.

Texto: `ASUNTO {subject}\nMENSAJE {message}`; nulos convertidos a cadena vacía.
Normalizador de marcadores en modo `raw`.

| Componente | Configuración explícita en el código |
| --- | --- |
| TF-IDF palabras | ngram_range=(1,2), min_df=3, max_df=0.95, max_features=12000 |
| Token pattern palabras | `(?u)\b\w[\w@./:?&%#=-]+\b` |
| TF-IDF caracteres | analyzer=char_wb, ngram_range=(3,5), min_df=3, max_df=0.98, max_features=12000 |
| Ambos TF-IDF | lowercase=True, sublinear_tf=True, norm=l2, dtype=float32 |
| Estructurales | message_length, url_count, special_char_count, urgency_term_count, credential_term_count; MaxAbsScaler |
| Unión | ColumnTransformer, remainder=drop, sparse_threshold=0.2 |
| Selección | SelectKBest(chi2, k=2000), de 24005 variables históricas |
| Random Forest | n_estimators=300, max_depth=35, min_samples_leaf=2, max_features=sqrt, class_weight=balanced_subsample, n_jobs=-1, random_state=42 |
| Decisión congelada | clase positiva=1, umbral=0.5 |

`min_samples_split` y `bootstrap` no se pasan explícitamente en el constructor
original. El futuro ejecutor debe extraer **todos** los valores efectivos con
`get_params()` del pipeline original bajo la versión fijada; no atribuirles valores
históricos sin esa verificación. No se deserializó el modelo en esta revisión.

## Referencia histórica, no reproducción nueva

Fuente: `robustez-generalizacion/metricas/experiment_b_metrics.csv`, fila `b3_word_char`.
Evaluación sobre validation original; entrenamiento con 5631 registros.

| Métrica | B3 histórico |
| --- | ---: |
| Accuracy | 0.9677152318 |
| Precision | 0.9798941799 |
| Recall | 0.9788583510 |
| F1 | 0.9793759915 |
| Average Precision | 0.9981040423 |
| TN / FP / FN / TP | 243 / 19 / 20 / 926 |
| FPR (19/262) | 0.0725190840 |
| FNR (20/946) | 0.0211416490 |
| Tiempo fit registrado, segundos | 10.3702122 |

No se encontró tiempo de predicción ni métricas train en esa tabla; deberán medirse.
No hay reducción de errores que atribuir a este trabajo: se ejecutaron cero experimentos.

## Restricciones y evidencia previa

Se revisaron `auditoria-post-experimental/TRAZABILIDAD.md`,
`auditoria-post-experimental/INFORME_AUDITORIA.md`,
`robustez-generalizacion/reportes/INFORME_TECNICO.md`,
`robustez-generalizacion/reportes/experiment_summary.json` y
`validacion-externa/reportes/REVISION_TECNICA_FINAL.md`.

- Validation ya se utilizó para seleccionar B3; las comparaciones nuevas serán
  evidencia de desarrollo, no evaluación independiente.
- Los experimentos históricos de holdout por fuente utilizaron el maestro completo
  y pudieron incluir miembros de los splits originales. El test original no debe
  describirse como universalmente inédito; queda pendiente validación externa.
- Existen asociaciones entre fuentes, etiquetas y marcadores artificiales; hay
  riesgo de cambio de distribución al aplicar OCR a mensajes reales.
- La falta de evaluación externa y temporal impide promover automáticamente un modelo.
- Mantener entrenamiento exclusivamente en train; selección y umbrales en validation;
  reservar test para un candidato congelado y una evaluación final separada.

## Reutilización y diseño pendiente

Antes de modificar código existente se determinó lo siguiente:

- Reutilizar lectura de splits persistidos, preprocesamiento, normalizador `raw`,
  construcción exacta de B3 y evidencias históricas; no invocar los ejecutores
  históricos completos, porque escriben sus propias salidas y realizan otros experimentos.
- Implementar por separado en `experiments/random_forest/`: configuración y límites,
  validación de hashes y grupos, ejecutor, búsqueda por hipótesis, evaluación,
  errores anonimizados, registro MLflow, reportes y comparaciones.
- Entrenar transformaciones y selector solo con train. Excluir etiquetas y metadatos
  de las características. Verificar configuración efectiva antes del baseline.
- Fases pendientes: baseline, complejidad, ensemble, pesos, combinaciones sustentadas
  por mejoras previas y umbrales sin reentrenamiento.
- Aplicar pisos configurables de recall y F1, control de brecha train-validation y
  comparación de precision/FPR; aceptar explícitamente que no haya un ganador.
- Conservar resultados fallidos, excepciones, hashes, versiones y decisiones.
  Usar directorios e identificadores únicos; preservar B3 y todos los históricos.
- MLflow debe registrar métricas, parámetros y artefactos recuperables, con una
  prueba real de recarga del pipeline y reproducción antes de afirmar éxito.

## Comandos disponibles ahora (PowerShell, raíz del repositorio)

Comprobar el bloqueo:

```powershell
.\.venv\Scripts\python.exe -m pip show mlflow
.\.venv\Scripts\python.exe -m pip check
```

Consultar evidencia histórica y esta auditoría:

```powershell
Import-Csv .\notebooks\modelado-experimental\robustez-generalizacion\metricas\experiment_b_metrics.csv | Where-Object model -eq 'b3_word_char' | Format-List
Get-Content .\experiments\random_forest\AUDITORIA_PREVIA.md
```

La instalación de una versión compatible de MLflow, su verificación y el registro
de la versión resuelta son el siguiente paso al retomar. No se ofrecen comandos
de un runner, una suite nueva o una interfaz MLflow que todavía no existen.
Los comandos `pip show` y `pip check` anteriores se entregan para diagnóstico;
esta revisión comprobó versiones mediante `importlib.metadata`, no ejecutó esos comandos.
