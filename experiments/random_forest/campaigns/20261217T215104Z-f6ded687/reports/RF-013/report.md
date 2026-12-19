# RF-013 — Random Forest, fase 6

## 1. Identificación

Fecha UTC: 2026-12-17T21:55:57.579779+00:00. Campaña: 20261217T215104Z-f6ded687. MLflow run: 5acc241bb9e147dd8e010c0fa1eb677f.
Dataset: phishing_master_binary_es.csv, versión spanish_content_filter_v1.
SHA-256: `41655cc8ce75c46f10f526c5e089a742b7fe652d98858bae705fd0cba4fdeaeb`. Modelo: `01d1423d22c1cafa5e45a635b67c0e43c790637974d88c18a07aa675d65b8f8b`.
Split: train=5631, validation=1208; test no utilizado. Semilla: 42.

## 2. Objetivo

Reducir falsos positivos manteniendo detección competitiva y la representación original de B3.

## 3. Hipótesis

Reutilizar RF-001; elevar umbral puede reducir FP a costa de FN; reducirlo puede recuperar ataques. Selección solo en validation.

Evidencia disponible antes de ejecutar: ver `prior_evidence.json`.

## 4. Configuración

Cambios respecto a B3: `{}`.
Umbral: 0.45 (clase positiva si p > umbral; empate en clase 0).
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
| train | 0.996981 | 0.999093 | 0.997057 | 0.998074 | 0.999990 | 1210 | 4 | 13 | 4404 | 0.003295 | 0.002943 | 6.348406 |
| validation | 0.962748 | 0.971728 | 0.980973 | 0.976328 | 0.998104 | 235 | 27 | 18 | 928 | 0.103053 | 0.019027 | 1.374388 |

## 6. Análisis de errores

```json
{
  "false_positives": {
    "count": 27,
    "by_source": {
      "spaphish_v5": 17,
      "spearphishmx_v1": 10
    },
    "by_channel": {
      "email": 27
    },
    "median_length": 603.0,
    "with_url": 14
  },
  "false_negatives": {
    "count": 18,
    "by_source": {
      "spaphish_v5": 13,
      "spearphishmx_v1": 5
    },
    "by_channel": {
      "email": 18
    },
    "median_length": 787.5,
    "with_url": 13
  }
}
```

Patrones descriptivos por fuente, canal, longitud y URLs; no constituyen revisión semántica de etiquetas.
CSV sin cuerpos, asuntos ni datos de contacto. Ver `subgroups.csv` y curvas PNG.

## 7. Comparación con B3

| metric | value | baseline | delta | historical_B3 |
| --- | --- | --- | --- | --- |
| accuracy | 0.962748 | 0.967715 | -0.004967 | 0.967715 |
| precision | 0.971728 | 0.979894 | -0.008166 | 0.979894 |
| recall | 0.980973 | 0.978858 | 0.002114 | 0.978858 |
| f1 | 0.976328 | 0.979376 | -0.003048 | 0.979376 |
| ap | 0.998104 | 0.998104 | 0.000000 | 0.998104 |
| fp | 27 | 19 | 8 | 19.000000 |
| fn | 18 | 20 | -2 | 20.000000 |
| fpr | 0.103053 | 0.072519 | 0.030534 |  |
| fnr | 0.019027 | 0.021142 | -0.002114 |  |

Baseline: reproducción de esta campaña; columna historical_B3: resultados publicados, no una nueva evaluación.

## 8. Interpretación

Observado en validation: FP +8, FN -2, precision -0.008166, recall +0.002114. Brecha F1 train-validation: 0.021745.
Posible explicación: Reutilizar RF-001; elevar umbral puede reducir FP a costa de FN; reducirlo puede recuperar ataques. Selección solo en validation. La hipótesis no prueba causalidad ni generalización externa.
La validación ya fue utilizada históricamente; una búsqueda adaptativa puede sobreajustarla.

## 9. Decisión

Descartado por criterios. Motivos: F1 por debajo del piso, precision inferior a B3, reducción de FP insuficiente
La menor cantidad de FP no basta si aumentan demasiado los FN.

## 10. Próximo experimento

Congelar candidato solo si supera los criterios; evaluar después en test y corpus externo.
Ningún artefacto se promueve a producción; continúa pendiente la validación externa.
