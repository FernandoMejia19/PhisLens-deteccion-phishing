# Primera ejecución controlada — 17 de diciembre de 2026

Implementación terminada con MLflow 3.18.2. No se sustituyó B3, ni se modificaron
el maestro, sus particiones o el backend. La campaña completa está en
`campaigns/20261217T215104Z-f6ded687/`.

## Alcance y archivos

Se añadieron módulos independientes para configuración, adaptación de B3, auditoría
de datos, ejecución, búsqueda, métricas, errores anonimizados, MLflow, reportes,
comparación, recuperación y evaluación final. Ver [arquitectura y comandos](README.md).
Los únicos archivos preexistentes de configuración modificados son `.gitignore` y
`requirements.txt`; se actualizó la auditoría inicial para documentar la resolución
del bloqueo. No se modificó el documento ajeno `docs/REPORTE_ESTADO_ACTUAL_PHISLENS.md`.

## Ejecuciones realizadas

- 24 ejecuciones experimentales: 10 entrenamientos y 14 alternativas de umbral.
- Una evaluación final del candidato congelado: 25 runs reales de MLflow en total.
- Un reentrenamiento adicional del baseline para verificar reproducibilidad; no es
  una configuración nueva y está registrado como verificación, no como experimento.
- Duración de la campaña experimental: 322,17 segundos, dos hilos, semilla 42.
- Un intento previo falló antes de entrenar por el namespace histórico `src`.
  Se corrigió el adaptador, se añadió una prueba y se conservó ese intento en
  `campaigns/20261217T215000Z-b126e645/`. No produjo modelos ni métricas experimentales.

Se probaron max_depth=20; min_samples_split=8; min_samples_leaf=4;
n_estimators=450; max_features=0.1; bootstrap=False; class_weight=None y balanced,
siempre como cambios individuales frente a B3. Solo dos intervenciones individuales
cumplieron criterios: min_samples_split=8 y bootstrap=False. Su combinación fue
propuesta automáticamente y fue seleccionada. No se generó una segunda combinación
sin evidencia. Los umbrales 0.30/0.40/0.45/0.55/0.60/0.65/0.70 se evaluaron sobre
B3 y la combinación; 0.50 ya estaba registrado y no se duplicó.

## Comparación en la misma validación

| Métrica | B3 reproducido | RF-010 seleccionado |
| --- | ---: | ---: |
| Accuracy | 0.967715 | 0.969371 |
| Precision | 0.979894 | 0.982997 |
| Recall | 0.978858 | 0.977801 |
| F1 | 0.979376 | 0.980392 |
| Average Precision | 0.998104 | 0.998238 |
| FP | 19 | 16 |
| FN | 20 | 21 |
| FPR | 0.072519 | 0.061069 |
| FNR | 0.021142 | 0.022199 |

Reducción de FP: 3 mensajes, **15,79 %** relativo. Coste: un FN adicional.
Precision aumenta 0,3103 puntos porcentuales, recall disminuye 0,1057 puntos
y F1 aumenta 0,1016 puntos. Cumple los pisos fijados antes de entrenar.

RF-010 usa 300 árboles, max_depth=35, min_samples_split=8, min_samples_leaf=2,
max_features=sqrt, bootstrap=False, class_weight=balanced_subsample, semilla 42
y umbral 0.50. El resto del pipeline conserva TF-IDF y selección originales.
Su hash es `33f41a5b121a055d7c4555a77c0bc65c1c8e1ea87fad55f216aa1a1410cb409f`.

La alternativa bootstrap=False sin modificar min_samples_split obtuvo 17 FP y
20 FN, con un F1 ligeramente superior al de RF-010. RF-010 gana por la prioridad
explícita de minimizar FP entre candidatos que satisfacen los pisos de calidad.
No se afirma que sea superior bajo cualquier función de coste.

class_weight=balanced obtuvo 12 FP pero 32 FN, por lo que fue descartado.
RF-010 a umbral 0.55 obtuvo 14 FP pero 26 FN y también se descartó por recall.
Estos casos muestran por qué no se seleccionó simplemente el menor número de FP.

Todos los errores de RF-010 en validation fueron de correo: FP=16, FN=21.
Por fuente: SpaPhish FP=7/FN=14, SpearPhishMX FP=9/FN=7.
La ausencia de errores SMS no prueba especificidad: los SMS de esa partición son
phishing. No debe extrapolarse el resultado global a SMS legítimos.
La interacción bootstrap=False/balanced_subsample utiliza pesos globales balanced;
el cambio observado no puede atribuirse únicamente a diversidad del ensemble.

## Test final, separado de la selección

Tras congelar candidato y umbral y verificar su recuperación, se evaluaron los
1203 registros del test original una sola vez, sin reentrenamiento ni reajustes.

| Métrica | RF-010 en test |
| --- | ---: |
| Accuracy | 0.967581 |
| Precision | 0.984962 |
| Recall | 0.973461 |
| F1 | 0.979178 |
| Average Precision | 0.998287 |
| TN / FP / FN / TP | 247 / 14 / 25 / 917 |
| FPR | 0.053640 |
| FNR | 0.026539 |

No se comparan estos 14 FP de test con los 19 FP de B3 en validation como una
reducción equivalente: son particiones diferentes. No se evaluó B3 en test para
seleccionar el candidato. El test histórico tampoco es universalmente inédito
debido al historial de holdouts por fuente; la validación externa sigue pendiente.

## Evidencias y ubicación

- [Comparación completa](campaigns/20261217T215104Z-f6ded687/comparisons/comparison_report.md).
- [Reporte del candidato](campaigns/20261217T215104Z-f6ded687/reports/RF-010/report.md).
- [Test final](campaigns/20261217T215104Z-f6ded687/final_test/report.md).
- [Recuperación y reproducibilidad](campaigns/20261217T215104Z-f6ded687/verification-04ead10b.json):
  24 pipelines descargados desde MLflow, hashes y métricas coincidentes, baseline
  reentrenado con probabilidades reproducidas (tolerancia absoluta 1e-12).
- [Reproducción histórica](campaigns/20261217T215104Z-f6ded687/reports/RF-001/baseline_reproduction.json):
  diferencia máxima de probabilidades 2,22e-16 frente a B3 congelado.
- MLflow: `mlflow.db`, artefactos `mlartifacts/`, experimentos `PhisLens_RF_*`.
- B3 conserva SHA-256 `7a78487a2ee1e495096001bd8f810e900815b45c6df32defd991f99377545a99`.
- Se verificaron hashes del maestro y splits al inicio, al cierre y al recuperar.
  La optimización y recuperación no leyeron texto ni etiquetas de test.
- `pip check`: sin dependencias incompatibles. Las versiones de numpy, pandas,
  scipy, sklearn y joblib siguen coincidiendo con el lock de B3.
- Pruebas finales: **33 passed**, incluyendo metodología, persistencia y fallos de
  MLflow, compatibilidad de B3, protección contra repetir test y regresiones de
  modelado/auditoría. Dos avisos de deprecación de dependencias, sin fallos.
  Comando: `.\.venv\Scripts\python.exe -m pytest tests/test_rf_optimization.py tests/test_robustness_generalization.py tests/test_model_experiments.py tests/test_model_audit.py -q`.
- `git diff --check` no encontró errores de formato.

## Siguiente paso

Validar externamente el candidato congelado y medir incertidumbre y desempeño por
fuente/canal, en especial correos y SMS legítimos. Revisar errores con etiquetas
humanas verificadas, sin cambiar el dataset histórico para mejorar métricas.
La estabilidad entre semillas y los intervalos de confianza siguen pendientes.
Si se planifica otra etapa de desarrollo, justificar previamente los rangos de
min_samples_split alrededor de 8 y la interacción con bootstrap; no usar este test
ya observado para orientar nuevos ajustes. Ningún modelo está promovido a producción.
