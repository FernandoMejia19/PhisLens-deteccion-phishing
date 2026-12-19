# RF-014 — umbral de RF-010

No hay nuevo entrenamiento. Los umbrales se deciden solo en validation; el test no interviene.

| threshold | fp | fn | precision | recall | f1 | fpr | fnr | eligible |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0.350000 | 35 | 12 | 0.963880 | 0.987315 | 0.975457 | 0.133588 | 0.012685 | False |
| 0.400000 | 27 | 15 | 0.971816 | 0.984144 | 0.977941 | 0.103053 | 0.015856 | False |
| 0.450000 | 20 | 18 | 0.978903 | 0.980973 | 0.979937 | 0.076336 | 0.019027 | False |
| 0.500000 | 16 | 21 | 0.982997 | 0.977801 | 0.980392 | 0.061069 | 0.022199 | False |
| 0.550000 | 14 | 26 | 0.985011 | 0.972516 | 0.978723 | 0.053435 | 0.027484 | False |
| 0.600000 | 11 | 36 | 0.988056 | 0.961945 | 0.974826 | 0.041985 | 0.038055 | False |
| 0.650000 | 9 | 46 | 0.990099 | 0.951374 | 0.970350 | 0.034351 | 0.048626 | False |

Ver `threshold_fp_fn.png` y las curvas Precision-Recall existentes del modelo.
