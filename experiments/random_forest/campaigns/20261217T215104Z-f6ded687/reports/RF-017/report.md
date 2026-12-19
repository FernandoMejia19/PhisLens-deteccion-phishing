# RF-017 — Random Forest, fase 6

## 1. Identificación

Fecha UTC: 2026-12-17T21:56:07.814640+00:00. Campaña: 20261217T215104Z-f6ded687. MLflow run: d8c8eee87c674efa981a7b8a8c0b09a7.
Dataset: phishing_master_binary_es.csv, versión spanish_content_filter_v1.
SHA-256: `41655cc8ce75c46f10f526c5e089a742b7fe652d98858bae705fd0cba4fdeaeb`. Modelo: `7a09c8a498240f0b2be188bb82762a65d9ba3ebc91d436dcd1904d560e2d90d9`.
Split: train=5631, validation=1208; test no utilizado. Semilla: 42.

## 2. Objetivo

Reducir falsos positivos manteniendo detección competitiva y la representación original de B3.

## 3. Hipótesis

Reutilizar RF-001; elevar umbral puede reducir FP a costa de FN; reducirlo puede recuperar ataques. Selección solo en validation.

Evidencia disponible antes de ejecutar: ver `prior_evidence.json`.

## 4. Configuración

Cambios respecto a B3: `{}`.
Umbral: 0.7 (clase positiva si p > umbral; empate en clase 0).
Modelo reutilizado de: RF-001.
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
  "n_estimators": 300,
  "n_jobs": 2,
  "oob_score": false,
  "random_state": 42,
  "verbose": 0,
  "warm_start": false
}
```

TF-IDF y procesamiento completos: `parameters.json`. Configuración de campaña: `provenance.json`.
Tiempo fit de esta ejecución: 0.0000 s.
En análisis de umbral no se reentrena; tiempo predict corresponde a probabilidades cacheadas del padre.

## 5. Resultados

| partition | accuracy | precision | recall | f1 | ap | tn | fp | fn | tp | fpr | fnr | prediction_seconds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | 0.979400 | 1.000000 | 0.973738 | 0.986694 | 0.999990 | 1214 | 0 | 116 | 4301 | 0.000000 | 0.026262 | 6.348406 |
| validation | 0.942053 | 0.991031 | 0.934461 | 0.961915 | 0.998104 | 254 | 8 | 62 | 884 | 0.030534 | 0.065539 | 1.374388 |

## 6. Análisis de errores

```json
{
  "false_positives": {
    "count": 8,
    "by_source": {
      "spearphishmx_v1": 7,
      "spaphish_v5": 1
    },
    "by_channel": {
      "email": 8
    },
    "median_length": 570.5,
    "with_url": 2
  },
  "false_negatives": {
    "count": 62,
    "by_source": {
      "spaphish_v5": 40,
      "spearphishmx_v1": 22
    },
    "by_channel": {
      "email": 62
    },
    "median_length": 741.0,
    "with_url": 40
  }
}
```

Patrones descriptivos por fuente, canal, longitud y URLs; no constituyen revisión semántica de etiquetas.
CSV sin cuerpos, asuntos ni datos de contacto. Ver `subgroups.csv` y curvas PNG.

## 7. Comparación con B3

| metric | value | baseline | delta | historical_B3 |
| --- | --- | --- | --- | --- |
| accuracy | 0.942053 | 0.967715 | -0.025662 | 0.967715 |
| precision | 0.991031 | 0.979894 | 0.011137 | 0.979894 |
| recall | 0.934461 | 0.978858 | -0.044397 | 0.978858 |
| f1 | 0.961915 | 0.979376 | -0.017461 | 0.979376 |
| ap | 0.998104 | 0.998104 | 0.000000 | 0.998104 |
| fp | 8 | 19 | -11 | 19.000000 |
| fn | 62 | 20 | 42 | 20.000000 |
| fpr | 0.030534 | 0.072519 | -0.041985 |  |
| fnr | 0.065539 | 0.021142 | 0.044397 |  |

Baseline: reproducción de esta campaña; columna historical_B3: resultados publicados, no una nueva evaluación.

## 8. Interpretación

Observado en validation: FP -11, FN +42, precision +0.011137, recall -0.044397. Brecha F1 train-validation: 0.024779.
Posible explicación: Reutilizar RF-001; elevar umbral puede reducir FP a costa de FN; reducirlo puede recuperar ataques. Selección solo en validation. La hipótesis no prueba causalidad ni generalización externa.
La validación ya fue utilizada históricamente; una búsqueda adaptativa puede sobreajustarla.

## 9. Decisión

Descartado por criterios. Motivos: recall por debajo del piso, F1 por debajo del piso
La menor cantidad de FP no basta si aumentan demasiado los FN.

## 10. Próximo experimento

Congelar candidato solo si supera los criterios; evaluar después en test y corpus externo.
Ningún artefacto se promueve a producción; continúa pendiente la validación externa.
