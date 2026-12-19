# Arquitectura experimental reutilizable para SVM

Este documento revisa la estructura actual; **no implementa ni entrena SVM**. El objetivo es preservar el contrato de datos y la comparación justa entre algoritmos.

## Componentes reutilizables

| Componente actual | Uso futuro con SVM | Ajuste necesario |
| --- | --- | --- |
| `data.py` y `config.py` | Auditoría SHA-256, versiones, IDs, grupos y particiones originales | Parametrizar el nombre de algoritmo sin relajar el bloqueo de test. |
| `original.inputs()` | Allowlist de las ocho columnas y construcción de rasgos | Mantener exactamente el mismo contrato cuando se compare RF y SVM. |
| Pipeline TF-IDF/estructural | Base de representación | Separar configuración común de constructor RF; ajustar vectorizadores solo dentro de cada fold de train. |
| `evaluator.py` | Métricas, matrices y probabilidades | Definir interfaz de puntaje: `predict_proba` para RF; para SVM `decision_function` o probabilidad calibrada **solo con train**. Un margen SVM no es una probabilidad. |
| `extended_analysis.py` | CSV de FP/FN, transiciones, longitud, fuente y patrones | Requerir puntajes comparables antes de generar histogramas o curvas de umbral. |
| `mlflow_logger.py` y reportes | Runs, hipótesis, versiones, gráficas y comparación | Añadir tag `algorithm`, nombre de experimento y parámetros propios de SVM. |
| CV agrupada | Mismos folds para comparación pareada | El ajuste de escala, selección, calibración y SVM debe ocurrir **dentro** de cada fold. |
| Validación externa | Auditoría de independencia y etiquetas humanas | Mantener modelos y umbrales congelados; extender evaluador pareado solo tras definir contrato SVM. |

## Interfaz propuesta

Un constructor `build_pipeline(algorithm, config, seed)` devuelve un estimador scikit-learn con `fit`, `predict` y una interfaz explícita `score_positive`. Un adaptador de evaluación recibe `y_true`, `score_positive`, umbral fijado y metadatos; genera métricas, curvas, errores y MLflow sin conocer el algoritmo. La configuración de representación se registra separada de hiperparámetros del clasificador. El artefacto congelado incluye hash, clases `[0,1]`, versiones y regla de umbral.

Para SVM lineal, `decision_function` da un margen cuyo cero suele determinar clase, pero no equivale a `predict_proba`. Si se requieren probabilidades comparables, calibrar dentro de train con grupos separados y guardar el calibrador dentro del pipeline. La calibración debe evaluarse aparte; jamás usar validation, test o corpus externo para ajustarla. Evitar comparar curvas de umbral de RF y SVM sobre escalas distintas sin una definición común del puntaje.

## Riesgos a probar antes de implementar

1. Fuga por vectorización o selección ajustada fuera del fold.
2. Incompatibilidad de `sparse`/`dense` y memoria en SVM no lineal.
3. Uso accidental de metadatos o etiquetas como características.
4. Calibración no agrupada cuando hay mensajes relacionados.
5. Diferencias de versión o serialización de transformadores propios.
6. Comparación sesgada si cada algoritmo usa particiones o criterios distintos.

**Decisión:** reutilizar auditoría, pipeline de rasgos, métricas, errores, MLflow y reportes mediante interfaces comunes; mantener una campaña SVM propia y un plan previo. No modificar B3 ni RF-012 durante esa preparación.
