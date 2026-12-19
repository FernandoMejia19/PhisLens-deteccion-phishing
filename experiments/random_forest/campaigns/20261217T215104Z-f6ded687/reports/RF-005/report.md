# RF-005 — Random Forest, fase 3

## 1. Identificación

Fecha UTC: 2026-12-17T21:53:18.145320+00:00. Campaña: 20261217T215104Z-f6ded687. MLflow run: b13217f759e34239b573c8a220c7b434.
Dataset: phishing_master_binary_es.csv, versión spanish_content_filter_v1.
SHA-256: `41655cc8ce75c46f10f526c5e089a742b7fe652d98858bae705fd0cba4fdeaeb`. Modelo: `cd8a289933d23866bdb8429d69475e1b682b11994f1b71e75cf2779e2cd7c4e7`.
Split: train=5631, validation=1208; test no utilizado. Semilla: 42.

## 2. Objetivo

Reducir falsos positivos manteniendo detección competitiva y la representación original de B3.

## 3. Hipótesis

Aumentar árboles de 300 a 450 puede reducir variabilidad del ensemble.

Evidencia disponible antes de ejecutar: ver `prior_evidence.json`.

## 4. Configuración

Cambios respecto a B3: `{"n_estimators": 450}`.
Umbral: 0.5 (clase positiva si p > umbral; empate en clase 0).
Modelo reutilizado de: entrenamiento nuevo.
Hiperparámetros completos de Random Forest:

```json
{
  "bootstrap": true,
  "ccp_alpha": 0.0,
  "class_weight": "balanced_subsample",
  "criterion": "gini",
  "max_depth": 35,
  "max_features": "sqrt",
  "max_leaf_nodes": null,
  "max_samples": null,
  "min_impurity_decrease": 0.0,
  "min_samples_leaf": 2,
  "min_samples_split": 2,
  "min_weight_fraction_leaf": 0.0,
  "monotonic_cst": null,
  "n_estimators": 450,
  "n_jobs": 2,
  "oob_score": false,
  "random_state": 42,
  "verbose": 0,
  "warm_start": false
}
```

TF-IDF y procesamiento completos: `parameters.json`. Configuración de campaña: `provenance.json`.
Tiempo fit de esta ejecución: 19.1388 s.
En análisis de umbral no se reentrena; tiempo predict corresponde a probabilidades cacheadas del padre.

## 5. Resultados

| partition | accuracy | precision | recall | f1 | ap | tn | fp | fn | tp | fpr | fnr | prediction_seconds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | 0.995383 | 0.999772 | 0.994340 | 0.997049 | 0.999991 | 1213 | 1 | 25 | 4392 | 0.000824 | 0.005660 | 6.864416 |
| validation | 0.966060 | 0.977825 | 0.978858 | 0.978341 | 0.998064 | 241 | 21 | 20 | 926 | 0.080153 | 0.021142 | 1.380599 |

## 6. Análisis de errores

```json
{
  "false_positives": {
    "count": 21,
    "by_source": {
      "spaphish_v5": 12,
      "spearphishmx_v1": 9
    },
    "by_channel": {
      "email": 21
    },
    "median_length": 614.0,
    "with_url": 12
  },
  "false_negatives": {
    "count": 20,
    "by_source": {
      "spaphish_v5": 14,
      "spearphishmx_v1": 6
    },
    "by_channel": {
      "email": 20
    },
    "median_length": 770.5,
    "with_url": 15
  }
}
```

Patrones descriptivos por fuente, canal, longitud y URLs; no constituyen revisión semántica de etiquetas.
CSV sin cuerpos, asuntos ni datos de contacto. Ver `subgroups.csv` y curvas PNG.

## 7. Comparación con B3

| metric | value | baseline | delta | historical_B3 |
| --- | --- | --- | --- | --- |
| accuracy | 0.966060 | 0.967715 | -0.001656 | 0.967715 |
| precision | 0.977825 | 0.979894 | -0.002069 | 0.979894 |
| recall | 0.978858 | 0.978858 | 0.000000 | 0.978858 |
| f1 | 0.978341 | 0.979376 | -0.001035 | 0.979376 |
| ap | 0.998064 | 0.998104 | -0.000040 | 0.998104 |
| fp | 21 | 19 | 2 | 19.000000 |
| fn | 20 | 20 | 0 | 20.000000 |
| fpr | 0.080153 | 0.072519 | 0.007634 |  |
| fnr | 0.021142 | 0.021142 | 0.000000 |  |

Baseline: reproducción de esta campaña; columna historical_B3: resultados publicados, no una nueva evaluación.

## 8. Interpretación

Observado en validation: FP +2, FN +0, precision -0.002069, recall +0.000000. Brecha F1 train-validation: 0.018708.
Posible explicación: Aumentar árboles de 300 a 450 puede reducir variabilidad del ensemble. La hipótesis no prueba causalidad ni generalización externa.
La validación ya fue utilizada históricamente; una búsqueda adaptativa puede sobreajustarla.

## 9. Decisión

Descartado por criterios. Motivos: precision inferior a B3, reducción de FP insuficiente
La menor cantidad de FP no basta si aumentan demasiado los FN.

## 10. Próximo experimento

No combinar esta configuración automáticamente; comparar otras intervenciones y sus compromisos.
Ningún artefacto se promueve a producción; continúa pendiente la validación externa.
