# RF-012_sample_080

Hipótesis: Con bootstrap activo y split=8, muestrear 80% por árbol mide estabilidad de remuestreo.

Cambios: `{"max_samples": 0.8, "min_samples_split": 8}`. Fit: 13.974 s. Modelo SHA-256: `8c63f8bddeebc8bf50a9b4b7e86b584ca4c1c0b1117884ff4a21ce39c1ad984b`.

| partition | precision | recall | f1 | ap | tn | fp | fn | tp | fpr | fnr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | 0.998625 | 0.986416 | 0.992483 | 0.999897 | 1208 | 6 | 60 | 4357 | 0.004942 | 0.013584 |
| validation | 0.979787 | 0.973573 | 0.976670 | 0.997952 | 243 | 19 | 25 | 921 | 0.072519 | 0.026427 |

Comparación pareada con B3 en `errors/paired_statistics.json`. Los CSV de mensajes completos están solo en `private_messages/` local, excluido de Git y MLflow.

Decisión: descartado; motivos: FP no disminuyen frente a B3, FN aumentan frente a B3, precision cae frente a B3, recall cae más de 0.005, F1 cae frente a B3, sin mejora de errores frente a RF-010. Siguiente paso: comparar resultados de otras fases y estabilidad agrupada.
