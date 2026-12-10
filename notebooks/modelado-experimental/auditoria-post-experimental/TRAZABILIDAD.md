# Trazabilidad de la auditoría

## Alcance

La auditoría se ejecutó sobre los archivos existentes de la fase experimental. No se modificó ninguno de ellos.
El inventario con tamaño y SHA-256 está en `resultados/inventario_artefactos_previos.csv`.

## Entradas principales

| Evidencia | Uso |
| --- | --- |
| `splits/binary/{train,validation,test}.csv` | Grupos, distribuciones y reproducción del detector binario. |
| `splits/types/{train,validation,test}.csv` | Grupos, distribuciones y análisis del clasificador de modalidades. |
| `splits/*/manifest.json` | Estrategia, hashes de origen y controles declarados. |
| `artifacts/*_best_pipeline.joblib` | Reproducción de predicciones sin reajuste. |
| `artifacts/*_best_pipeline.json` | Configuración, clase positiva, hashes y métricas reportadas. |
| `reports/metrics/*.csv` | Métricas y matrices publicadas. |
| `reports/error_analysis/*.csv` | Predicciones y errores publicados. |
| `reports/03_resultados_modelos.ipynb` | Verificación de ejecución completa. |
| `src/prepare_splits.py` y `src/experiments.py` | Revisión estática del flujo de partición, ajuste y evaluación. |

## Procedimiento

1. Se recalcularon hashes de datasets fuente y Joblib.
2. Se comprobaron cobertura de IDs y solapamientos de `related_group_id`.
3. Se cargó cada Joblib y se repitió `predict` y el cálculo de métricas sobre su test guardado.
4. Se compararon las predicciones y métricas recalculadas con los CSV y JSON publicados.
5. Se analizaron los falsos negativos del detector binario frente a los verdaderos positivos del mismo test.
6. Se calcularon métricas descriptivas por fuente y canal, sin reentrenamiento.
7. Se inspeccionaron el vocabulario, el selector y las importancias serializadas del Random Forest.
8. Se contrastó modalidad con fuente y canal mediante tablas de contingencia.

## Salidas

| Archivo | Contenido |
| --- | --- |
| `resultados/verificaciones.csv` | Controles PASS, WARN y evidencia. |
| `resultados/resumen_auditoria.json` | Métricas reproducidas, matriz y metadatos principales. |
| `resultados/distribuciones_particiones.csv` | Clases, fuentes y canales por split. |
| `resultados/comparacion_fn_tp.csv` | Comparación global de falsos negativos y verdaderos positivos. |
| `resultados/comparacion_fn_tp_por_fuente.csv` | Comparación dentro de cada fuente. |
| `resultados/fn_por_cuartil_longitud.csv` | Tasa de falsos negativos por cuartil de longitud. |
| `resultados/fn_por_fuente_canal.csv` | Conteos de falsos negativos por origen. |
| `resultados/posicion_senales_fn_tp.csv` | Zona aproximada de URLs, urgencia y credenciales. |
| `resultados/metricas_por_fuente_canal.csv` | Rendimiento recalculado por subgrupo. |
| `resultados/viabilidad_fuente_fuera_*.csv` | Cobertura de clases para una futura evaluación por fuente. |
| `resultados/asociacion_modalidad_fuente_canal.csv` | Confusión exacta entre modalidad, fuente y canal. |
| `resultados/marcadores_artificiales_por_fuente_clase.csv` | Marcadores de formato por fuente y clase. |
| `resultados/principales_variables_random_forest.csv` | Importancias del modelo serializado. |
| `ejemplos_anonimizados.csv` | Patrones representativos sin nombres, contactos ni URLs. |
| `figuras/*.png` | Longitud de errores y recall por fuente. |

## Definiciones

- La columna reportada como `pr_auc` se calculó con `sklearn.metrics.average_precision_score`. Técnicamente es
  Average Precision, no una integración trapezoidal de la curva precision-recall.
- Las posiciones de señales son proporciones entre 0 y 1 dentro de `subject + message`. Son una heurística de
  auditoría y no una variable usada por el modelo.
- Las densidades por 1.000 caracteres se añadieron solo para evitar comparar conteos brutos de textos con longitudes
  muy distintas.

