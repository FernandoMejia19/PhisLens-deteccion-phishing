# RF-019 — Random Forest, fase 6

## 1. Identificación

Fecha UTC: 2026-12-17T21:56:12.769572+00:00. Campaña: 20261217T215104Z-f6ded687. MLflow run: cbbf3cb535d544f9bc7629b2d7ebfb4b.
Dataset: phishing_master_binary_es.csv, versión spanish_content_filter_v1.
SHA-256: `41655cc8ce75c46f10f526c5e089a742b7fe652d98858bae705fd0cba4fdeaeb`. Modelo: `18795e3627ca7ca492ef76201ab8fced4cb61e5e9f871fab1cc0c4fce8de56d1`.
Split: train=5631, validation=1208; test no utilizado. Semilla: 42.

## 2. Objetivo

Reducir falsos positivos manteniendo detección competitiva y la representación original de B3.

## 3. Hipótesis

Reutilizar RF-010; elevar umbral puede reducir FP a costa de FN; reducirlo puede recuperar ataques. Selección solo en validation.

Evidencia disponible antes de ejecutar: ver `prior_evidence.json`.

## 4. Configuración

Cambios respecto a B3: `{"bootstrap": false, "min_samples_split": 8}`.
Umbral: 0.4 (clase positiva si p > umbral; empate en clase 0).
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
| train | 0.999290 | 1.000000 | 0.999094 | 0.999547 | 1.000000 | 1214 | 0 | 4 | 4413 | 0.000000 | 0.000906 | 8.528162 |
| validation | 0.965232 | 0.971816 | 0.984144 | 0.977941 | 0.998238 | 235 | 27 | 15 | 931 | 0.103053 | 0.015856 | 1.775858 |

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
    "median_length": 545.0,
    "with_url": 12
  },
  "false_negatives": {
    "count": 15,
    "by_source": {
      "spaphish_v5": 11,
      "spearphishmx_v1": 4
    },
    "by_channel": {
      "email": 15
    },
    "median_length": 665.0,
    "with_url": 10
  }
}
```

Patrones descriptivos por fuente, canal, longitud y URLs; no constituyen revisión semántica de etiquetas.
CSV sin cuerpos, asuntos ni datos de contacto. Ver `subgroups.csv` y curvas PNG.

## 7. Comparación con B3

| metric | value | baseline | delta | historical_B3 |
| --- | --- | --- | --- | --- |
| accuracy | 0.965232 | 0.967715 | -0.002483 | 0.967715 |
| precision | 0.971816 | 0.979894 | -0.008078 | 0.979894 |
| recall | 0.984144 | 0.978858 | 0.005285 | 0.978858 |
| f1 | 0.977941 | 0.979376 | -0.001435 | 0.979376 |
| ap | 0.998238 | 0.998104 | 0.000134 | 0.998104 |
| fp | 27 | 19 | 8 | 19.000000 |
| fn | 15 | 20 | -5 | 20.000000 |
| fpr | 0.103053 | 0.072519 | 0.030534 |  |
| fnr | 0.015856 | 0.021142 | -0.005285 |  |

Baseline: reproducción de esta campaña; columna historical_B3: resultados publicados, no una nueva evaluación.

## 8. Interpretación

Observado en validation: FP +8, FN -5, precision -0.008078, recall +0.005285. Brecha F1 train-validation: 0.021606.
Posible explicación: Reutilizar RF-010; elevar umbral puede reducir FP a costa de FN; reducirlo puede recuperar ataques. Selección solo en validation. La hipótesis no prueba causalidad ni generalización externa.
La validación ya fue utilizada históricamente; una búsqueda adaptativa puede sobreajustarla.

## 9. Decisión

Descartado por criterios. Motivos: precision inferior a B3, reducción de FP insuficiente
La menor cantidad de FP no basta si aumentan demasiado los FN.

## 10. Próximo experimento

Congelar candidato solo si supera los criterios; evaluar después en test y corpus externo.
Ningún artefacto se promueve a producción; continúa pendiente la validación externa.
