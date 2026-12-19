# RF-022 — Random Forest, fase 6

## 1. Identificación

Fecha UTC: 2026-12-17T21:56:20.063180+00:00. Campaña: 20261217T215104Z-f6ded687. MLflow run: 172317a2da4945969196376ac08c65c3.
Dataset: phishing_master_binary_es.csv, versión spanish_content_filter_v1.
SHA-256: `41655cc8ce75c46f10f526c5e089a742b7fe652d98858bae705fd0cba4fdeaeb`. Modelo: `3e5f65d6b9d5e1647170b49f26f8853d795f21f056a941010df8b41189e27a52`.
Split: train=5631, validation=1208; test no utilizado. Semilla: 42.

## 2. Objetivo

Reducir falsos positivos manteniendo detección competitiva y la representación original de B3.

## 3. Hipótesis

Reutilizar RF-010; elevar umbral puede reducir FP a costa de FN; reducirlo puede recuperar ataques. Selección solo en validation.

Evidencia disponible antes de ejecutar: ver `prior_evidence.json`.

## 4. Configuración

Cambios respecto a B3: `{"bootstrap": false, "min_samples_split": 8}`.
Umbral: 0.6 (clase positiva si p > umbral; empate en clase 0).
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
| train | 0.992186 | 1.000000 | 0.990038 | 0.994994 | 1.000000 | 1214 | 0 | 44 | 4373 | 0.000000 | 0.009962 | 8.528162 |
| validation | 0.961093 | 0.988056 | 0.961945 | 0.974826 | 0.998238 | 251 | 11 | 36 | 910 | 0.041985 | 0.038055 | 1.775858 |

## 6. Análisis de errores

```json
{
  "false_positives": {
    "count": 11,
    "by_source": {
      "spearphishmx_v1": 9,
      "spaphish_v5": 2
    },
    "by_channel": {
      "email": 11
    },
    "median_length": 644.0,
    "with_url": 5
  },
  "false_negatives": {
    "count": 36,
    "by_source": {
      "spaphish_v5": 24,
      "spearphishmx_v1": 12
    },
    "by_channel": {
      "email": 36
    },
    "median_length": 668.0,
    "with_url": 24
  }
}
```

Patrones descriptivos por fuente, canal, longitud y URLs; no constituyen revisión semántica de etiquetas.
CSV sin cuerpos, asuntos ni datos de contacto. Ver `subgroups.csv` y curvas PNG.

## 7. Comparación con B3

| metric | value | baseline | delta | historical_B3 |
| --- | --- | --- | --- | --- |
| accuracy | 0.961093 | 0.967715 | -0.006623 | 0.967715 |
| precision | 0.988056 | 0.979894 | 0.008162 | 0.979894 |
| recall | 0.961945 | 0.978858 | -0.016913 | 0.978858 |
| f1 | 0.974826 | 0.979376 | -0.004550 | 0.979376 |
| ap | 0.998238 | 0.998104 | 0.000134 | 0.998104 |
| fp | 11 | 19 | -8 | 19.000000 |
| fn | 36 | 20 | 16 | 20.000000 |
| fpr | 0.041985 | 0.072519 | -0.030534 |  |
| fnr | 0.038055 | 0.021142 | 0.016913 |  |

Baseline: reproducción de esta campaña; columna historical_B3: resultados publicados, no una nueva evaluación.

## 8. Interpretación

Observado en validation: FP -8, FN +16, precision +0.008162, recall -0.016913. Brecha F1 train-validation: 0.020168.
Posible explicación: Reutilizar RF-010; elevar umbral puede reducir FP a costa de FN; reducirlo puede recuperar ataques. Selección solo en validation. La hipótesis no prueba causalidad ni generalización externa.
La validación ya fue utilizada históricamente; una búsqueda adaptativa puede sobreajustarla.

## 9. Decisión

Descartado por criterios. Motivos: recall por debajo del piso, F1 por debajo del piso
La menor cantidad de FP no basta si aumentan demasiado los FN.

## 10. Próximo experimento

Congelar candidato solo si supera los criterios; evaluar después en test y corpus externo.
Ningún artefacto se promueve a producción; continúa pendiente la validación externa.
