# RF-009 — Random Forest, fase 4

## 1. Identificación

Fecha UTC: 2026-12-17T21:55:18.673725+00:00. Campaña: 20261217T215104Z-f6ded687. MLflow run: a6a53d7b5b60422980029d7479b907b1.
Dataset: phishing_master_binary_es.csv, versión spanish_content_filter_v1.
SHA-256: `41655cc8ce75c46f10f526c5e089a742b7fe652d98858bae705fd0cba4fdeaeb`. Modelo: `6023b451b9f39c9995f399d40abe6b966fdade4dd321a864a10755248582cb0d`.
Split: train=5631, validation=1208; test no utilizado. Semilla: 42.

## 2. Objetivo

Reducir falsos positivos manteniendo detección competitiva y la representación original de B3.

## 3. Hipótesis

Pesos globales frente a balanced_subsample pueden estabilizar divisiones.

Evidencia disponible antes de ejecutar: ver `prior_evidence.json`.

## 4. Configuración

Cambios respecto a B3: `{"class_weight": "balanced"}`.
Umbral: 0.5 (clase positiva si p > umbral; empate en clase 0).
Modelo reutilizado de: entrenamiento nuevo.
Hiperparámetros completos de Random Forest:

```json
{
  "bootstrap": true,
  "ccp_alpha": 0.0,
  "class_weight": "balanced",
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
Tiempo fit de esta ejecución: 16.6951 s.
En análisis de umbral no se reentrena; tiempo predict corresponde a probabilidades cacheadas del padre.

## 5. Resultados

| partition | accuracy | precision | recall | f1 | ap | tn | fp | fn | tp | fpr | fnr | prediction_seconds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | 0.987924 | 1.000000 | 0.984605 | 0.992243 | 0.999995 | 1214 | 0 | 68 | 4349 | 0.000000 | 0.015395 | 8.287599 |
| validation | 0.963576 | 0.987041 | 0.966173 | 0.976496 | 0.998070 | 250 | 12 | 32 | 914 | 0.045802 | 0.033827 | 1.725731 |

## 6. Análisis de errores

```json
{
  "false_positives": {
    "count": 12,
    "by_source": {
      "spearphishmx_v1": 9,
      "spaphish_v5": 3
    },
    "by_channel": {
      "email": 12
    },
    "median_length": 570.5,
    "with_url": 6
  },
  "false_negatives": {
    "count": 32,
    "by_source": {
      "spaphish_v5": 22,
      "spearphishmx_v1": 10
    },
    "by_channel": {
      "email": 32
    },
    "median_length": 726.5,
    "with_url": 22
  }
}
```

Patrones descriptivos por fuente, canal, longitud y URLs; no constituyen revisión semántica de etiquetas.
CSV sin cuerpos, asuntos ni datos de contacto. Ver `subgroups.csv` y curvas PNG.

## 7. Comparación con B3

| metric | value | baseline | delta | historical_B3 |
| --- | --- | --- | --- | --- |
| accuracy | 0.963576 | 0.967715 | -0.004139 | 0.967715 |
| precision | 0.987041 | 0.979894 | 0.007147 | 0.979894 |
| recall | 0.966173 | 0.978858 | -0.012685 | 0.978858 |
| f1 | 0.976496 | 0.979376 | -0.002880 | 0.979376 |
| ap | 0.998070 | 0.998104 | -0.000034 | 0.998104 |
| fp | 12 | 19 | -7 | 19.000000 |
| fn | 32 | 20 | 12 | 20.000000 |
| fpr | 0.045802 | 0.072519 | -0.026718 |  |
| fnr | 0.033827 | 0.021142 | 0.012685 |  |

Baseline: reproducción de esta campaña; columna historical_B3: resultados publicados, no una nueva evaluación.

## 8. Interpretación

Observado en validation: FP -7, FN +12, precision +0.007147, recall -0.012685. Brecha F1 train-validation: 0.015747.
Posible explicación: Pesos globales frente a balanced_subsample pueden estabilizar divisiones. La hipótesis no prueba causalidad ni generalización externa.
La validación ya fue utilizada históricamente; una búsqueda adaptativa puede sobreajustarla.

## 9. Decisión

Descartado por criterios. Motivos: recall por debajo del piso, F1 por debajo del piso
La menor cantidad de FP no basta si aumentan demasiado los FN.

## 10. Próximo experimento

No combinar esta configuración automáticamente; comparar otras intervenciones y sus compromisos.
Ningún artefacto se promueve a producción; continúa pendiente la validación externa.
