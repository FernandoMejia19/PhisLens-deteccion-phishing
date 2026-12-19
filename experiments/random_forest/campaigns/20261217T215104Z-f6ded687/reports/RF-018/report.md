# RF-018 — Random Forest, fase 6

## 1. Identificación

Fecha UTC: 2026-12-17T21:56:10.278299+00:00. Campaña: 20261217T215104Z-f6ded687. MLflow run: c183db0c66eb4a93a26f80e905023f8d.
Dataset: phishing_master_binary_es.csv, versión spanish_content_filter_v1.
SHA-256: `41655cc8ce75c46f10f526c5e089a742b7fe652d98858bae705fd0cba4fdeaeb`. Modelo: `b980fd49ecacaa3751f6d7d3a9eb34eba46e2689087a4f0e1b37d4d651109058`.
Split: train=5631, validation=1208; test no utilizado. Semilla: 42.

## 2. Objetivo

Reducir falsos positivos manteniendo detección competitiva y la representación original de B3.

## 3. Hipótesis

Reutilizar RF-010; elevar umbral puede reducir FP a costa de FN; reducirlo puede recuperar ataques. Selección solo en validation.

Evidencia disponible antes de ejecutar: ver `prior_evidence.json`.

## 4. Configuración

Cambios respecto a B3: `{"bootstrap": false, "min_samples_split": 8}`.
Umbral: 0.3 (clase positiva si p > umbral; empate en clase 0).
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
| train | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1214 | 0 | 0 | 4417 | 0.000000 | 0.000000 | 8.528162 |
| validation | 0.956954 | 0.954268 | 0.992600 | 0.973057 | 0.998238 | 217 | 45 | 7 | 939 | 0.171756 | 0.007400 | 1.775858 |

## 6. Análisis de errores

```json
{
  "false_positives": {
    "count": 45,
    "by_source": {
      "spaphish_v5": 35,
      "spearphishmx_v1": 10
    },
    "by_channel": {
      "email": 45
    },
    "median_length": 614.0,
    "with_url": 20
  },
  "false_negatives": {
    "count": 7,
    "by_source": {
      "spaphish_v5": 5,
      "spearphishmx_v1": 2
    },
    "by_channel": {
      "email": 7
    },
    "median_length": 715.0,
    "with_url": 5
  }
}
```

Patrones descriptivos por fuente, canal, longitud y URLs; no constituyen revisión semántica de etiquetas.
CSV sin cuerpos, asuntos ni datos de contacto. Ver `subgroups.csv` y curvas PNG.

## 7. Comparación con B3

| metric | value | baseline | delta | historical_B3 |
| --- | --- | --- | --- | --- |
| accuracy | 0.956954 | 0.967715 | -0.010762 | 0.967715 |
| precision | 0.954268 | 0.979894 | -0.025626 | 0.979894 |
| recall | 0.992600 | 0.978858 | 0.013742 | 0.978858 |
| f1 | 0.973057 | 0.979376 | -0.006319 | 0.979376 |
| ap | 0.998238 | 0.998104 | 0.000134 | 0.998104 |
| fp | 45 | 19 | 26 | 19.000000 |
| fn | 7 | 20 | -13 | 20.000000 |
| fpr | 0.171756 | 0.072519 | 0.099237 |  |
| fnr | 0.007400 | 0.021142 | -0.013742 |  |

Baseline: reproducción de esta campaña; columna historical_B3: resultados publicados, no una nueva evaluación.

## 8. Interpretación

Observado en validation: FP +26, FN -13, precision -0.025626, recall +0.013742. Brecha F1 train-validation: 0.026943.
Posible explicación: Reutilizar RF-010; elevar umbral puede reducir FP a costa de FN; reducirlo puede recuperar ataques. Selección solo en validation. La hipótesis no prueba causalidad ni generalización externa.
La validación ya fue utilizada históricamente; una búsqueda adaptativa puede sobreajustarla.

## 9. Decisión

Descartado por criterios. Motivos: F1 por debajo del piso, precision inferior a B3, reducción de FP insuficiente
La menor cantidad de FP no basta si aumentan demasiado los FN.

## 10. Próximo experimento

Congelar candidato solo si supera los criterios; evaluar después en test y corpus externo.
Ningún artefacto se promueve a producción; continúa pendiente la validación externa.
