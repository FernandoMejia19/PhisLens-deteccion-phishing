# Informe de calidad del dataset maestro

## Resumen

- Registros: **93,764**
- Legítimos: **36,252**
- Phishing: **57,512**
- Modalidad conocida: **36,398**
- Modalidad desconocida: **21,114**
- Con estado provisional: **55,482**
- Grupos duplicados exactos: **3,957** (13,156 filas involucradas)
- Grupos candidatos de similitud por texto enmascarado: **317**
- Conflictos binarios dentro de duplicados exactos: **0**

## Decisiones de calidad

Los duplicados y candidatos similares se documentan, pero no se eliminan automáticamente. `exact_group_id`
y `related_group_id` deben usarse para impedir que mensajes relacionados crucen particiones. La búsqueda de
similitud es una aproximación reproducible: enmascara URLs, correos, teléfonos y números; no sustituye una
comparación semántica exhaustiva.

Los registros provisionales permanecen en `phishing_master.csv` para trazabilidad, pero se excluyen de los
archivos preparados para entrenamiento hasta confirmar licencia, procedencia y criterio de etiquetado.

## Sesgo por procedencia

`source_class_association.csv` muestra que algunas clases están ligadas a una fuente: IMC25 sólo contiene
smishing y el corpus de 50 mil correos parece sintético. La evaluación posterior debe incluir resultados por
fuente y, cuando sea viable, una fuente completa como conjunto externo.

## Distribuciones

Los CSV y gráficos de `dataset_distribution/` cubren clase binaria, modalidad, canal, idioma, fuente y estado
de etiqueta. No se aplicó balanceo, SMOTE ni partición definitiva.

## Recomendaciones previas al entrenamiento

1. Confirmar licencia y procedencia de `email_detection_50k` y `sms_spam_5971`.
2. Resolver los grupos de conflicto y revisar los candidatos similares de mayor tamaño.
3. Particionar por grupos, no por filas, y mantener una evaluación externa por fuente.
4. No usar origen, identificadores, etiqueta original, estado de etiqueta o fecha como predictores.
5. No convertir `unknown` en `generic_phishing`.
