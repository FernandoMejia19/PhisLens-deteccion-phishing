# Propuesta secundaria de Random Forest, sin ejecución

**Objetivo:** explicar la sensibilidad local del candidato RF-012 sin reutilizar validation como prueba confirmatoria. Ningún experimento de este documento fue entrenado. B3 permanece congelado.

## Evidencia que guía la propuesta

- `max_features=0.05` sobre el contexto de RF-010 produjo 16 FP y 17 FN; `max_features=0.1` en B3 histórico dio 23 FP y 17 FN. Como los contextos difieren, no se infiere una curva monotónica.
- `min_samples_leaf=1` con RF-010 dio 19 FP y 17 FN. `min_samples_leaf=4` en B3 anterior dio 18 FP y 29 FN. No hay base para escogerlo sin otra evaluación.
- Profundidad 25 sobre RF-010 reprodujo 16 FP y 21 FN; profundidad 20 en el histórico B3 dio 20 FP y 22 FN.
- Entropía sobre RF-010 dio 16 FP y 22 FN; no mejora FN.
- 200 árboles sobre RF-010 dio 15 FP y 21 FN. 450 árboles sobre B3 anterior dio 21 FP y 20 FN. El número de árboles por sí solo no muestra una mejora clara.

## Plan acotado si existe un nuevo conjunto de desarrollo

| Pregunta | Comparación sugerida | Condición de interpretación |
| --- | --- | --- |
| Sensibilidad de `max_features` | 0.03, 0.05, 0.07 alrededor de RF-012 | Mismos folds nuevos; no escoger por el mínimo FP aislado. |
| Hojas | 1, 2, 3 con los demás parámetros de RF-012 fijos | Registrar FP, FN y brecha train–validation. |
| Profundidad | 25, 35, 45 con los demás parámetros fijos | Revisar estabilidad y sobreajuste. |
| Criterio | Gini frente a entropía sobre RF-012 | Contrastar con la evidencia negativa de RF-013. |
| Tamaño del bosque | 200, 300, 450 sobre RF-012 | Separar costo computacional de calidad. |

Diseño progresivo: primero comparaciones de un factor predefinidas y un presupuesto limitado; solo después una interacción justificada. Registrar hipótesis antes de ejecutar, semillas, hashes, tiempos, errores pareados, medias por fold e intervalos. No usar test ni el corpus externo reservado para seleccionar. Dado que validation ya se consultó varias veces, una futura selección necesita nuevos datos de desarrollo independientes o CV anidada diseñada antes de observar resultados. Reservar un conjunto final verdaderamente intacto para la evaluación confirmatoria. No afirmar superioridad por explorar más combinaciones sobre las mismas filas.

## TF-IDF en una línea de investigación separada

Cambiar vocabulario, n-gramas, `min_df`, `max_df`, tokenización o `SelectKBest` cambia la representación, no solo el bosque. Mantener esos experimentos en otra campaña y comparar primero contra el pipeline RF fijo, con las mismas garantías de particiones, hashes y reporte. Evitar combinar cambios TF-IDF y RF en una sola intervención inicial, pues impediría atribuir el efecto observado.

**Decisión actual:** no iniciar otra búsqueda. La prioridad es conseguir evidencia externa humana y suficientemente independiente.
