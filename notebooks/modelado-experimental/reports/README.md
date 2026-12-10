# Resultados de los primeros modelos de PhisLens

## Diseño experimental

- Semilla: `42`.
- Partición: 70 % entrenamiento, 15 % validación y 15 % prueba mediante `related_group_id`.
- Selección: mayor PR-AUC de validación; desempate por macro-F1 y recall de la clase positiva.
- El TF-IDF de cada candidato se ajustó sólo con train. Tras elegir la configuración, el modelo final se volvió a
  ajustar con train + validation y se evaluó una sola vez en test.
- No se utilizó SMOTE. Fuente, IDs, etiquetas originales, fechas y grupos no entraron como predictores.

## Detector binario

- Modelo seleccionado: `rf_unibi_selected`.
- Accuracy test: **0.9543**.
- Precision phishing: **0.9868**.
- Recall phishing: **0.9544**.
- F1 phishing: **0.9703**.
- Macro-F1: **0.9354**.
- PR-AUC: **0.9967**.

Matriz de confusión: 249 legítimos correctos, 12 falsos positivos, 43 falsos negativos y 899 phishing
correctos. Los falsos negativos se concentran en correos largos con más URLs y caracteres especiales.

### Resultado por fuente

- `imc25_smishing`: accuracy 0.9982, recall phishing 0.9982.
- `spaphish_v5`: accuracy 0.8676, recall phishing 0.8286.
- `spearphishmx_v1`: accuracy 0.9392, recall phishing 0.9149.

### Ablación estructural

En Linear SVM balanceado, texto + estructura obtuvo macro-F1 **0.9082** frente a
**0.9023** con texto solo. La PR-AUC fue **0.9954** y
**0.9956**, respectivamente. Las variables estructurales ayudan a la decisión discreta, pero
no explican por sí solas el buen ranking.

## Clasificador de modalidades

- Modelo seleccionado: `svm_uni`.
- Accuracy test: **1.0000**.
- Macro-F1: **1.0000**.
- PR-AUC para `spear_phishing`: **1.0000**.

Este resultado de modalidades no demuestra generalización: `smishing` procede de IMC25 y usa SMS, mientras
`spear_phishing` procede de SpearPhishMX y usa correo. La clase está confundida con fuente y canal.

## Decisiones y limitaciones

1. Se prioriza PR-AUC y macro-F1, no Accuracy aislada.
2. El test no intervino en la selección de configuración.
3. Random Forest recibió como máximo 2.000 features seleccionadas mediante chi-cuadrado.
4. Los errores incluyen vistas enmascaradas, nunca una segunda copia completa de los mensajes.
5. Estos artefactos son experimentales; antes de producción se requieren validación externa, calibración,
   análisis temporal y más fuentes por modalidad.
6. El test binario contiene **12** falsos positivos y
   **43** falsos negativos.

El cuaderno `03_resultados_modelos.ipynb` desarrolla las tablas, matrices, errores y conclusiones.
