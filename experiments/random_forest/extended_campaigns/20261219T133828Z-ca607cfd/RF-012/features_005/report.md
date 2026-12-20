# RF-012_features_005

Hipótesis: Menos variables por división puede diversificar árboles; comprobar FP y FN.

Cambios: `{"max_features": 0.05, "min_samples_split": 8, "bootstrap": false}`. Fit: 23.669 s. Modelo SHA-256: `f28b2be17ae2dcb3f162dddcc99e4d1bbabe41a19cfa2e2f05606e7029bf2ba3`.

| partition | precision | recall | f1 | ap | tn | fp | fn | tp | fpr | fnr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | 1.000000 | 0.997283 | 0.998640 | 1.000000 | 1214 | 0 | 12 | 4405 | 0.000000 | 0.002717 |
| validation | 0.983069 | 0.982030 | 0.982549 | 0.998396 | 246 | 16 | 17 | 929 | 0.061069 | 0.017970 |

Comparación pareada con B3 en `errors/paired_statistics.json`. Los CSV de mensajes completos están solo en `private_messages/` local, excluido de Git y MLflow.

Decisión: prometedor; motivos: cumple criterios. Siguiente paso: comparar resultados de otras fases y estabilidad agrupada.
