# RF-012 — Random Forest, fase 6

## 1. Identificación

Fecha UTC: 2026-12-17T21:55:55.071112+00:00. Campaña: 20261217T215104Z-f6ded687. MLflow run: 8cd4d58dacc74452bc05feed11c7eb57.
Dataset: phishing_master_binary_es.csv, versión spanish_content_filter_v1.
SHA-256: `41655cc8ce75c46f10f526c5e089a742b7fe652d98858bae705fd0cba4fdeaeb`. Modelo: `96803d321d782be9e17947b92c4c450cbebdc657027a7e16f79daa6d30285f99`.
Split: train=5631, validation=1208; test no utilizado. Semilla: 42.

## 2. Objetivo

Reducir falsos positivos manteniendo detección competitiva y la representación original de B3.

## 3. Hipótesis

Reutilizar RF-001; elevar umbral puede reducir FP a costa de FN; reducirlo puede recuperar ataques. Selección solo en validation.

Evidencia disponible antes de ejecutar: ver `prior_evidence.json`.

## 4. Configuración

Cambios respecto a B3: `{}`.
Umbral: 0.4 (clase positiva si p > umbral; empate en clase 0).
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
| train | 0.998047 | 0.998416 | 0.999094 | 0.998755 | 0.999990 | 1207 | 7 | 4 | 4413 | 0.005766 | 0.000906 | 6.348406 |
| validation | 0.959437 | 0.962848 | 0.986258 | 0.974413 | 0.998104 | 226 | 36 | 13 | 933 | 0.137405 | 0.013742 | 1.374388 |

## 6. Análisis de errores

```json
{
  "false_positives": {
    "count": 36,
    "by_source": {
      "spaphish_v5": 25,
      "spearphishmx_v1": 11
    },
    "by_channel": {
      "email": 36
    },
    "median_length": 574.0,
    "with_url": 16
  },
  "false_negatives": {
    "count": 13,
    "by_source": {
      "spaphish_v5": 8,
      "spearphishmx_v1": 5
    },
    "by_channel": {
      "email": 13
    },
    "median_length": 1015.0,
    "with_url": 10
  }
}
```

Patrones descriptivos por fuente, canal, longitud y URLs; no constituyen revisión semántica de etiquetas.
CSV sin cuerpos, asuntos ni datos de contacto. Ver `subgroups.csv` y curvas PNG.

## 7. Comparación con B3

| metric | value | baseline | delta | historical_B3 |
| --- | --- | --- | --- | --- |
| accuracy | 0.959437 | 0.967715 | -0.008278 | 0.967715 |
| precision | 0.962848 | 0.979894 | -0.017046 | 0.979894 |
| recall | 0.986258 | 0.978858 | 0.007400 | 0.978858 |
| f1 | 0.974413 | 0.979376 | -0.004963 | 0.979376 |
| ap | 0.998104 | 0.998104 | 0.000000 | 0.998104 |
| fp | 36 | 19 | 17 | 19.000000 |
| fn | 13 | 20 | -7 | 20.000000 |
| fpr | 0.137405 | 0.072519 | 0.064885 |  |
| fnr | 0.013742 | 0.021142 | -0.007400 |  |

Baseline: reproducción de esta campaña; columna historical_B3: resultados publicados, no una nueva evaluación.

## 8. Interpretación

Observado en validation: FP +17, FN -7, precision -0.017046, recall +0.007400. Brecha F1 train-validation: 0.024343.
Posible explicación: Reutilizar RF-001; elevar umbral puede reducir FP a costa de FN; reducirlo puede recuperar ataques. Selección solo en validation. La hipótesis no prueba causalidad ni generalización externa.
La validación ya fue utilizada históricamente; una búsqueda adaptativa puede sobreajustarla.

## 9. Decisión

Descartado por criterios. Motivos: F1 por debajo del piso, precision inferior a B3, reducción de FP insuficiente
La menor cantidad de FP no basta si aumentan demasiado los FN.

## 10. Próximo experimento

Congelar candidato solo si supera los criterios; evaluar después en test y corpus externo.
Ningún artefacto se promueve a producción; continúa pendiente la validación externa.
