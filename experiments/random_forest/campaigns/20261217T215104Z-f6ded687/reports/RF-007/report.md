# RF-007 — Random Forest, fase 3

## 1. Identificación

Fecha UTC: 2026-12-17T21:54:25.378526+00:00. Campaña: 20261217T215104Z-f6ded687. MLflow run: 4151dd1893ea45328145c366bcdf1bfa.
Dataset: phishing_master_binary_es.csv, versión spanish_content_filter_v1.
SHA-256: `41655cc8ce75c46f10f526c5e089a742b7fe652d98858bae705fd0cba4fdeaeb`. Modelo: `27edaafd5b01475af6da11933f7114869a51f9e087ce8f1d8865eeb6375eb352`.
Split: train=5631, validation=1208; test no utilizado. Semilla: 42.

## 2. Objetivo

Reducir falsos positivos manteniendo detección competitiva y la representación original de B3.

## 3. Hipótesis

Quitar remuestreo permite medir el aporte de diversidad de bootstrap.

Evidencia disponible antes de ejecutar: ver `prior_evidence.json`.

## 4. Configuración

Cambios respecto a B3: `{"bootstrap": false}`.
Umbral: 0.5 (clase positiva si p > umbral; empate en clase 0).
Modelo reutilizado de: entrenamiento nuevo.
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
Tiempo fit de esta ejecución: 17.4229 s.
En análisis de umbral no se reentrena; tiempo predict corresponde a probabilidades cacheadas del padre.

## 5. Resultados

| partition | accuracy | precision | recall | f1 | ap | tn | fp | fn | tp | fpr | fnr | prediction_seconds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | 0.999112 | 1.000000 | 0.998868 | 0.999434 | 1.000000 | 1214 | 0 | 5 | 4412 | 0.000000 | 0.001132 | 6.654460 |
| validation | 0.969371 | 0.981972 | 0.978858 | 0.980413 | 0.998251 | 245 | 17 | 20 | 926 | 0.064885 | 0.021142 | 1.334480 |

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
    "with_url": 7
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
    "median_length": 726.5,
    "with_url": 14
  }
}
```

Patrones descriptivos por fuente, canal, longitud y URLs; no constituyen revisión semántica de etiquetas.
CSV sin cuerpos, asuntos ni datos de contacto. Ver `subgroups.csv` y curvas PNG.

## 7. Comparación con B3

| metric | value | baseline | delta | historical_B3 |
| --- | --- | --- | --- | --- |
| accuracy | 0.969371 | 0.967715 | 0.001656 | 0.967715 |
| precision | 0.981972 | 0.979894 | 0.002078 | 0.979894 |
| recall | 0.978858 | 0.978858 | 0.000000 | 0.978858 |
| f1 | 0.980413 | 0.979376 | 0.001037 | 0.979376 |
| ap | 0.998251 | 0.998104 | 0.000147 | 0.998104 |
| fp | 17 | 19 | -2 | 19.000000 |
| fn | 20 | 20 | 0 | 20.000000 |
| fpr | 0.064885 | 0.072519 | -0.007634 |  |
| fnr | 0.021142 | 0.021142 | 0.000000 |  |

Baseline: reproducción de esta campaña; columna historical_B3: resultados publicados, no una nueva evaluación.

## 8. Interpretación

Observado en validation: FP -2, FN +0, precision +0.002078, recall +0.000000. Brecha F1 train-validation: 0.019021.
Posible explicación: Quitar remuestreo permite medir el aporte de diversidad de bootstrap. La hipótesis no prueba causalidad ni generalización externa.
La validación ya fue utilizada históricamente; una búsqueda adaptativa puede sobreajustarla.

## 9. Decisión

Prometedor. Motivos: Cumple los pisos configurados y mejora FP y precision.
La menor cantidad de FP no basta si aumentan demasiado los FN.

## 10. Próximo experimento

Explorar combinaciones con otras mejoras elegibles y analizar el umbral en validation.
Ningún artefacto se promueve a producción; continúa pendiente la validación externa.
