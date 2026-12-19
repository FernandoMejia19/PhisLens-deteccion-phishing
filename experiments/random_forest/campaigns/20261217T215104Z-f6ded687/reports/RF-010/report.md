# RF-010 — Random Forest, fase 5

## 1. Identificación

Fecha UTC: 2026-12-17T21:55:50.284419+00:00. Campaña: 20261217T215104Z-f6ded687. MLflow run: 009001e53a8a47e282874424b147a334.
Dataset: phishing_master_binary_es.csv, versión spanish_content_filter_v1.
SHA-256: `41655cc8ce75c46f10f526c5e089a742b7fe652d98858bae705fd0cba4fdeaeb`. Modelo: `33f41a5b121a055d7c4555a77c0bc65c1c8e1ea87fad55f216aa1a1410cb409f`.
Split: train=5631, validation=1208; test no utilizado. Semilla: 42.

## 2. Objetivo

Reducir falsos positivos manteniendo detección competitiva y la representación original de B3.

## 3. Hipótesis

Combinar únicamente mejoras elegibles de RF-007 y RF-003; la interacción puede ayudar o revertir las mejoras individuales.

Evidencia disponible antes de ejecutar: ver `prior_evidence.json`.

## 4. Configuración

Cambios respecto a B3: `{"bootstrap": false, "min_samples_split": 8}`.
Umbral: 0.5 (clase positiva si p > umbral; empate en clase 0).
Modelo reutilizado de: entrenamiento nuevo.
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
Tiempo fit de esta ejecución: 19.3755 s.
En análisis de umbral no se reentrena; tiempo predict corresponde a probabilidades cacheadas del padre.

## 5. Resultados

| partition | accuracy | precision | recall | f1 | ap | tn | fp | fn | tp | fpr | fnr | prediction_seconds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | 0.997691 | 1.000000 | 0.997057 | 0.998526 | 1.000000 | 1214 | 0 | 13 | 4404 | 0.000000 | 0.002943 | 8.528162 |
| validation | 0.969371 | 0.982997 | 0.977801 | 0.980392 | 0.998238 | 246 | 16 | 21 | 925 | 0.061069 | 0.022199 | 1.775858 |

## 6. Análisis de errores

```json
{
  "false_positives": {
    "count": 16,
    "by_source": {
      "spearphishmx_v1": 9,
      "spaphish_v5": 7
    },
    "by_channel": {
      "email": 16
    },
    "median_length": 494.5,
    "with_url": 7
  },
  "false_negatives": {
    "count": 21,
    "by_source": {
      "spaphish_v5": 14,
      "spearphishmx_v1": 7
    },
    "by_channel": {
      "email": 21
    },
    "median_length": 715.0,
    "with_url": 15
  }
}
```

Patrones descriptivos por fuente, canal, longitud y URLs; no constituyen revisión semántica de etiquetas.
CSV sin cuerpos, asuntos ni datos de contacto. Ver `subgroups.csv` y curvas PNG.

## 7. Comparación con B3

| metric | value | baseline | delta | historical_B3 |
| --- | --- | --- | --- | --- |
| accuracy | 0.969371 | 0.967715 | 0.001656 | 0.967715 |
| precision | 0.982997 | 0.979894 | 0.003103 | 0.979894 |
| recall | 0.977801 | 0.978858 | -0.001057 | 0.978858 |
| f1 | 0.980392 | 0.979376 | 0.001016 | 0.979376 |
| ap | 0.998238 | 0.998104 | 0.000134 | 0.998104 |
| fp | 16 | 19 | -3 | 19.000000 |
| fn | 21 | 20 | 1 | 20.000000 |
| fpr | 0.061069 | 0.072519 | -0.011450 |  |
| fnr | 0.022199 | 0.021142 | 0.001057 |  |

Baseline: reproducción de esta campaña; columna historical_B3: resultados publicados, no una nueva evaluación.

## 8. Interpretación

Observado en validation: FP -3, FN +1, precision +0.003103, recall -0.001057. Brecha F1 train-validation: 0.018134.
Posible explicación: Combinar únicamente mejoras elegibles de RF-007 y RF-003; la interacción puede ayudar o revertir las mejoras individuales. La hipótesis no prueba causalidad ni generalización externa.
La validación ya fue utilizada históricamente; una búsqueda adaptativa puede sobreajustarla.

## 9. Decisión

Prometedor. Motivos: Cumple los pisos configurados y mejora FP y precision.
La menor cantidad de FP no basta si aumentan demasiado los FN.

## 10. Próximo experimento

Explorar combinaciones con otras mejoras elegibles y analizar el umbral en validation.
Ningún artefacto se promueve a producción; continúa pendiente la validación externa.
