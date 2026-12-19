# RF-011 — Random Forest, fase 6

## 1. Identificación

Fecha UTC: 2026-12-17T21:55:52.681594+00:00. Campaña: 20261217T215104Z-f6ded687. MLflow run: 39e6c1e832de4642954b810c0cd5033c.
Dataset: phishing_master_binary_es.csv, versión spanish_content_filter_v1.
SHA-256: `41655cc8ce75c46f10f526c5e089a742b7fe652d98858bae705fd0cba4fdeaeb`. Modelo: `030926ca6e96b98f407044d7a4ad2e012fa93630ff54fdbeb1f05efcb4894308`.
Split: train=5631, validation=1208; test no utilizado. Semilla: 42.

## 2. Objetivo

Reducir falsos positivos manteniendo detección competitiva y la representación original de B3.

## 3. Hipótesis

Reutilizar RF-001; elevar umbral puede reducir FP a costa de FN; reducirlo puede recuperar ataques. Selección solo en validation.

Evidencia disponible antes de ejecutar: ver `prior_evidence.json`.

## 4. Configuración

Cambios respecto a B3: `{}`.
Umbral: 0.3 (clase positiva si p > umbral; empate en clase 0).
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
| train | 0.993429 | 0.991914 | 0.999774 | 0.995828 | 0.999990 | 1178 | 36 | 1 | 4416 | 0.029654 | 0.000226 | 6.348406 |
| validation | 0.946192 | 0.940060 | 0.994715 | 0.966615 | 0.998104 | 202 | 60 | 5 | 941 | 0.229008 | 0.005285 | 1.374388 |

## 6. Análisis de errores

```json
{
  "false_positives": {
    "count": 60,
    "by_source": {
      "spaphish_v5": 49,
      "spearphishmx_v1": 11
    },
    "by_channel": {
      "email": 60
    },
    "median_length": 644.0,
    "with_url": 26
  },
  "false_negatives": {
    "count": 5,
    "by_source": {
      "spaphish_v5": 3,
      "spearphishmx_v1": 2
    },
    "by_channel": {
      "email": 5
    },
    "median_length": 1015.0,
    "with_url": 4
  }
}
```

Patrones descriptivos por fuente, canal, longitud y URLs; no constituyen revisión semántica de etiquetas.
CSV sin cuerpos, asuntos ni datos de contacto. Ver `subgroups.csv` y curvas PNG.

## 7. Comparación con B3

| metric | value | baseline | delta | historical_B3 |
| --- | --- | --- | --- | --- |
| accuracy | 0.946192 | 0.967715 | -0.021523 | 0.967715 |
| precision | 0.940060 | 0.979894 | -0.039834 | 0.979894 |
| recall | 0.994715 | 0.978858 | 0.015856 | 0.978858 |
| f1 | 0.966615 | 0.979376 | -0.012761 | 0.979376 |
| ap | 0.998104 | 0.998104 | 0.000000 | 0.998104 |
| fp | 60 | 19 | 41 | 19.000000 |
| fn | 5 | 20 | -15 | 20.000000 |
| fpr | 0.229008 | 0.072519 | 0.156489 |  |
| fnr | 0.005285 | 0.021142 | -0.015856 |  |

Baseline: reproducción de esta campaña; columna historical_B3: resultados publicados, no una nueva evaluación.

## 8. Interpretación

Observado en validation: FP +41, FN -15, precision -0.039834, recall +0.015856. Brecha F1 train-validation: 0.029213.
Posible explicación: Reutilizar RF-001; elevar umbral puede reducir FP a costa de FN; reducirlo puede recuperar ataques. Selección solo en validation. La hipótesis no prueba causalidad ni generalización externa.
La validación ya fue utilizada históricamente; una búsqueda adaptativa puede sobreajustarla.

## 9. Decisión

Descartado por criterios. Motivos: F1 por debajo del piso, precision inferior a B3, brecha train-validation excesiva, reducción de FP insuficiente
La menor cantidad de FP no basta si aumentan demasiado los FN.

## 10. Próximo experimento

Congelar candidato solo si supera los criterios; evaluar después en test y corpus externo.
Ningún artefacto se promueve a producción; continúa pendiente la validación externa.
