# Evaluación final del candidato congelado

Candidato RF-010, umbral 0.5; MLflow 31f6a4fd63bc438991153057e288ece1.
Fecha UTC: 2026-12-17T22:08:39.416589+00:00.

| partition | accuracy | precision | recall | f1 | ap | tn | fp | fn | tp | fpr | fnr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| validation | 0.969371 | 0.982997 | 0.977801 | 0.980392 | 0.998238 | 246 | 16 | 21 | 925 | 0.061069 | 0.022199 |
| test | 0.967581 | 0.984962 | 0.973461 | 0.979178 | 0.998287 | 247 | 14 | 25 | 917 | 0.053640 | 0.026539 |

Sin reajuste ni selección sobre test. No comparar estas cifras con el baseline de validation como si fueran la misma partición. Test histórico no es universalmente inédito; continúa pendiente la validación externa. No se promueve ningún modelo.
