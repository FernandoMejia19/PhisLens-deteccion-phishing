# RF-004 — Random Forest, fase 2

## 1. Identificación

Fecha UTC: 2026-12-17T21:52:48.675053+00:00. Campaña: 20261217T215104Z-f6ded687. MLflow run: ae2e349a91e844f8880a4ce592f577c4.
Dataset: phishing_master_binary_es.csv, versión spanish_content_filter_v1.
SHA-256: `41655cc8ce75c46f10f526c5e089a742b7fe652d98858bae705fd0cba4fdeaeb`. Modelo: `00f02e8a8b14c94741ab8e5cc3afbb85eff66efa2037b955c41a6206fe772400`.
Split: train=5631, validation=1208; test no utilizado. Semilla: 42.

## 2. Objetivo

Reducir falsos positivos manteniendo detección competitiva y la representación original de B3.

## 3. Hipótesis

Duplicar el mínimo de hoja de 2 a 4 puede suavizar probabilidades espurias.

Evidencia disponible antes de ejecutar: ver `prior_evidence.json`.

## 4. Configuración

Cambios respecto a B3: `{"min_samples_leaf": 4}`.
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
  "min_samples_leaf": 4,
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
Tiempo fit de esta ejecución: 14.6392 s.
En análisis de umbral no se reentrena; tiempo predict corresponde a probabilidades cacheadas del padre.

## 5. Resultados

| partition | accuracy | precision | recall | f1 | ap | tn | fp | fn | tp | fpr | fnr | prediction_seconds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | 0.983662 | 0.999077 | 0.980077 | 0.989486 | 0.999803 | 1210 | 4 | 88 | 4329 | 0.003295 | 0.019923 | 7.298844 |
| validation | 0.961093 | 0.980749 | 0.969345 | 0.975013 | 0.997836 | 244 | 18 | 29 | 917 | 0.068702 | 0.030655 | 1.419387 |

## 6. Análisis de errores

```json
{
  "false_positives": {
    "count": 18,
    "by_source": {
      "spaphish_v5": 9,
      "spearphishmx_v1": 9
    },
    "by_channel": {
      "email": 18
    },
    "median_length": 555.5,
    "with_url": 9
  },
  "false_negatives": {
    "count": 29,
    "by_source": {
      "spaphish_v5": 20,
      "spearphishmx_v1": 9
    },
    "by_channel": {
      "email": 29
    },
    "median_length": 803.0,
    "with_url": 21
  }
}
```

Patrones descriptivos por fuente, canal, longitud y URLs; no constituyen revisión semántica de etiquetas.
CSV sin cuerpos, asuntos ni datos de contacto. Ver `subgroups.csv` y curvas PNG.

## 7. Comparación con B3

| metric | value | baseline | delta | historical_B3 |
| --- | --- | --- | --- | --- |
| accuracy | 0.961093 | 0.967715 | -0.006623 | 0.967715 |
| precision | 0.980749 | 0.979894 | 0.000854 | 0.979894 |
| recall | 0.969345 | 0.978858 | -0.009514 | 0.978858 |
| f1 | 0.975013 | 0.979376 | -0.004363 | 0.979376 |
| ap | 0.997836 | 0.998104 | -0.000268 | 0.998104 |
| fp | 18 | 19 | -1 | 19.000000 |
| fn | 29 | 20 | 9 | 20.000000 |
| fpr | 0.068702 | 0.072519 | -0.003817 |  |
| fnr | 0.030655 | 0.021142 | 0.009514 |  |

Baseline: reproducción de esta campaña; columna historical_B3: resultados publicados, no una nueva evaluación.

## 8. Interpretación

Observado en validation: FP -1, FN +9, precision +0.000854, recall -0.009514. Brecha F1 train-validation: 0.014472.
Posible explicación: Duplicar el mínimo de hoja de 2 a 4 puede suavizar probabilidades espurias. La hipótesis no prueba causalidad ni generalización externa.
La validación ya fue utilizada históricamente; una búsqueda adaptativa puede sobreajustarla.

## 9. Decisión

Descartado por criterios. Motivos: recall por debajo del piso, F1 por debajo del piso
La menor cantidad de FP no basta si aumentan demasiado los FN.

## 10. Próximo experimento

No combinar esta configuración automáticamente; comparar otras intervenciones y sus compromisos.
Ningún artefacto se promueve a producción; continúa pendiente la validación externa.
