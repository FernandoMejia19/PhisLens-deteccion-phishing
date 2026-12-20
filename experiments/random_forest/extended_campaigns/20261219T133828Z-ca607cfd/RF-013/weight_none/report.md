# RF-013_weight_none

Hipótesis: Sin pesos con bootstrap desactivado; medir si se reducen FP sin elevar FN.

Cambios: `{"class_weight": null, "min_samples_split": 8, "bootstrap": false}`. Fit: 17.957 s. Modelo SHA-256: `3d6ab94338d23e9cfc6e51a81509eecdcb861c85d54d70f0f679d952554bd74f`.

| partition | precision | recall | f1 | ap | tn | fp | fn | tp | fpr | fnr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | 0.998869 | 0.999774 | 0.999321 | 1.000000 | 1209 | 5 | 1 | 4416 | 0.004119 | 0.000226 |
| validation | 0.976769 | 0.977801 | 0.977285 | 0.998263 | 240 | 22 | 21 | 925 | 0.083969 | 0.022199 |

Comparación pareada con B3 en `errors/paired_statistics.json`. Los CSV de mensajes completos están solo en `private_messages/` local, excluido de Git y MLflow.

Decisión: descartado; motivos: FP no disminuyen frente a B3, FN aumentan frente a B3, precision cae frente a B3, F1 cae frente a B3, sin mejora de errores frente a RF-010. Siguiente paso: comparar resultados de otras fases y estabilidad agrupada.
