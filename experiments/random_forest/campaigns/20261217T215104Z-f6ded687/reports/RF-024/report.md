# RF-024 — Random Forest, fase 6

## 1. Identificación

Fecha UTC: 2026-12-17T21:56:24.887014+00:00. Campaña: 20261217T215104Z-f6ded687. MLflow run: d609e911531e4d5b8b197698d96abf8d.
Dataset: phishing_master_binary_es.csv, versión spanish_content_filter_v1.
SHA-256: `41655cc8ce75c46f10f526c5e089a742b7fe652d98858bae705fd0cba4fdeaeb`. Modelo: `e06938db4481a86b5956a03c97f9a2ad117d0af9620fbd215a8e34963a1e5cf8`.
Split: train=5631, validation=1208; test no utilizado. Semilla: 42.

## 2. Objetivo

Reducir falsos positivos manteniendo detección competitiva y la representación original de B3.

## 3. Hipótesis

Reutilizar RF-010; elevar umbral puede reducir FP a costa de FN; reducirlo puede recuperar ataques. Selección solo en validation.

Evidencia disponible antes de ejecutar: ver `prior_evidence.json`.

## 4. Configuración

Cambios respecto a B3: `{"bootstrap": false, "min_samples_split": 8}`.
Umbral: 0.7 (clase positiva si p > umbral; empate en clase 0).
Modelo reutilizado de: RF-010.
Hiperparámetros completos de Random Forest:

```json
{
  "bootstrap": false,
  "ccp_alpha": 0.0,
  "class_weight": "balanced_subsample",
  "criterion": "gini",
  "max_depth": 35,
  "max_features": "sqrt",
  "max_leaf_nodes": null,
  "max_samples": null,
  "min_impurity_decrease": 0.0,
  "min_samples_leaf": 2,
  "min_samples_split": 8,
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
| train | 0.985083 | 1.000000 | 0.980983 | 0.990400 | 1.000000 | 1214 | 0 | 84 | 4333 | 0.000000 | 0.019017 | 8.528162 |
| validation | 0.941225 | 0.989922 | 0.934461 | 0.961392 | 0.998238 | 253 | 9 | 62 | 884 | 0.034351 | 0.065539 | 1.775858 |

## 6. Análisis de errores

```json
{
  "false_positives": {
    "count": 9,
    "by_source": {
      "spearphishmx_v1": 8,
      "spaphish_v5": 1
    },
    "by_channel": {
      "email": 9
    },
    "median_length": 644.0,
    "with_url": 3
  },
  "false_negatives": {
    "count": 62,
    "by_source": {
      "spaphish_v5": 43,
      "spearphishmx_v1": 19
    },
    "by_channel": {
      "email": 62
    },
    "median_length": 679.0,
    "with_url": 39
  }
}
```

Patrones descriptivos por fuente, canal, longitud y URLs; no constituyen revisión semántica de etiquetas.
CSV sin cuerpos, asuntos ni datos de contacto. Ver `subgroups.csv` y curvas PNG.

## 7. Comparación con B3

| metric | value | baseline | delta | historical_B3 |
| --- | --- | --- | --- | --- |
| accuracy | 0.941225 | 0.967715 | -0.026490 | 0.967715 |
| precision | 0.989922 | 0.979894 | 0.010027 | 0.979894 |
| recall | 0.934461 | 0.978858 | -0.044397 | 0.978858 |
| f1 | 0.961392 | 0.979376 | -0.017984 | 0.979376 |
| ap | 0.998238 | 0.998104 | 0.000134 | 0.998104 |
| fp | 9 | 19 | -10 | 19.000000 |
| fn | 62 | 20 | 42 | 20.000000 |
| fpr | 0.034351 | 0.072519 | -0.038168 |  |
| fnr | 0.065539 | 0.021142 | 0.044397 |  |

Baseline: reproducción de esta campaña; columna historical_B3: resultados publicados, no una nueva evaluación.

## 8. Interpretación

Observado en validation: FP -10, FN +42, precision +0.010027, recall -0.044397. Brecha F1 train-validation: 0.029008.
Posible explicación: Reutilizar RF-010; elevar umbral puede reducir FP a costa de FN; reducirlo puede recuperar ataques. Selección solo en validation. La hipótesis no prueba causalidad ni generalización externa.
La validación ya fue utilizada históricamente; una búsqueda adaptativa puede sobreajustarla.

## 9. Decisión

Descartado por criterios. Motivos: recall por debajo del piso, F1 por debajo del piso, brecha train-validation excesiva
La menor cantidad de FP no basta si aumentan demasiado los FN.

## 10. Próximo experimento

Congelar candidato solo si supera los criterios; evaluar después en test y corpus externo.
Ningún artefacto se promueve a producción; continúa pendiente la validación externa.
