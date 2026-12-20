# RF-012_trees_200

Hipótesis: Menos árboles puede mostrar si 300 estabilizan el comportamiento.

Cambios: `{"n_estimators": 200, "min_samples_split": 8, "bootstrap": false}`. Fit: 13.881 s. Modelo SHA-256: `b0e07d8f5082ba05ac2c5d86f584a391cb671a5928955c10c79e1ba13397fd93`.

| partition | precision | recall | f1 | ap | tn | fp | fn | tp | fpr | fnr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | 1.000000 | 0.996830 | 0.998413 | 1.000000 | 1214 | 0 | 14 | 4403 | 0.000000 | 0.003170 |
| validation | 0.984043 | 0.977801 | 0.980912 | 0.998267 | 247 | 15 | 21 | 925 | 0.057252 | 0.022199 |

Comparación pareada con B3 en `errors/paired_statistics.json`. Los CSV de mensajes completos están solo en `private_messages/` local, excluido de Git y MLflow.

Decisión: descartado; motivos: FN aumentan frente a B3. Siguiente paso: comparar resultados de otras fases y estabilidad agrupada.
