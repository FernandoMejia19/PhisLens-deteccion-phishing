# RF-011_split_4

Hipótesis: Valor intermedio entre 2 y 8 con bootstrap desactivado para explorar el compromiso.

Cambios: `{"min_samples_split": 4, "bootstrap": false}`. Fit: 17.747 s. Modelo SHA-256: `688d4d9d2575c6877c4d24ee3fb72fc17f1cad6ec27d129fb6c92aef5c673fca`.

| partition | precision | recall | f1 | ap | tn | fp | fn | tp | fpr | fnr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | 1.000000 | 0.998868 | 0.999434 | 1.000000 | 1214 | 0 | 5 | 4412 | 0.000000 | 0.001132 |
| validation | 0.981972 | 0.978858 | 0.980413 | 0.998251 | 245 | 17 | 20 | 926 | 0.064885 | 0.021142 |

Comparación pareada con B3 en `errors/paired_statistics.json`. Los CSV de mensajes completos están solo en `private_messages/` local, excluido de Git y MLflow.

Decisión: prometedor; motivos: cumple criterios. Siguiente paso: comparar resultados de otras fases y estabilidad agrupada.
