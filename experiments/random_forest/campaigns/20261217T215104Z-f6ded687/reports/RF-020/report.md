# RF-020 — Random Forest, fase 6

## 1. Identificación

Fecha UTC: 2026-12-17T21:56:15.260478+00:00. Campaña: 20261217T215104Z-f6ded687. MLflow run: f068255f25d8433d86d919ac4047dc3d.
Dataset: phishing_master_binary_es.csv, versión spanish_content_filter_v1.
SHA-256: `41655cc8ce75c46f10f526c5e089a742b7fe652d98858bae705fd0cba4fdeaeb`. Modelo: `c72d1cb5e96c4c076172fc28c59edfc68b0bf42b3fb3be925c6b5b268b64edb2`.
Split: train=5631, validation=1208; test no utilizado. Semilla: 42.

## 2. Objetivo

Reducir falsos positivos manteniendo detección competitiva y la representación original de B3.

## 3. Hipótesis

Reutilizar RF-010; elevar umbral puede reducir FP a costa de FN; reducirlo puede recuperar ataques. Selección solo en validation.

Evidencia disponible antes de ejecutar: ver `prior_evidence.json`.

## 4. Configuración

Cambios respecto a B3: `{"bootstrap": false, "min_samples_split": 8}`.
Umbral: 0.45 (clase positiva si p > umbral; empate en clase 0).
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
| train | 0.998402 | 1.000000 | 0.997962 | 0.998980 | 1.000000 | 1214 | 0 | 9 | 4408 | 0.000000 | 0.002038 | 8.528162 |
| validation | 0.968543 | 0.978903 | 0.980973 | 0.979937 | 0.998238 | 242 | 20 | 18 | 928 | 0.076336 | 0.019027 | 1.775858 |

## 6. Análisis de errores

```json
{
  "false_positives": {
    "count": 20,
    "by_source": {
      "spaphish_v5": 11,
      "spearphishmx_v1": 9
    },
    "by_channel": {
      "email": 20
    },
    "median_length": 494.5,
    "with_url": 8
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
    "median_length": 690.0,
    "with_url": 12
  }
}
```

Patrones descriptivos por fuente, canal, longitud y URLs; no constituyen revisión semántica de etiquetas.
CSV sin cuerpos, asuntos ni datos de contacto. Ver `subgroups.csv` y curvas PNG.

## 7. Comparación con B3

| metric | value | baseline | delta | historical_B3 |
| --- | --- | --- | --- | --- |
| accuracy | 0.968543 | 0.967715 | 0.000828 | 0.967715 |
| precision | 0.978903 | 0.979894 | -0.000991 | 0.979894 |
| recall | 0.980973 | 0.978858 | 0.002114 | 0.978858 |
| f1 | 0.979937 | 0.979376 | 0.000561 | 0.979376 |
| ap | 0.998238 | 0.998104 | 0.000134 | 0.998104 |
| fp | 20 | 19 | 1 | 19.000000 |
| fn | 18 | 20 | -2 | 20.000000 |
| fpr | 0.076336 | 0.072519 | 0.003817 |  |
| fnr | 0.019027 | 0.021142 | -0.002114 |  |

Baseline: reproducción de esta campaña; columna historical_B3: resultados publicados, no una nueva evaluación.

## 8. Interpretación

Observado en validation: FP +1, FN -2, precision -0.000991, recall +0.002114. Brecha F1 train-validation: 0.019044.
Posible explicación: Reutilizar RF-010; elevar umbral puede reducir FP a costa de FN; reducirlo puede recuperar ataques. Selección solo en validation. La hipótesis no prueba causalidad ni generalización externa.
La validación ya fue utilizada históricamente; una búsqueda adaptativa puede sobreajustarla.

## 9. Decisión

Descartado por criterios. Motivos: precision inferior a B3, reducción de FP insuficiente
La menor cantidad de FP no basta si aumentan demasiado los FN.

## 10. Próximo experimento

Congelar candidato solo si supera los criterios; evaluar después en test y corpus externo.
Ningún artefacto se promueve a producción; continúa pendiente la validación externa.
