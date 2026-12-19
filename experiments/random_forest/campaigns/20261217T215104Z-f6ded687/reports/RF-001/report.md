# RF-001 — Random Forest, fase 1

## 1. Identificación

Fecha UTC: 2026-12-17T21:51:33.461757+00:00. Campaña: 20261217T215104Z-f6ded687. MLflow run: 6a1a636e51ea4f369b953b0d39b18ae6.
Dataset: phishing_master_binary_es.csv, versión spanish_content_filter_v1.
SHA-256: `41655cc8ce75c46f10f526c5e089a742b7fe652d98858bae705fd0cba4fdeaeb`. Modelo: `ffaeaa4948c9bec3ec7322effd3140ab4fa7d57a418d83795d34b52104716e3e`.
Split: train=5631, validation=1208; test no utilizado. Semilla: 42.

## 2. Objetivo

Reducir falsos positivos manteniendo detección competitiva y la representación original de B3.

## 3. Hipótesis

Reproducir B3 con representación y semilla originales.

Evidencia disponible antes de ejecutar: ver `prior_evidence.json`.

## 4. Configuración

Cambios respecto a B3: `{}`.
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
Tiempo fit de esta ejecución: 15.6265 s.
En análisis de umbral no se reentrena; tiempo predict corresponde a probabilidades cacheadas del padre.

## 5. Resultados

| partition | accuracy | precision | recall | f1 | ap | tn | fp | fn | tp | fpr | fnr | prediction_seconds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | 0.994850 | 0.999545 | 0.993887 | 0.996708 | 0.999990 | 1212 | 2 | 27 | 4390 | 0.001647 | 0.006113 | 6.348406 |
| validation | 0.967715 | 0.979894 | 0.978858 | 0.979376 | 0.998104 | 243 | 19 | 20 | 926 | 0.072519 | 0.021142 | 1.374388 |

## 6. Análisis de errores

```json
{
  "false_positives": {
    "count": 19,
    "by_source": {
      "spaphish_v5": 10,
      "spearphishmx_v1": 9
    },
    "by_channel": {
      "email": 19
    },
    "median_length": 545.0,
    "with_url": 10
  },
  "false_negatives": {
    "count": 20,
    "by_source": {
      "spaphish_v5": 14,
      "spearphishmx_v1": 6
    },
    "by_channel": {
      "email": 20
    },
    "median_length": 770.5,
    "with_url": 15
  }
}
```

Patrones descriptivos por fuente, canal, longitud y URLs; no constituyen revisión semántica de etiquetas.
CSV sin cuerpos, asuntos ni datos de contacto. Ver `subgroups.csv` y curvas PNG.

## 7. Comparación con B3

| metric | value | baseline | delta | historical_B3 |
| --- | --- | --- | --- | --- |
| accuracy | 0.967715 | 0.967715 | 0.000000 | 0.967715 |
| precision | 0.979894 | 0.979894 | 0.000000 | 0.979894 |
| recall | 0.978858 | 0.978858 | 0.000000 | 0.978858 |
| f1 | 0.979376 | 0.979376 | 0.000000 | 0.979376 |
| ap | 0.998104 | 0.998104 | 0.000000 | 0.998104 |
| fp | 19 | 19 | 0 | 19.000000 |
| fn | 20 | 20 | 0 | 20.000000 |
| fpr | 0.072519 | 0.072519 | 0.000000 |  |
| fnr | 0.021142 | 0.021142 | 0.000000 |  |

Baseline: reproducción de esta campaña; columna historical_B3: resultados publicados, no una nueva evaluación.

## 8. Interpretación

Observado en validation: FP +0, FN +0, precision +0.000000, recall +0.000000. Brecha F1 train-validation: 0.017332.
Posible explicación: Reproducir B3 con representación y semilla originales. La hipótesis no prueba causalidad ni generalización externa.
La validación ya fue utilizada históricamente; una búsqueda adaptativa puede sobreajustarla.

## 9. Decisión

Referencia B3. Motivos: reducción de FP insuficiente
La menor cantidad de FP no basta si aumentan demasiado los FN.

## 10. Próximo experimento

Modificar por separado profundidad, mínimo de división y tamaño de hoja.
Ningún artefacto se promueve a producción; continúa pendiente la validación externa.
