# Experimentos controlados de Random Forest

Investigación separada del backend y de B3. No reemplaza modelos ni cambia datasets.
MLflow 3.18.2; Python y dependencias del candidato congelado se verifican antes de entrenar.

## Ejecutar desde PowerShell

Todos los comandos se ejecutan desde la raíz de PhisLens.

```powershell
# Instalación específica, respetando las restricciones del proyecto.
.\.venv\Scripts\python.exe -m pip install -r .\experiments\random_forest\requirements.txt
.\.venv\Scripts\python.exe -m pip check

# Pruebas metodológicas y de integración con MLflow (sin entrenar la campaña).
.\.venv\Scripts\python.exe -m pytest tests/test_rf_optimization.py -q

# Campaña completa y acotada: hasta 11 modelos y 25 ejecuciones con el diseño inicial.
.\.venv\Scripts\python.exe -m experiments.random_forest.runner --n-jobs 2 --max-models 12 --max-runs 32 --max-seconds 1800

# Recuperar todos los modelos desde MLflow, consultar parámetros y métricas,
# reproducir predicciones y volver a entrenar el baseline para comprobar reproducibilidad.
.\.venv\Scripts\python.exe -m experiments.random_forest.verify --campaign latest --refit-baseline
```

Cada ejecución crea `campaigns/<fechaUTC>-<uuid>/`; nunca se reutiliza un directorio.
El comando imprime su ruta. `latest` se refiere a la campaña más reciente, incluso
si falló; para evitar ambigüedad se puede pasar la ruta concreta con `--campaign`.
No se recrean automáticamente campañas fallidas ni se eliminan sus evidencias.

## Consultar resultados

```powershell
$campaign = Get-ChildItem .\experiments\random_forest\campaigns -Directory | Sort-Object Name -Descending | Select-Object -First 1
Get-Content (Join-Path $campaign.FullName 'status.json')
Get-Content (Join-Path $campaign.FullName 'comparisons\comparison_report.md')
Import-Csv (Join-Path $campaign.FullName 'comparisons\experiments_summary.csv') |
    Format-Table id, phase, threshold, precision, recall, f1, fp, fn, decision

# Abrir la interfaz local; mantener esta terminal abierta, Ctrl+C para detener.
.\.venv\Scripts\python.exe -m mlflow ui --backend-store-uri sqlite:///experiments/random_forest/mlflow.db --host 127.0.0.1 --port 5000
```

Visitar [MLflow local](http://127.0.0.1:5000). Los experimentos `PhisLens_RF_*`
agrupan las fases; el tag `campaign` permite filtrar una campaña. Los registros
persisten en `experiments/random_forest/mlflow.db`; artefactos en `mlartifacts/`.
Se usa SQLite siguiendo la [documentación de MLflow](https://mlflow.org/docs/latest/ml/tracking/tutorials/local-database/).
No hace falta iniciar el servidor para entrenar o verificar: el cliente usa la base local.
Si se configura `--tracking-uri`, usar esa misma URI al abrir la interfaz.

En cada `reports/RF-xxx/` se encuentran reporte, métricas, parámetros, trazabilidad,
evidencia previa, matrices/curvas, errores anonimizados, pipeline y clasificador.
El pipeline Joblib incluye el preprocesamiento ajustado, selector y Random Forest;
el umbral seleccionado está en el reporte/lock y debe aplicarse a `predict_proba`.
`predict()` del pipeline conserva el umbral interno estándar de sklearn.
La recuperación soportada es `verify`, que importa el adaptador de las clases
originales antes de deserializar y comprueba hash y predicciones.

Los reportes quedan disponibles para versionar; modelos, probabilidades y almacenamiento
MLflow se excluyen de Git. Conservar/copiar la campaña y almacenamiento local si se
necesita trasladar modelos a otra máquina. Las ubicaciones de artefactos MLflow son
absolutas a esta instalación. No hay publicación ni Model Registry automático.

## Evaluación final separada

Solo una campaña completa con una mejora satisfactoria genera `candidate_lock.json`.
Después de verificarla, puede evaluarse **una vez**, sin cambios ni reentrenamiento:

```powershell
$campaign = Get-ChildItem .\experiments\random_forest\campaigns -Directory | Sort-Object Name -Descending | Select-Object -First 1
.\.venv\Scripts\python.exe -m experiments.random_forest.final_test --campaign $campaign.FullName
Get-Content (Join-Path $campaign.FullName 'final_test\report.md')
```

El directorio `final_test` se crea atómicamente antes de leer test e impide repetir
la evaluación, incluso si falló. Investigar un fallo conservando sus evidencias;
no borrar el directorio para ajustar y reevaluar. No usar los resultados finales
para elegir nuevas configuraciones sobre el mismo test. La validación externa sigue pendiente.

## Metodología y límites

- Maestro español `spanish_content_filter_v1`, 8042 registros. Train 5631,
  validation 1208, test 1203. Semilla 42; splits originales de 20 pliegues agrupados
  (14/3/3). No se generan nuevos folds ni se hace CV sobre train+validation+test.
- Se verifican hashes históricos, IDs, cobertura del maestro y grupos disjuntos
  usando las asignaciones originales. Del maestro solo se leen IDs/grupos; de
  test solo se calcula el hash durante optimización. El ejecutor no carga su CSV.
- B3: palabras (1,2), caracteres char_wb (3,5), 12000 variables por rama,
  MaxAbsScaler estructural y SelectKBest chi2 de 2000 variables. Se reutilizan
  constructores originales y se ajusta cada pipeline exclusivamente con train.
- Baseline: 300 árboles, profundidad 35, hoja mínima 2, sqrt,
  balanced_subsample y todos los defaults efectivos extraídos del constructor y
  contrastados con el modelo congelado. `n_jobs` cambia solo el paralelismo.
- Se exige reproducir probabilidades congeladas y métricas históricas con tolerancia
  absoluta 1e-12; un desacuerdo aborta la campaña y conserva el error.
- Fase 2: profundidad 20, split mínimo 8, hoja mínima 4; cada intervención separada.
- Fase 3: 450 árboles, max_features=0.1, bootstrap=False; cada intervención separada.
- Fase 4: class_weight=None y balanced frente a balanced_subsample.
- Interacción a interpretar: en sklearn 1.9.1, `balanced_subsample` con
  `bootstrap=False` equivale a pesos globales `balanced` (ver `_forest.py`,
  `_validate_y_class_weight`). Por tanto, esa intervención cambia el remuestreo y
  también la forma efectiva de ponderar; su efecto no debe atribuirse solo a diversidad.
- Fase 5: hasta dos combinaciones de dos intervenciones que individualmente cumplen
  criterios; si no hay suficientes mejoras, se documenta y se omite la fase.
- Fase 6: probabilidades del baseline y del mejor modelo entrenado elegible; umbrales
  0.30, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70. El 0.50 ya registrado no se duplica.
  Cada alternativa tiene su run, reporte y artefactos; no se reentrena.
- Criterios iniciales: al menos 1 FP menos, precision no inferior, pérdida de recall
  <=0.005, pérdida de F1 <=0.002, brecha F1 train-validation <=0.05 y aumento de brecha
  <=0.01. Son decisiones experimentales configurables, no garantías de producción.
  Orden entre elegibles: FP ascendente, precision/recall/F1 descendentes, ID estable.
  Si nadie cumple, no hay ganador. Una campaña truncada no congela candidato.
- `--max-runs`, `--max-models`, `--n-jobs`, `--max-seconds` limitan recursos. El tiempo
  se verifica entre ejecuciones; no interrumpe un fit ya iniciado. `n_jobs` debe ser
  positivo y explícito. No hay concurrencia entre experimentos ni búsqueda ilimitada.
  La memoria no tiene un límite duro; el diseño no amplía las características de B3.
- `--recall-drop`, `--f1-drop`, `--max-gap`, `--gap-increase`, `--min-fp-reduction` y
  `--thresholds` configuran selección. Fijarlos antes de observar la campaña.
- Los tiempos fit incluyen la vectorización y selección para cada modelo. Umbrales
  tienen fit=0 y tiempo predict del padre cacheado, sin presentarlo como nueva inferencia.
- Validation está reutilizada y los holdouts históricos por fuente pudieron incluir
  miembros del test original. Test no es universalmente inédito. Solo una evaluación
  externa independiente puede resolver esas limitaciones de generalización.

## Arquitectura

| Módulo | Responsabilidad |
| --- | --- |
| config.py | Rutas y límites configurables |
| original.py | Adaptación de constructores B3 y allowlist de características |
| data.py | Integridad, grupos, versiones y trazabilidad |
| runner.py | Orquestación, aislamiento y conservación de fallos |
| search.py | Hipótesis, decisiones, combinaciones y criterios |
| evaluator.py | Probabilidades y métricas reutilizables |
| error_analysis.py | Errores sin texto ni contactos y subgrupos |
| mlflow_logger.py | Parámetros, métricas y artefactos en MLflow |
| report_generator.py | Reportes individuales y figuras |
| comparison.py | Comparación general y evolución |
| verify.py | Recuperación de artefactos y reproducibilidad |
| final_test.py | Evaluación final aislada |

La evaluación, errores, reportes y tracking son independientes del constructor RF;
otro algoritmo puede añadir su constructor y plan de búsqueda sin reescribirlos.
La fase actual implementa únicamente Random Forest.

## Campaña extendida RF-011 a RF-016

La campaña extendida recupera B3/RF-010 de MLflow, conserva las campañas previas y
ajusta nuevos modelos solo con el train original. Usa validation para comparar
modelos y umbrales. RF-016 aplica los mismos tres folds estratificados y agrupados
(`related_group_id`) a B3, RF-010 y al mejor candidato nuevo, dentro de train.
RF-015 combina intervenciones individuales prometedoras solo cuando hay una
hipótesis compatible. RF-014 no reentrena el modelo. El CSV de test no se carga:
solo se compara su SHA-256 con el histórico.

```powershell
# Desde la raíz de PhisLens.
.\.venv\Scripts\python.exe -m pytest tests/test_rf_extension.py tests/test_rf_optimization.py -q
.\.venv\Scripts\python.exe -m experiments.random_forest.extend_runner --max-models 10 --n-jobs 2 --cv-folds 3 --max-seconds 1800

$campaign = Get-ChildItem .\experiments\random_forest\extended_campaigns -Directory |
    Sort-Object Name -Descending | Select-Object -First 1
Get-Content (Join-Path $campaign.FullName 'status.json')
Get-Content (Join-Path $campaign.FullName 'historical_mlflow_audit.json')
Get-Content (Join-Path $campaign.FullName 'comparisons\comparison_report.md')
Import-Csv (Join-Path $campaign.FullName 'comparisons\new_runs.csv') |
    Format-Table id, fp, fn, precision, recall, f1, eligible
Import-Csv (Join-Path $campaign.FullName 'RF-016\fold_metrics.csv') |
    Format-Table fold, model, fp, fn, f1

.\.venv\Scripts\python.exe -m mlflow ui --backend-store-uri sqlite:///experiments/random_forest/mlflow.db --host 127.0.0.1 --port 5000
```

Los archivos `RF-011/` a `RF-016/` tienen reportes y métricas individuales.
`errors/false_positives.csv`, `false_negatives.csv`, `error_transitions.csv`,
distribuciones, patrones léxicos y estadísticas pareadas no contienen texto de
mensajes. Los CSV con texto están en `private_messages/`, excluidos de Git y
MLflow. La comparación usa intervalos descriptivos por bootstrap de grupos y
McNemar exacto; la reutilización de validation impide declararlos prueba
confirmatoria de superioridad. Ninguna campaña reemplaza B3 automáticamente.

## Consolidación y preparación externa

El informe legible, con gráficas y decisiones fase por fase, está en
`consolidation/20261219/REPORTE_GENERAL.md`. La misma carpeta contiene el
manifiesto de hashes/verificación, diagnósticos separados de FP y FN, el estado
de EXT-001 a EXT-005, el procedimiento pareado externo, la propuesta RF futura
y la arquitectura SVM. Para regenerar únicamente hashes, estadísticas y
gráficas desde los artefactos guardados, sin entrenamiento:

```powershell
.\.venv\Scripts\python.exe -m experiments.random_forest.consolidate
```
