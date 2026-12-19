# Comparación extendida

| id | precision | recall | f1 | fp | fn | fpr | fnr |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B3 | 0.979894 | 0.978858 | 0.979376 | 19 | 20 | 0.072519 | 0.021142 |
| RF-010 | 0.982997 | 0.977801 | 0.980392 | 16 | 21 | 0.061069 | 0.022199 |
| RF-011_depth_25 | 0.982997 | 0.977801 | 0.980392 | 16 | 21 | 0.061069 | 0.022199 |
| RF-011_leaf_1 | 0.979958 | 0.982030 | 0.980993 | 19 | 17 | 0.072519 | 0.017970 |
| RF-011_split_4 | 0.981972 | 0.978858 | 0.980413 | 17 | 20 | 0.064885 | 0.021142 |
| RF-012_features_005 | 0.983069 | 0.982030 | 0.982549 | 16 | 17 | 0.061069 | 0.017970 |
| RF-012_trees_200 | 0.984043 | 0.977801 | 0.980912 | 15 | 21 | 0.057252 | 0.022199 |
| RF-012_sample_080 | 0.979787 | 0.973573 | 0.976670 | 19 | 25 | 0.072519 | 0.026427 |
| RF-013_weight_none | 0.976769 | 0.977801 | 0.977285 | 22 | 21 | 0.083969 | 0.022199 |
| RF-013_criterion_entropy | 0.982979 | 0.976744 | 0.979852 | 16 | 22 | 0.061069 | 0.023256 |
| RF-015_combined | 0.980000 | 0.984144 | 0.982068 | 19 | 15 | 0.072519 | 0.015856 |

La campaña anterior se conserva en `previous_runs.csv`; la nueva en `new_runs.csv`.

Mejor intervención nueva bajo criterios: RF-012_features_005

CV agrupada: `../RF-016/summary.csv`; diferencias pareadas: `../RF-012/features_005/errors/paired_statistics.json`. Los intervalos sobre validation reutilizada son descriptivos y no prueban superioridad estadística.

La interpretación de parámetros, errores corregidos e introducidos, umbrales,
consistencia y decisión está en `analysis_final.md`. B3 permanece como referencia.
