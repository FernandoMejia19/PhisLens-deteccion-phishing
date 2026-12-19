# RF-006 — Random Forest, fase 3

## 1. Identificación

Fecha UTC: 2026-12-17T21:53:58.019571+00:00. Campaña: 20261217T215104Z-f6ded687. MLflow run: f45c32d812ce40f9b5ee066397094168.
Dataset: phishing_master_binary_es.csv, versión spanish_content_filter_v1.
SHA-256: `41655cc8ce75c46f10f526c5e089a742b7fe652d98858bae705fd0cba4fdeaeb`. Modelo: `df4cd2981192e092cb4dbe0e60ac51ba86a807a0fed3b71aa984c44a0414b3ad`.
Split: train=5631, validation=1208; test no utilizado. Semilla: 42.

## 2. Objetivo

Reducir falsos positivos manteniendo detección competitiva y la representación original de B3.

## 3. Hipótesis

Evaluar 10% de variables por división cambia diversidad frente a sqrt.

Evidencia disponible antes de ejecutar: ver `prior_evidence.json`.

## 4. Configuración

Cambios respecto a B3: `{"max_features": 0.1}`.
Umbral: 0.5 (clase positiva si p > umbral; empate en clase 0).
Modelo reutilizado de: entrenamiento nuevo.
Hiperparámetros completos de Random Forest:

```json
{
  "bootstrap": true,
  "ccp_alpha": 0.0,
  "class_weight": "balanced_subsample",
  "criterion": "gini",
  "max_depth": 35,
  "max_features": 0.1,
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
Tiempo fit de esta ejecución: 30.6663 s.
En análisis de umbral no se reentrena; tiempo predict corresponde a probabilidades cacheadas del padre.

## 5. Resultados

| partition | accuracy | precision | recall | f1 | ap | tn | fp | fn | tp | fpr | fnr | prediction_seconds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | 0.996981 | 1.000000 | 0.996151 | 0.998072 | 0.999987 | 1214 | 0 | 17 | 4400 | 0.000000 | 0.003849 | 6.423439 |
| validation | 0.966887 | 0.975840 | 0.982030 | 0.978925 | 0.998302 | 239 | 23 | 17 | 929 | 0.087786 | 0.017970 | 1.279137 |

## 6. Análisis de errores

```json
{
  "false_positives": {
    "count": 23,
    "by_source": {
      "spaphish_v5": 14,
      "spearphishmx_v1": 9
    },
    "by_channel": {
      "email": 23
    },
    "median_length": 603.0,
    "with_url": 12
  },
  "false_negatives": {
    "count": 17,
    "by_source": {
      "spaphish_v5": 13,
      "spearphishmx_v1": 4
    },
    "by_channel": {
      "email": 17
    },
    "median_length": 738.0,
    "with_url": 11
  }
}
```

Patrones descriptivos por fuente, canal, longitud y URLs; no constituyen revisión semántica de etiquetas.
CSV sin cuerpos, asuntos ni datos de contacto. Ver `subgroups.csv` y curvas PNG.

## 7. Comparación con B3

| metric | value | baseline | delta | historical_B3 |
| --- | --- | --- | --- | --- |
| accuracy | 0.966887 | 0.967715 | -0.000828 | 0.967715 |
| precision | 0.975840 | 0.979894 | -0.004054 | 0.979894 |
| recall | 0.982030 | 0.978858 | 0.003171 | 0.978858 |
| f1 | 0.978925 | 0.979376 | -0.000451 | 0.979376 |
| ap | 0.998302 | 0.998104 | 0.000198 | 0.998104 |
| fp | 23 | 19 | 4 | 19.000000 |
| fn | 17 | 20 | -3 | 20.000000 |
| fpr | 0.087786 | 0.072519 | 0.015267 |  |
| fnr | 0.017970 | 0.021142 | -0.003171 |  |

Baseline: reproducción de esta campaña; columna historical_B3: resultados publicados, no una nueva evaluación.

## 8. Interpretación

Observado en validation: FP +4, FN -3, precision -0.004054, recall +0.003171. Brecha F1 train-validation: 0.019147.
Posible explicación: Evaluar 10% de variables por división cambia diversidad frente a sqrt. La hipótesis no prueba causalidad ni generalización externa.
La validación ya fue utilizada históricamente; una búsqueda adaptativa puede sobreajustarla.

## 9. Decisión

Descartado por criterios. Motivos: precision inferior a B3, reducción de FP insuficiente
La menor cantidad de FP no basta si aumentan demasiado los FN.

## 10. Próximo experimento

No combinar esta configuración automáticamente; comparar otras intervenciones y sus compromisos.
Ningún artefacto se promueve a producción; continúa pendiente la validación externa.
