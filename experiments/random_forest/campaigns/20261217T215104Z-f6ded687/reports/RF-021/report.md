# RF-021 — Random Forest, fase 6

## 1. Identificación

Fecha UTC: 2026-12-17T21:56:17.668886+00:00. Campaña: 20261217T215104Z-f6ded687. MLflow run: 669fa98339194cde9794aa0e27df4998.
Dataset: phishing_master_binary_es.csv, versión spanish_content_filter_v1.
SHA-256: `41655cc8ce75c46f10f526c5e089a742b7fe652d98858bae705fd0cba4fdeaeb`. Modelo: `22fb06f73507ca4beb24deafe1f9d09536d4cf6c79ec7d17b9ba2498bf0e4c42`.
Split: train=5631, validation=1208; test no utilizado. Semilla: 42.

## 2. Objetivo

Reducir falsos positivos manteniendo detección competitiva y la representación original de B3.

## 3. Hipótesis

Reutilizar RF-010; elevar umbral puede reducir FP a costa de FN; reducirlo puede recuperar ataques. Selección solo en validation.

Evidencia disponible antes de ejecutar: ver `prior_evidence.json`.

## 4. Configuración

Cambios respecto a B3: `{"bootstrap": false, "min_samples_split": 8}`.
Umbral: 0.55 (clase positiva si p > umbral; empate en clase 0).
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
| train | 0.995560 | 1.000000 | 0.994340 | 0.997162 | 1.000000 | 1214 | 0 | 25 | 4392 | 0.000000 | 0.005660 | 8.528162 |
| validation | 0.966887 | 0.985011 | 0.972516 | 0.978723 | 0.998238 | 248 | 14 | 26 | 920 | 0.053435 | 0.027484 | 1.775858 |

## 6. Análisis de errores

```json
{
  "false_positives": {
    "count": 14,
    "by_source": {
      "spearphishmx_v1": 9,
      "spaphish_v5": 5
    },
    "by_channel": {
      "email": 14
    },
    "median_length": 494.5,
    "with_url": 6
  },
  "false_negatives": {
    "count": 26,
    "by_source": {
      "spaphish_v5": 18,
      "spearphishmx_v1": 8
    },
    "by_channel": {
      "email": 26
    },
    "median_length": 726.5,
    "with_url": 18
  }
}
```

Patrones descriptivos por fuente, canal, longitud y URLs; no constituyen revisión semántica de etiquetas.
CSV sin cuerpos, asuntos ni datos de contacto. Ver `subgroups.csv` y curvas PNG.

## 7. Comparación con B3

| metric | value | baseline | delta | historical_B3 |
| --- | --- | --- | --- | --- |
| accuracy | 0.966887 | 0.967715 | -0.000828 | 0.967715 |
| precision | 0.985011 | 0.979894 | 0.005117 | 0.979894 |
| recall | 0.972516 | 0.978858 | -0.006342 | 0.978858 |
| f1 | 0.978723 | 0.979376 | -0.000653 | 0.979376 |
| ap | 0.998238 | 0.998104 | 0.000134 | 0.998104 |
| fp | 14 | 19 | -5 | 19.000000 |
| fn | 26 | 20 | 6 | 20.000000 |
| fpr | 0.053435 | 0.072519 | -0.019084 |  |
| fnr | 0.027484 | 0.021142 | 0.006342 |  |

Baseline: reproducción de esta campaña; columna historical_B3: resultados publicados, no una nueva evaluación.

## 8. Interpretación

Observado en validation: FP -5, FN +6, precision +0.005117, recall -0.006342. Brecha F1 train-validation: 0.018439.
Posible explicación: Reutilizar RF-010; elevar umbral puede reducir FP a costa de FN; reducirlo puede recuperar ataques. Selección solo en validation. La hipótesis no prueba causalidad ni generalización externa.
La validación ya fue utilizada históricamente; una búsqueda adaptativa puede sobreajustarla.

## 9. Decisión

Descartado por criterios. Motivos: recall por debajo del piso
La menor cantidad de FP no basta si aumentan demasiado los FN.

## 10. Próximo experimento

Congelar candidato solo si supera los criterios; evaluar después en test y corpus externo.
Ningún artefacto se promueve a producción; continúa pendiente la validación externa.
