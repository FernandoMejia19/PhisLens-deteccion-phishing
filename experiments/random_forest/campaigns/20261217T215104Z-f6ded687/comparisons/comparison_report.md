# Comparación de experimentos Random Forest

Estado de exploración: completa.
24 ejecuciones terminadas, 10 modelos entrenados.

| id | phase | threshold | precision | recall | f1 | ap | fp | fn | fpr | fnr | fit_seconds | changes | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| RF-001 | 1 | 0.500000 | 0.979894 | 0.978858 | 0.979376 | 0.998104 | 19 | 20 | 0.072519 | 0.021142 | 15.626549 | {} | Referencia B3 |
| RF-002 | 2 | 0.500000 | 0.978814 | 0.976744 | 0.977778 | 0.998036 | 20 | 22 | 0.076336 | 0.023256 | 15.346068 | {"max_depth": 20} | Descartado por criterios |
| RF-003 | 2 | 0.500000 | 0.981934 | 0.976744 | 0.979332 | 0.998065 | 17 | 22 | 0.064885 | 0.023256 | 15.481575 | {"min_samples_split": 8} | Prometedor |
| RF-004 | 2 | 0.500000 | 0.980749 | 0.969345 | 0.975013 | 0.997836 | 18 | 29 | 0.068702 | 0.030655 | 14.639218 | {"min_samples_leaf": 4} | Descartado por criterios |
| RF-005 | 3 | 0.500000 | 0.977825 | 0.978858 | 0.978341 | 0.998064 | 21 | 20 | 0.080153 | 0.021142 | 19.138806 | {"n_estimators": 450} | Descartado por criterios |
| RF-006 | 3 | 0.500000 | 0.975840 | 0.982030 | 0.978925 | 0.998302 | 23 | 17 | 0.087786 | 0.017970 | 30.666313 | {"max_features": 0.1} | Descartado por criterios |
| RF-007 | 3 | 0.500000 | 0.981972 | 0.978858 | 0.980413 | 0.998251 | 17 | 20 | 0.064885 | 0.021142 | 17.422876 | {"bootstrap": false} | Prometedor |
| RF-008 | 4 | 0.500000 | 0.976720 | 0.975687 | 0.976203 | 0.998031 | 22 | 23 | 0.083969 | 0.024313 | 15.293128 | {"class_weight": null} | Descartado por criterios |
| RF-009 | 4 | 0.500000 | 0.987041 | 0.966173 | 0.976496 | 0.998070 | 12 | 32 | 0.045802 | 0.033827 | 16.695095 | {"class_weight": "balanced"} | Descartado por criterios |
| RF-010 | 5 | 0.500000 | 0.982997 | 0.977801 | 0.980392 | 0.998238 | 16 | 21 | 0.061069 | 0.022199 | 19.375491 | {"bootstrap": false, "min_samples_split": 8} | Prometedor |
| RF-011 | 6 | 0.300000 | 0.940060 | 0.994715 | 0.966615 | 0.998104 | 60 | 5 | 0.229008 | 0.005285 | 0.000000 | {} | Descartado por criterios |
| RF-012 | 6 | 0.400000 | 0.962848 | 0.986258 | 0.974413 | 0.998104 | 36 | 13 | 0.137405 | 0.013742 | 0.000000 | {} | Descartado por criterios |
| RF-013 | 6 | 0.450000 | 0.971728 | 0.980973 | 0.976328 | 0.998104 | 27 | 18 | 0.103053 | 0.019027 | 0.000000 | {} | Descartado por criterios |
| RF-014 | 6 | 0.550000 | 0.983957 | 0.972516 | 0.978203 | 0.998104 | 15 | 26 | 0.057252 | 0.027484 | 0.000000 | {} | Descartado por criterios |
| RF-015 | 6 | 0.600000 | 0.986999 | 0.963002 | 0.974853 | 0.998104 | 12 | 35 | 0.045802 | 0.036998 | 0.000000 | {} | Descartado por criterios |
| RF-016 | 6 | 0.650000 | 0.988999 | 0.950317 | 0.969272 | 0.998104 | 10 | 47 | 0.038168 | 0.049683 | 0.000000 | {} | Descartado por criterios |
| RF-017 | 6 | 0.700000 | 0.991031 | 0.934461 | 0.961915 | 0.998104 | 8 | 62 | 0.030534 | 0.065539 | 0.000000 | {} | Descartado por criterios |
| RF-018 | 6 | 0.300000 | 0.954268 | 0.992600 | 0.973057 | 0.998238 | 45 | 7 | 0.171756 | 0.007400 | 0.000000 | {"bootstrap": false, "min_samples_split": 8} | Descartado por criterios |
| RF-019 | 6 | 0.400000 | 0.971816 | 0.984144 | 0.977941 | 0.998238 | 27 | 15 | 0.103053 | 0.015856 | 0.000000 | {"bootstrap": false, "min_samples_split": 8} | Descartado por criterios |
| RF-020 | 6 | 0.450000 | 0.978903 | 0.980973 | 0.979937 | 0.998238 | 20 | 18 | 0.076336 | 0.019027 | 0.000000 | {"bootstrap": false, "min_samples_split": 8} | Descartado por criterios |
| RF-021 | 6 | 0.550000 | 0.985011 | 0.972516 | 0.978723 | 0.998238 | 14 | 26 | 0.053435 | 0.027484 | 0.000000 | {"bootstrap": false, "min_samples_split": 8} | Descartado por criterios |
| RF-022 | 6 | 0.600000 | 0.988056 | 0.961945 | 0.974826 | 0.998238 | 11 | 36 | 0.041985 | 0.038055 | 0.000000 | {"bootstrap": false, "min_samples_split": 8} | Descartado por criterios |
| RF-023 | 6 | 0.650000 | 0.990099 | 0.951374 | 0.970350 | 0.998238 | 9 | 46 | 0.034351 | 0.048626 | 0.000000 | {"bootstrap": false, "min_samples_split": 8} | Descartado por criterios |
| RF-024 | 6 | 0.700000 | 0.989922 | 0.934461 | 0.961392 | 0.998238 | 9 | 62 | 0.034351 | 0.065539 | 0.000000 | {"bootstrap": false, "min_samples_split": 8} | Descartado por criterios |

## Decisión y compromisos

Candidato de desarrollo: RF-010, umbral 0.5. FP 16, FN 21. Cumple pisos de recall/F1, precision y brecha, y minimiza FP entre configuraciones elegibles.

| id | delta_fp | delta_fn | delta_precision | delta_recall | delta_f1 | reasons |
| --- | --- | --- | --- | --- | --- | --- |
| RF-001 | 0 | 0 | 0.000000 | 0.000000 | 0.000000 | reducción de FP insuficiente |
| RF-002 | 1 | 2 | -0.001081 | -0.002114 | -0.001598 | precision inferior a B3; reducción de FP insuficiente |
| RF-003 | -2 | 2 | 0.002040 | -0.002114 | -0.000044 |  |
| RF-004 | -1 | 9 | 0.000854 | -0.009514 | -0.004363 | recall por debajo del piso; F1 por debajo del piso |
| RF-005 | 2 | 0 | -0.002069 | 0.000000 | -0.001035 | precision inferior a B3; reducción de FP insuficiente |
| RF-006 | 4 | -3 | -0.004054 | 0.003171 | -0.000451 | precision inferior a B3; reducción de FP insuficiente |
| RF-007 | -2 | 0 | 0.002078 | 0.000000 | 0.001037 |  |
| RF-008 | 3 | 3 | -0.003175 | -0.003171 | -0.003173 | F1 por debajo del piso; precision inferior a B3; reducción de FP insuficiente |
| RF-009 | -7 | 12 | 0.007147 | -0.012685 | -0.002880 | recall por debajo del piso; F1 por debajo del piso |
| RF-010 | -3 | 1 | 0.003103 | -0.001057 | 0.001016 |  |
| RF-011 | 41 | -15 | -0.039834 | 0.015856 | -0.012761 | F1 por debajo del piso; precision inferior a B3; brecha train-validation excesiva; reducción de FP insuficiente |
| RF-012 | 17 | -7 | -0.017046 | 0.007400 | -0.004963 | F1 por debajo del piso; precision inferior a B3; reducción de FP insuficiente |
| RF-013 | 8 | -2 | -0.008166 | 0.002114 | -0.003048 | F1 por debajo del piso; precision inferior a B3; reducción de FP insuficiente |
| RF-014 | -4 | 6 | 0.004063 | -0.006342 | -0.001173 | recall por debajo del piso |
| RF-015 | -7 | 15 | 0.007105 | -0.015856 | -0.004523 | recall por debajo del piso; F1 por debajo del piso |
| RF-016 | -9 | 27 | 0.009105 | -0.028541 | -0.010104 | recall por debajo del piso; F1 por debajo del piso |
| RF-017 | -11 | 42 | 0.011137 | -0.044397 | -0.017461 | recall por debajo del piso; F1 por debajo del piso |
| RF-018 | 26 | -13 | -0.025626 | 0.013742 | -0.006319 | F1 por debajo del piso; precision inferior a B3; reducción de FP insuficiente |
| RF-019 | 8 | -5 | -0.008078 | 0.005285 | -0.001435 | precision inferior a B3; reducción de FP insuficiente |
| RF-020 | 1 | -2 | -0.000991 | 0.002114 | 0.000561 | precision inferior a B3; reducción de FP insuficiente |
| RF-021 | -5 | 6 | 0.005117 | -0.006342 | -0.000653 | recall por debajo del piso |
| RF-022 | -8 | 16 | 0.008162 | -0.016913 | -0.004550 | recall por debajo del piso; F1 por debajo del piso |
| RF-023 | -10 | 26 | 0.010205 | -0.027484 | -0.009026 | recall por debajo del piso; F1 por debajo del piso |
| RF-024 | -10 | 42 | 0.010027 | -0.044397 | -0.017984 | recall por debajo del piso; F1 por debajo del piso; brecha train-validation excesiva |

## Evolución y justificación

Las primeras intervenciones cambian un parámetro frente a B3 para aislar su efecto.
Cada reporte conserva la evidencia previa; las combinaciones solo usan intervenciones elegibles.
Los umbrales reutilizan probabilidades; bajar FP puede elevar FN y por ello se aplican pisos.
`decisions.json` conserva decisiones de fases y límites; el CSV incluye todos los hiperparámetros.

![Evolución](evolution.png)

## Próximo paso

Congelar un candidato únicamente tras completar la búsqueda, evaluar una vez en test sin reajustes
y validar externamente correos/SMS y OCR. Si no hay mejora satisfactoria, no forzar ganador.
Examinar subgrupos y ampliar evidencia de fuentes independientes. Los resultados de validation
reutilizada no prueban generalización; test histórico tampoco es universalmente inédito.
No reemplazar el modelo de producción.
