# Interpretación de la campaña extendida

## B3 y RF-010 recuperados de MLflow

B3 (RF-001) usa 300 árboles, `max_depth=35`, `min_samples_leaf=2`,
`min_samples_split=2`, `max_features=sqrt`, `bootstrap=True`, criterio Gini
y `class_weight=balanced_subsample`. RF-010 conserva esos parámetros excepto
`bootstrap=False` y `min_samples_split=8`. La hipótesis registrada para RF-010
fue combinar las intervenciones previamente prometedoras RF-007 y RF-003.
No se puede atribuir el efecto de RF-010 a uno solo de esos parámetros: ambos
cambian y la ponderación efectiva de `balanced_subsample` depende de bootstrap.
Los valores completos y los run IDs están en `../historical_mlflow_audit.json`.

| Modelo | Matriz de confusión `[[TN, FP], [FN, TP]]` | FP | FN | Precision | Recall | F1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| B3 | `[[243,19],[20,926]]` | 19 | 20 | 0.979894 | 0.978858 | 0.979376 |
| RF-010 | `[[246,16],[21,925]]` | 16 | 21 | 0.982997 | 0.977801 | 0.980392 |
| RF-012 `features_005` | `[[246,16],[17,929]]` | 16 | 17 | 0.983069 | 0.982030 | 0.982549 |

RF-010 corrigió cuatro errores de B3 e introdujo dos: corrigió tres FP y un
FN, e introdujo dos FN. McNemar exacto da `p=0.6875`; la diferencia no es
evidencia suficiente de superioridad. RF-012 corrigió siete errores de B3
(tres FP y cuatro FN) e introdujo un FN. McNemar exacto da `p=0.0703125`.
El bootstrap por grupos de la diferencia RF-012 menos B3 da un intervalo
descriptivo del 95% de `[-6,0]` FP y `[-8,0.525]` FN; ambos alcanzan cero.
La validación reutilizada y la selección entre variantes impiden interpretar
estos valores como confirmación estadística independiente.

## Resultado de las intervenciones

- RF-011: `split_4` dio 17 FP, 20 FN y F1 0.980413; `leaf_1` bajó FN a 17,
  pero dejó 19 FP. `depth_25` reprodujo 16 FP y 21 FN de RF-010.
- RF-012: `features_005` dio 16 FP, 17 FN y F1 0.982549. `trees_200` dio
  15 FP, pero 21 FN. `sample_080` empeoró a 19 FP y 25 FN.
- RF-013: quitar pesos dio 22 FP y 21 FN; entropía dio 16 FP y 22 FN.
- RF-014: ningún umbral de RF-010 explorado entre 0.35 y 0.65 cumplió a la
  vez FP < 19, FN <= 20 y F1 >= B3. Por ejemplo, 0.45 dio 20 FP y 18 FN;
  0.55 dio 14 FP y 26 FN. Se conserva 0.50 para comparar.
- RF-015: la combinación de `max_features=0.05` y `min_samples_split=4`
  produjo 19 FP y 15 FN; se descarta porque no reduce FP frente a B3.

Los CSV públicos de cada modelo contienen hashes SHA-256 de identificadores,
probabilidades, longitud, fuente, modalidad y estado del error.
Para RF-012, cinco errores corregidos y el nuevo error pertenecen a
`spaphish_v5/email`; otros dos corregidos pertenecen a `spearphishmx_v1/email`.
Los tokens frecuentes, como `cuenta` y `correo`, son descripciones de los
mensajes errados, no causas comprobadas de la predicción. Los CSV con el texto
completo están solo en `../private_messages/`, excluidos de Git y MLflow.

## Consistencia y decisión

En RF-016, los mismos tres folds estratificados y agrupados del train original
dieron F1 medio ± desviación estándar de 0.973929 ± 0.001768 para B3,
0.975344 ± 0.001889 para RF-010 y 0.976895 ± 0.002106 para RF-012. RF-012
superó el F1 de B3 en cada fold, pero tres folds no bastan para declarar
superioridad estadística. El F1 de train y validation de RF-012 es 0.998640 y
0.982549, respectivamente: la brecha de 0.016091 no supera el límite fijado,
aunque requiere vigilancia de generalización.

**Decisión:** RF-012 `features_005` queda como candidato experimental para
evaluación externa independiente. B3 sigue siendo la referencia congelada;
ningún modelo se reemplazó automáticamente. No se usó test para ajustar ni
seleccionar parámetros o umbrales.
