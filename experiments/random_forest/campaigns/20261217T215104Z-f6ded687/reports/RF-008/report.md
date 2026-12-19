# RF-008 — Random Forest, fase 4

## 1. Identificación

Fecha UTC: 2026-12-17T21:54:50.231503+00:00. Campaña: 20261217T215104Z-f6ded687. MLflow run: e58f320094da495f98a7b7ef83cd1b52.
Dataset: phishing_master_binary_es.csv, versión spanish_content_filter_v1.
SHA-256: `41655cc8ce75c46f10f526c5e089a742b7fe652d98858bae705fd0cba4fdeaeb`. Modelo: `af2f7b176486da76ef605c75cc073c527480cfe9017085cb498d1d5f3c522e4d`.
Split: train=5631, validation=1208; test no utilizado. Semilla: 42.

## 2. Objetivo

Reducir falsos positivos manteniendo detección competitiva y la representación original de B3.

## 3. Hipótesis

Quitar pesos mide si el equilibrio por árbol favorece falsos positivos.

Evidencia disponible antes de ejecutar: ver `prior_evidence.json`.

## 4. Configuración

Cambios respecto a B3: `{"class_weight": null}`.
Umbral: 0.5 (clase positiva si p > umbral; empate en clase 0).
Modelo reutilizado de: entrenamiento nuevo.
Hiperparámetros completos de Random Forest:

```json
{
  "bootstrap": true,
  "ccp_alpha": 0.0,
  "class_weight": null,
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
Tiempo fit de esta ejecución: 15.2931 s.
En análisis de umbral no se reentrena; tiempo predict corresponde a probabilidades cacheadas del padre.

## 5. Resultados

| partition | accuracy | precision | recall | f1 | ap | tn | fp | fn | tp | fpr | fnr | prediction_seconds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | 0.997336 | 0.997064 | 0.999547 | 0.998304 | 0.999989 | 1201 | 13 | 2 | 4415 | 0.010708 | 0.000453 | 6.559848 |
| validation | 0.962748 | 0.976720 | 0.975687 | 0.976203 | 0.998031 | 240 | 22 | 23 | 923 | 0.083969 | 0.024313 | 1.364157 |

## 6. Análisis de errores

```json
{
  "false_positives": {
    "count": 22,
    "by_source": {
      "spaphish_v5": 14,
      "spearphishmx_v1": 8
    },
    "by_channel": {
      "email": 22
    },
    "median_length": 608.5,
    "with_url": 10
  },
  "false_negatives": {
    "count": 23,
    "by_source": {
      "spearphishmx_v1": 15,
      "spaphish_v5": 8
    },
    "by_channel": {
      "email": 23
    },
    "median_length": 1161.0,
    "with_url": 18
  }
}
```

Patrones descriptivos por fuente, canal, longitud y URLs; no constituyen revisión semántica de etiquetas.
CSV sin cuerpos, asuntos ni datos de contacto. Ver `subgroups.csv` y curvas PNG.

## 7. Comparación con B3

| metric | value | baseline | delta | historical_B3 |
| --- | --- | --- | --- | --- |
| accuracy | 0.962748 | 0.967715 | -0.004967 | 0.967715 |
| precision | 0.976720 | 0.979894 | -0.003175 | 0.979894 |
| recall | 0.975687 | 0.978858 | -0.003171 | 0.978858 |
| f1 | 0.976203 | 0.979376 | -0.003173 | 0.979376 |
| ap | 0.998031 | 0.998104 | -0.000073 | 0.998104 |
| fp | 22 | 19 | 3 | 19.000000 |
| fn | 23 | 20 | 3 | 20.000000 |
| fpr | 0.083969 | 0.072519 | 0.011450 |  |
| fnr | 0.024313 | 0.021142 | 0.003171 |  |

Baseline: reproducción de esta campaña; columna historical_B3: resultados publicados, no una nueva evaluación.

## 8. Interpretación

Observado en validation: FP +3, FN +3, precision -0.003175, recall -0.003171. Brecha F1 train-validation: 0.022101.
Posible explicación: Quitar pesos mide si el equilibrio por árbol favorece falsos positivos. La hipótesis no prueba causalidad ni generalización externa.
La validación ya fue utilizada históricamente; una búsqueda adaptativa puede sobreajustarla.

## 9. Decisión

Descartado por criterios. Motivos: F1 por debajo del piso, precision inferior a B3, reducción de FP insuficiente
La menor cantidad de FP no basta si aumentan demasiado los FN.

## 10. Próximo experimento

No combinar esta configuración automáticamente; comparar otras intervenciones y sus compromisos.
Ningún artefacto se promueve a producción; continúa pendiente la validación externa.
