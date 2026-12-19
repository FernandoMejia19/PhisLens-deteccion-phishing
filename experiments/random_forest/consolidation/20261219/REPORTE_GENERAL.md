# PhisLens: de B3 a RF-012 y preparación de validación externa

**Estado:** investigación interna terminada; validación externa pendiente. **Referencia vigente:** B3.
**Datos de esta explicación:** campaña `20261219T134600Z-0df05465`, validation original de 1208 mensajes y tres folds agrupados del train original. No se entrenaron modelos para este reporte.

## Cómo leer los resultados

Un **falso positivo (FP)** es un mensaje legítimo marcado como phishing. Un **falso negativo (FN)** es phishing que pasa como legítimo. Precision responde «de las alertas, ¿cuántas eran phishing?»; recall responde «del phishing real, ¿cuánto detectamos?»; F1 resume ambas. Una reducción de FP que deja pasar más phishing no se acepta automáticamente.

![FP y FN en validation](comparacion_fp_fn.png)

| Modelo | FP | FN | Precision | Recall | F1 | Decisión |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| B3 | 19 | 20 | 97.99% | 97.89% | 97.94% | Referencia congelada |
| RF-010 | 16 | 21 | 98.30% | 97.78% | 98.04% | Mejora parcial; un FN extra |
| RF-012 | 16 | 17 | 98.31% | 98.20% | 98.25% | Candidato experimental |
| RF-015 | 19 | 15 | 98.00% | 98.41% | 98.21% | Descartado: no baja FP |

## Fase 0. Recuperar la evidencia anterior

Se consultaron los parámetros y métricas guardados en MLflow. B3 usa 300 árboles, profundidad máxima 35, hoja mínima 2, división mínima 2, `max_features=sqrt`, `bootstrap=True`, `class_weight=balanced_subsample` y Gini. RF-010 solo cambia `bootstrap=False` y división mínima 8. La hipótesis registrada para RF-010 era combinar dos intervenciones previamente prometedoras, RF-007 y RF-003. **No sabemos cuánto de la diferencia se debe a cada parámetro**, pues cambiaron juntos y la ponderación efectiva de clases depende del remuestreo.

RF-010 corrigió cuatro errores de B3 e introdujo dos: tres FP y un FN corregidos, dos FN nuevos. La diferencia pareada no fue concluyente (`p=0.6875`). Se decidió investigar nuevos cambios sin reemplazar B3.

## Fase 1. Complejidad de árboles, RF-011

Se compararon cambios acotados en profundidad, hoja y división. Limitar profundidad a 25 mantuvo los mismos 16 FP y 21 FN de RF-010. Permitir hojas de uno redujo FN a 17 pero dejó 19 FP. Usar división mínima 4 produjo 17 FP y 20 FN, con F1 98.04%: cumple el criterio interno y evita el FN adicional de RF-010, aunque la mejora es pequeña. **Decisión:** conservar `split_4` como intervención prometedora para comparación, sin afirmar causalidad general.

## Fase 2. Diversidad del bosque, RF-012

Se ensayó `max_features=0.05` manteniendo lo demás como RF-010. Resultado: 16 FP, 17 FN, F1 98.25%. Esta configuración corrigió siete errores de B3 y añadió un FN; las transiciones están en los CSV de errores. Reducir a 200 árboles dio 15 FP pero 21 FN, así que se descartó por detección. Muestrear 80% por árbol dio 19 FP y 25 FN. **Decisión:** RF-012 `features_005` es el mejor candidato interno por reducir ambos tipos de error frente a B3 y superar a RF-010 en FN.

![Distribución de probabilidades de RF-012](../../extended_campaigns/20261219T134600Z-0df05465/RF-012/features_005/errors/probability_distribution.png)

La mediana de probabilidad para los 262 legítimos bajó de 0.139 en B3 a 0.063 en RF-012; para los 946 phishing subió de 0.993 a 0.997. Esto describe el corpus de validation y no demuestra calibración externa.

## Fase 3. Pesos y criterio, RF-013

Eliminar `class_weight` produjo 22 FP y 21 FN. Cambiar Gini por entropía produjo 16 FP y 22 FN. Ninguna variante mejoró el balance buscado. **Decisión:** no incorporarlas al candidato.

## Fase 4. Umbrales, RF-014

Se recorrieron umbrales de 0.35 a 0.65 sobre probabilidades de RF-010 obtenidas en validation, sin reentrenar. Por ejemplo, 0.45 da 20 FP y 18 FN; 0.55 da 14 FP y 26 FN. Ninguno satisfizo simultáneamente menos FP que B3, FN no superiores a B3 y F1 al menos igual a B3. **Decisión:** conservar 0.50. Los umbrales no se eligieron con test.

![FP y FN frente al umbral](../../extended_campaigns/20261219T134600Z-0df05465/RF-014/threshold_fp_fn.png)

![Curva Precision Recall](../../extended_campaigns/20261219T134600Z-0df05465/RF-014/precision_recall.png)

## Fase 5. Combinar intervenciones, RF-015

Se combinaron las dos intervenciones elegibles sobre el padre RF-010: `max_features=0.05` y `min_samples_split=4`. Dio 19 FP y 15 FN, F1 98.21%. A pesar de mejorar FN, dejó los mismos FP de B3. **Decisión:** descartar la combinación bajo los criterios fijados; no seleccionar únicamente por FN o F1.

## Fase 6. Consistencia agrupada, RF-016

Los tres modelos se evaluaron en exactamente los mismos tres folds estratificados por clase y separados por `related_group_id`, usando exclusivamente train. Cada fold tiene 1877 mensajes retenidos. RF-012 logró F1 mayor que B3 en los tres, pero en el fold 0 tuvo 25 FP frente a 22 de RF-010 y en el fold 2 tuvo 29 frente a 26. La mejora no es uniforme en FP.

![F1 por fold agrupado](f1_por_fold.png)

| Modelo | F1 medio ± DE | Precision media ± DE | Recall medio ± DE | FP medio | FN medio |
| --- | ---: | ---: | ---: | ---: | ---: |
| B3 | 0.973929 ± 0.001768 | 0.979400 ± 0.001071 | 0.968530 ± 0.004530 | 30.00 | 46.33 |
| RF-010 | 0.975344 ± 0.001889 | 0.983434 ± 0.001286 | 0.967398 ± 0.004713 | 24.00 | 48.00 |
| RF-012 | 0.976895 ± 0.002106 | 0.982155 ± 0.001748 | 0.971700 ± 0.004320 | 26.00 | 41.67 |

La comparación pareada B3–RF-012 en validation corrigió 7 errores e introdujo 1. McNemar exacto dio `p=0.0703125`. El intervalo descriptivo por bootstrap de grupos para la diferencia RF-012 menos B3 abarca cero tanto en FP `[-6, 0]` como en FN `[-8, 0.525]`. Tres folds, validation reutilizada y selección entre variantes **no permiten afirmar superioridad estadística**.

## Fase 7. Diagnóstico de errores

![Errores por longitud, con denominadores](errores_por_longitud.png)

RF-012 conserva 16 FP, todos en correo: 7 de `spaphish_v5` y 9 de `spearphishmx_v1`. Conserva 17 FN: 13 y 4 de esas mismas fuentes, respectivamente. Los 17 FN están en mensajes de más de 312 caracteres; 6 de los 40 phishing de más de 1200 caracteres fueron FN. Esto justifica una revisión humana de mensajes largos, pero no prueba que la longitud cause el error. Los informes [FP](FALSOS_POSITIVOS.md) y [FN](FALSOS_NEGATIVOS.md) presentan probabilidades, patrones y límites de interpretación. La barra de 100% de FP en mensajes ≤100 caracteres corresponde a **1 caso de 1**, no a una estimación estable.

## Conclusión y siguientes pasos

RF-012 merece una evaluación externa pareada sobre registros independientes y verificados. B3 sigue congelado como referencia. Las cinco capturas EXT-001 a EXT-005 tienen OCR local, pero no transcripción humana ni etiquetas verificadas: **la validación externa no está completada**. El siguiente trabajo es la revisión humana, la auditoría de procedencia y duplicados y, solo con un corpus suficiente predefinido, la comparación externa sin reajustar modelos ni umbrales.

Documentos: [congelamiento](CONSOLIDACION_MODELOS.md) · [validación externa](PREPARACION_VALIDACION_EXTERNA.md) · [investigación RF](PROPUESTA_RF_SECUNDARIA.md) · [arquitectura SVM](ARQUITECTURA_SVM.md). Los [datos de diagnóstico](error_diagnostics.json) y el [manifiesto verificable](freeze_manifest.json) permiten revisar las cifras sin exponer texto de mensajes.
