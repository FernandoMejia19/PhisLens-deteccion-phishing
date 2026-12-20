# RF-011_leaf_1

Hipótesis: Partir de RF-010 y permitir hojas de uno; podría recuperar FN, con riesgo de FP.

Cambios: `{"min_samples_leaf": 1, "min_samples_split": 8, "bootstrap": false}`. Fit: 16.801 s. Modelo SHA-256: `e21306649685d2670b32b915f58da3385223ba5cc37fbe804a20b033e7c5dc6c`.

| partition | precision | recall | f1 | ap | tn | fp | fn | tp | fpr | fnr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1214 | 0 | 0 | 4417 | 0.000000 | 0.000000 |
| validation | 0.979958 | 0.982030 | 0.980993 | 0.998244 | 243 | 19 | 17 | 929 | 0.072519 | 0.017970 |

Comparación pareada con B3 en `errors/paired_statistics.json`. Los CSV de mensajes completos están solo en `private_messages/` local, excluido de Git y MLflow.

Decisión: descartado; motivos: FP no disminuyen frente a B3. Siguiente paso: comparar resultados de otras fases y estabilidad agrupada.
