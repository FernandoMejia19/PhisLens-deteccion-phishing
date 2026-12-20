# RF-013_criterion_entropy

Hipótesis: Cambiar impureza Gini por entropía manteniendo RF-010; comprobar errores.

Cambios: `{"criterion": "entropy", "min_samples_split": 8, "bootstrap": false}`. Fit: 19.431 s. Modelo SHA-256: `8a7317f501cdc3247bb09c0d9a62a4ee8c4f139af516e22357fb279ff78b9381`.

| partition | precision | recall | f1 | ap | tn | fp | fn | tp | fpr | fnr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | 1.000000 | 0.999321 | 0.999660 | 1.000000 | 1214 | 0 | 3 | 4414 | 0.000000 | 0.000679 |
| validation | 0.982979 | 0.976744 | 0.979852 | 0.998115 | 246 | 16 | 22 | 924 | 0.061069 | 0.023256 |

Comparación pareada con B3 en `errors/paired_statistics.json`. Los CSV de mensajes completos están solo en `private_messages/` local, excluido de Git y MLflow.

Decisión: descartado; motivos: FN aumentan frente a B3, sin mejora de errores frente a RF-010. Siguiente paso: comparar resultados de otras fases y estabilidad agrupada.
