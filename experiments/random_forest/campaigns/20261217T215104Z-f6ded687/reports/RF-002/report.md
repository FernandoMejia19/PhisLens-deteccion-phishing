# RF-002 — Random Forest, fase 2

## 1. Identificación

Fecha UTC: 2026-12-17T21:51:58.516261+00:00. Campaña: 20261217T215104Z-f6ded687. MLflow run: bdb1b0a76147404887570709ddfc7cbe.
Dataset: phishing_master_binary_es.csv, versión spanish_content_filter_v1.
SHA-256: `41655cc8ce75c46f10f526c5e089a742b7fe652d98858bae705fd0cba4fdeaeb`. Modelo: `6de9795d5371e1419b0d421e88391c52bc1ddd3129511d0db67979c1b9d74500`.
Split: train=5631, validation=1208; test no utilizado. Semilla: 42.

## 2. Objetivo

Reducir falsos positivos manteniendo detección competitiva y la representación original de B3.

## 3. Hipótesis

Limitar profundidad de 35 a 20 puede reducir ajuste a peculiaridades del corpus.

Evidencia disponible antes de ejecutar: ver `prior_evidence.json`.

## 4. Configuración

Cambios respecto a B3: `{"max_depth": 20}`.
Umbral: 0.5 (clase positiva si p > umbral; empate en clase 0).
Modelo reutilizado de: entrenamiento nuevo.
Hiperparámetros completos de Random Forest:

```json
{
  "bootstrap": true,
  "ccp_alpha": 0.0,
  "class_weight": "balanced_subsample",
  "criterion": "gini",
  "max_depth": 20,
  "max_features": "sqrt",
  "max_leaf_nodes": null,
  "max_samples": null,
  "min_impurity_decrease": 0.0,
  "min_samples_leaf": 2,
  "min_samples_split": 2,
  "min_weight_fraction_leaf": 0.0,
  "monotonic_cst": null,
  "n_estimators": 300,
  "n_jobs": 2,
  "oob_score": false,
  "random_state": 42,
  "verbose": 0,
  "warm_start": false
}
```

TF-IDF y procesamiento completos: `parameters.json`. Configuración de campaña: `provenance.json`.
Tiempo fit de esta ejecución: 15.3461 s.
En análisis de umbral no se reentrena; tiempo predict corresponde a probabilidades cacheadas del padre.

## 5. Resultados

| partition | accuracy | precision | recall | f1 | ap | tn | fp | fn | tp | fpr | fnr | prediction_seconds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | 0.992719 | 0.999543 | 0.991170 | 0.995339 | 0.999984 | 1212 | 2 | 39 | 4378 | 0.001647 | 0.008830 | 6.407090 |
| validation | 0.965232 | 0.978814 | 0.976744 | 0.977778 | 0.998036 | 242 | 20 | 22 | 924 | 0.076336 | 0.023256 | 1.516390 |

## 6. Análisis de errores

```json
{
  "false_positives": {
    "count": 20,
    "by_source": {
      "spaphish_v5": 10,
      "spearphishmx_v1": 10
    },
    "by_channel": {
      "email": 20
    },
    "median_length": 538.5,
    "with_url": 11
  },
  "false_negatives": {
    "count": 22,
    "by_source": {
      "spaphish_v5": 15,
      "spearphishmx_v1": 7
    },
    "by_channel": {
      "email": 22
    },
    "median_length": 759.0,
    "with_url": 16
  }
}
```

Patrones descriptivos por fuente, canal, longitud y URLs; no constituyen revisión semántica de etiquetas.
CSV sin cuerpos, asuntos ni datos de contacto. Ver `subgroups.csv` y curvas PNG.

## 7. Comparación con B3

| metric | value | baseline | delta | historical_B3 |
| --- | --- | --- | --- | --- |
| accuracy | 0.965232 | 0.967715 | -0.002483 | 0.967715 |
| precision | 0.978814 | 0.979894 | -0.001081 | 0.979894 |
| recall | 0.976744 | 0.978858 | -0.002114 | 0.978858 |
| f1 | 0.977778 | 0.979376 | -0.001598 | 0.979376 |
| ap | 0.998036 | 0.998104 | -0.000068 | 0.998104 |
| fp | 20 | 19 | 1 | 19.000000 |
| fn | 22 | 20 | 2 | 20.000000 |
| fpr | 0.076336 | 0.072519 | 0.003817 |  |
| fnr | 0.023256 | 0.021142 | 0.002114 |  |

Baseline: reproducción de esta campaña; columna historical_B3: resultados publicados, no una nueva evaluación.

## 8. Interpretación

Observado en validation: FP +1, FN +2, precision -0.001081, recall -0.002114. Brecha F1 train-validation: 0.017562.
Posible explicación: Limitar profundidad de 35 a 20 puede reducir ajuste a peculiaridades del corpus. La hipótesis no prueba causalidad ni generalización externa.
La validación ya fue utilizada históricamente; una búsqueda adaptativa puede sobreajustarla.

## 9. Decisión

Descartado por criterios. Motivos: precision inferior a B3, reducción de FP insuficiente
La menor cantidad de FP no basta si aumentan demasiado los FN.

## 10. Próximo experimento

No combinar esta configuración automáticamente; comparar otras intervenciones y sus compromisos.
Ningún artefacto se promueve a producción; continúa pendiente la validación externa.
