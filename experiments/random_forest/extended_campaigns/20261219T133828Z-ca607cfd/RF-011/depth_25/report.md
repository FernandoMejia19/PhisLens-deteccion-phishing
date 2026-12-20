# RF-011_depth_25

Hipótesis: Partir de RF-010 y limitar profundidad a 25; comprobar si reduce ajuste sin elevar FN.

Cambios: `{"max_depth": 25, "min_samples_split": 8, "bootstrap": false}`. Fit: 16.547 s. Modelo SHA-256: `a6b46d16c4b41a969dfa44324a223cfb870e7c64c8404fe946905068d97ac209`.

| partition | precision | recall | f1 | ap | tn | fp | fn | tp | fpr | fnr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | 1.000000 | 0.996151 | 0.998072 | 1.000000 | 1214 | 0 | 17 | 4400 | 0.000000 | 0.003849 |
| validation | 0.982997 | 0.977801 | 0.980392 | 0.998238 | 246 | 16 | 21 | 925 | 0.061069 | 0.022199 |

Comparación pareada con B3 en `errors/paired_statistics.json`. Los CSV de mensajes completos están solo en `private_messages/` local, excluido de Git y MLflow.

Decisión: descartado; motivos: FN aumentan frente a B3, sin mejora de errores frente a RF-010. Siguiente paso: comparar resultados de otras fases y estabilidad agrupada.
