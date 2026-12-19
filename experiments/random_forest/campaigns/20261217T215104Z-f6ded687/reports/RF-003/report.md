# RF-003 — Random Forest, fase 2

## 1. Identificación

Fecha UTC: 2026-12-17T21:52:23.646516+00:00. Campaña: 20261217T215104Z-f6ded687. MLflow run: e2e29cf1486c494fb7d96994fe1f1ae7.
Dataset: phishing_master_binary_es.csv, versión spanish_content_filter_v1.
SHA-256: `41655cc8ce75c46f10f526c5e089a742b7fe652d98858bae705fd0cba4fdeaeb`. Modelo: `df8f47862accc3c14e7c2530c9655b171a08d301e6997da7d5f7253c78903071`.
Split: train=5631, validation=1208; test no utilizado. Semilla: 42.

## 2. Objetivo

Reducir falsos positivos manteniendo detección competitiva y la representación original de B3.

## 3. Hipótesis

Exigir 8 registros para dividir puede eliminar ramas poco sustentadas.

Evidencia disponible antes de ejecutar: ver `prior_evidence.json`.

## 4. Configuración

Cambios respecto a B3: `{"min_samples_split": 8}`.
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
Tiempo fit de esta ejecución: 15.4816 s.
En análisis de umbral no se reentrena; tiempo predict corresponde a probabilidades cacheadas del padre.

## 5. Resultados

| partition | accuracy | precision | recall | f1 | ap | tn | fp | fn | tp | fpr | fnr | prediction_seconds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | 0.990410 | 0.999542 | 0.988227 | 0.993852 | 0.999955 | 1212 | 2 | 52 | 4365 | 0.001647 | 0.011773 | 6.405236 |
| validation | 0.967715 | 0.981934 | 0.976744 | 0.979332 | 0.998065 | 245 | 17 | 22 | 924 | 0.064885 | 0.023256 | 1.514280 |

## 6. Análisis de errores

```json
{
  "false_positives": {
    "count": 17,
    "by_source": {
      "spearphishmx_v1": 9,
      "spaphish_v5": 8
    },
    "by_channel": {
      "email": 17
    },
    "median_length": 497.0,
    "with_url": 8
  },
  "false_negatives": {
    "count": 22,
    "by_source": {
      "spaphish_v5": 15,
      "spearphishmx_v1": 7
    },
    "by_channel": {
      "email": 22
    },
    "median_length": 770.5,
    "with_url": 17
  }
}
```

Patrones descriptivos por fuente, canal, longitud y URLs; no constituyen revisión semántica de etiquetas.
CSV sin cuerpos, asuntos ni datos de contacto. Ver `subgroups.csv` y curvas PNG.

## 7. Comparación con B3

| metric | value | baseline | delta | historical_B3 |
| --- | --- | --- | --- | --- |
| accuracy | 0.967715 | 0.967715 | 0.000000 | 0.967715 |
| precision | 0.981934 | 0.979894 | 0.002040 | 0.979894 |
| recall | 0.976744 | 0.978858 | -0.002114 | 0.978858 |
| f1 | 0.979332 | 0.979376 | -0.000044 | 0.979376 |
| ap | 0.998065 | 0.998104 | -0.000039 | 0.998104 |
| fp | 17 | 19 | -2 | 19.000000 |
| fn | 22 | 20 | 2 | 20.000000 |
| fpr | 0.064885 | 0.072519 | -0.007634 |  |
| fnr | 0.023256 | 0.021142 | 0.002114 |  |

Baseline: reproducción de esta campaña; columna historical_B3: resultados publicados, no una nueva evaluación.

## 8. Interpretación

Observado en validation: FP -2, FN +2, precision +0.002040, recall -0.002114. Brecha F1 train-validation: 0.014520.
Posible explicación: Exigir 8 registros para dividir puede eliminar ramas poco sustentadas. La hipótesis no prueba causalidad ni generalización externa.
La validación ya fue utilizada históricamente; una búsqueda adaptativa puede sobreajustarla.

## 9. Decisión

Prometedor. Motivos: Cumple los pisos configurados y mejora FP y precision.
La menor cantidad de FP no basta si aumentan demasiado los FN.

## 10. Próximo experimento

Explorar combinaciones con otras mejoras elegibles y analizar el umbral en validation.
Ningún artefacto se promueve a producción; continúa pendiente la validación externa.
