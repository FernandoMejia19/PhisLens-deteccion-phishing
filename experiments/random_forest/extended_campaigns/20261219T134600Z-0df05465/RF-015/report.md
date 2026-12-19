# RF-015 — combinaciones

{
  "parents": [
    "0f52d07413b144bab8ccb1765f832ce9",
    "62612079245640988080943c76df903b"
  ],
  "changes": {
    "bootstrap": false,
    "min_samples_split": 4,
    "max_features": 0.05
  },
  "status": "executed"
}

| partition | precision | recall | f1 | fp | fn | fpr | fnr |
| --- | --- | --- | --- | --- | --- | --- | --- |
| train | 1.000000 | 0.999321 | 0.999660 | 0 | 3 | 0.000000 | 0.000679 |
| validation | 0.980000 | 0.984144 | 0.982068 | 19 | 15 | 0.072519 | 0.015856 |

Decisión: sin mejora satisfactoria o no ejecutado. Siguiente paso: contrastar estabilidad mediante CV agrupada.
