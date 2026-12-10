# Informe de auditoría técnica

Fecha de auditoría: 9 de diciembre de 2026.

## Resumen ejecutivo

Las métricas publicadas son reproducibles con los Joblib y tests guardados. El detector binario vuelve a obtener
accuracy 0,9543, precision phishing 0,9868, recall phishing 0,9544, F1 phishing 0,9703 y Average Precision 0,9967.
La matriz recalculada contiene 249 verdaderos negativos, 12 falsos positivos, 43 falsos negativos y 899 verdaderos
positivos.

No se detectaron grupos `related_group_id` compartidos entre train, validation y test. Los hashes de los datasets
fuente y de los dos Joblib coinciden con sus manifiestos. El notebook tiene 11 celdas de código ejecutadas, sin
errores ni celdas pendientes.

El rendimiento global no es uniforme. IMC25 representa 555 de los 942 phishing del test y aporta 554 de los 899
verdaderos positivos. Su recall es 0,9982. En correo, el recall baja a 0,8915. Por ello, el resultado global está
materialmente influido por una fuente SMS casi perfecta.

Los falsos negativos se asocian con mensajes largos, pero la auditoría no establece causalidad. Cuarenta y dos de
los 43 están en el cuartil más largo de los phishing de test. Al mismo tiempo, las señales sospechosas suelen aparecer
antes, no después: la primera URL o término auditado está en el primer tercio en 55,8 % de los falsos negativos.

El 100 % del clasificador de modalidades no constituye evidencia de generalización. Todos los `smishing` proceden de
IMC25 y son SMS; todos los `spear_phishing` proceden de SpearPhishMX y son correos. Dejar cualquiera de las dos fuentes
fuera dejaría una sola clase para entrenar.

**Decisión técnica:** requiere nueva experimentación antes de integrar el detector como decisión activa en FastAPI.
El Joblib puede usarse en una integración técnica aislada o modo sombra para validar el contrato de inferencia, pero
no como control de seguridad de producción. El clasificador de modalidades no debe integrarse como modelo validado.

## Verificaciones realizadas

### Reproducibilidad e integridad

- Dataset binario: 8.042 registros y 6.820 grupos. Hash de origen coincidente.
- Dataset de modalidades: 5.598 registros y 4.428 grupos. Hash de origen coincidente.
- Joblib binario y de modalidades: hashes coincidentes con sus JSON.
- Predicciones recalculadas: coincidencia fila por fila con los archivos guardados.
- Diferencia máxima entre métricas recalculadas y publicadas: 0.
- Notebook experimental: 24 celdas, 11 de código ejecutadas y 0 errores.

### Particiones

| Tarea | Train | Validation | Test | Solapamientos de grupo |
| --- | ---: | ---: | ---: | ---: |
| Binaria | 5.631 | 1.208 | 1.203 | 0 |
| Modalidades | 3.920 | 840 | 838 | 0 |

En el problema binario, la proporción de phishing es 78,44 % en train, 78,31 % en validation y 78,30 % en test.
Las proporciones por fuente también son estables: IMC25 alrededor de 46,2 %, SpearPhishMX 36,9 % y SpaPhish entre
16,8 % y 17,0 %. Phishling aporta solo tres registros y ninguno está en test.

En modalidades, train contiene 2.603 `smishing` y 1.317 `spear_phishing`; validation 557 y 283; test 555 y 283.
La estabilidad de proporciones no elimina la confusión perfecta con fuente y canal.

### Ajuste de transformaciones

Durante la comparación de candidatos, cada pipeline se ajustó con train y se evaluó en validation. Después de elegir
la configuración, el pipeline final se reajustó con train + validation y se evaluó una vez en test. El Joblib binario,
por tanto, se ajustó con 6.839 registros, no exclusivamente con los 5.631 registros de train.

La evidencia serializada concuerda con el código: el vocabulario final tiene 20.000 términos y contiene 16 términos
observados en validation que no aparecen en train. Esto no implica fuga hacia test, pero debe describirse como ajuste
final con train + validation.

El selector recibe 20.005 variables y conserva 2.000. Entre las cinco variables estructurales iniciales, conserva
`message_length`, `special_char_count` y `url_count`; descarta `urgency_term_count` y `credential_term_count`.

### Average Precision y clase positiva

La métrica denominada `pr_auc` usa `average_precision_score` con `is_phishing=1` como clase positiva. El valor es
reproducible, pero el nombre más preciso es Average Precision. Para modalidades, la clase positiva es
`spear_phishing`.

## Hallazgos confirmados

1. No hay solapamiento de grupos relacionados entre particiones.
2. Los resultados binarios publicados corresponden al test de 1.203 registros.
3. Los conteos de 12 falsos positivos y 43 falsos negativos coinciden con la matriz.
4. El test no intervino en el ajuste del pipeline final.
5. Validation sí intervino en el ajuste del Joblib final después de la selección.
6. El desempeño es sustancialmente inferior en correo que en SMS.
7. El resultado de modalidades está completamente confundido con fuente y canal.
8. Hay marcadores de preprocesamiento y formato correlacionados con fuente y clase.

## Análisis de falsos negativos

### Longitud

Entre los 942 phishing del test:

| Cuartil de longitud | Intervalo observado | Phishing | Falsos negativos | Tasa FN |
| --- | ---: | ---: | ---: | ---: |
| Q1 | 44 a 117 | 263 | 0 | 0,00 % |
| Q2 | 118 a 146 | 209 | 0 | 0,00 % |
| Q3 | 147 a 309 | 234 | 1 | 0,43 % |
| Q4 | 318 a 29.607 | 236 | 42 | 17,80 % |

La mediana es 1.599 caracteres en falsos negativos y 142 en verdaderos positivos. La asociación se mantiene dentro
de las dos fuentes de correo con suficientes errores: SpaPhish tiene medianas 888,5 frente a 587; SpearPhishMX,
2.021,5 frente a 288,5.

**Interpretación observada:** los errores se concentran en textos largos y en correo.

**Hipótesis no demostrada:** la normalización L2 de TF-IDF y el abundante texto administrativo podrían reducir la
influencia relativa de términos sospechosos. La auditoría no prueba que aumentar o recortar longitud cambie la
predicción.

### Fuente y canal

| Fuente o canal | Phishing | Verdaderos positivos | Falsos negativos | Recall |
| --- | ---: | ---: | ---: | ---: |
| IMC25 | 555 | 554 | 1 | 0,9982 |
| SpaPhish | 105 | 87 | 18 | 0,8286 |
| SpearPhishMX | 282 | 258 | 24 | 0,9149 |
| SMS | 555 | 554 | 1 | 0,9982 |
| Correo | 387 | 345 | 42 | 0,8915 |

IMC25 contiene 58,9 % de los phishing del test y aporta 61,6 % de todos los verdaderos positivos. Esta fuente domina
el recall agregado. La accuracy global es 0,9543, frente a 0,9167 en el subconjunto de correo.

### URLs, urgencia, credenciales y caracteres especiales

- `url_count > 0`: 76,7 % de falsos negativos y 11,0 % de verdaderos positivos. La mediana es 1 frente a 0.
- Heurística ampliada de URL desactivada: encuentra URL en 79,1 % de falsos negativos y 58,5 % de verdaderos
  positivos. La diferencia con `url_count` muestra que el contador original no reconoce todos los formatos `hxxp` o
  `[.]`.
- Urgencia: aparece en 25,6 % de falsos negativos y 22,4 % de verdaderos positivos. No hay diferencia fuerte de
  prevalencia; la densidad por 1.000 caracteres es menor en los falsos negativos.
- Credenciales: aparecen en 27,9 % de falsos negativos y 11,6 % de verdaderos positivos. Esta variable no fue
  conservada por el selector final.
- Caracteres especiales: el conteo medio es mayor en falsos negativos por su longitud, pero la densidad media es
  menor: 45,8 frente a 67,7 por 1.000 caracteres.

Los conteos brutos no deben interpretarse sin normalizar por longitud.

### Posición de las señales

La primera señal auditada está en el primer tercio en 24 de 43 falsos negativos, en el tercio medio en 6, en el final
en 8 y está ausente en 5. En verdaderos positivos, las proporciones son 16,2 %, 17,6 %, 35,9 % y 30,3 %.

Este resultado no respalda la explicación simple de que los errores ocurren porque la señal siempre está al final de
un correo largo. La señal suele estar presente y aparece relativamente pronto; el contexto, formato y composición del
texto son explicaciones alternativas que requieren experimentos.

### Patrones representativos anonimizados

- Confirmaciones o verificaciones de apariencia rutinaria, con botón o enlace que puede no ser contado como URL.
- Encuestas con beneficio y dominios desactivados dentro de texto aparentemente benigno.
- Avisos extensos de cuenta suspendida mezclados con instrucciones administrativas.
- Cadenas reenviadas con cabeceras, firmas y varios bloques de texto legítimo.
- Documentos institucionales muy largos con directorios y decenas de enlaces.

Los ejemplos trazables y parafraseados están en `ejemplos_anonimizados.csv`; no incluyen nombres, contactos ni URLs.

## Generalización y sesgos

### Señales artificiales o específicas de fuente

Entre las variables de mayor importancia aparecen `named_entity`, `url`, `telefono`, saludos y patrones introducidos
por la concatenación de asunto y mensaje. Algunos pueden representar señales legítimas; otros identifican la forma de
anonimización o el origen del corpus.

Marcadores confirmados en el dataset completo:

- IMC25: 81,8 % contiene placeholders en mayúsculas y 43,3 % contiene `<URL>`. Toda la fuente es phishing.
- SpearPhishMX phishing: 84,9 % contiene `hxxp` y 73,8 % contiene `[.]`.
- SpearPhishMX legítimo: 26,6 % contiene `hxxp` y 15,8 % contiene `[.]`.
- SpearPhishMX legítimo contiene más placeholders en mayúsculas que su clase phishing: 49,8 % frente a 12,9 %.

Estas asociaciones pueden elevar el desempeño dentro de las fuentes conocidas. La importancia del Random Forest no
demuestra causalidad ni permite separar señal de ataque y señal de curación del corpus.

### Viabilidad de dejar una fuente fuera

Para el detector binario, una futura prueba dejando SpaPhish fuera o dejando SpearPhishMX fuera es técnicamente viable:
el entrenamiento restante y el holdout conservan ambas clases. Dejar IMC25 o Phishling fuera no permite evaluar todas
las métricas binarias en el holdout porque esas fuentes solo contienen phishing; aun así, permitiría medir sensibilidad
de transferencia con esa limitación. No se ejecutó ninguna de estas pruebas durante la auditoría.

Para modalidades, dejar una fuente fuera no es viable con los datos actuales. Al excluir IMC25 solo queda
`spear_phishing`; al excluir SpearPhishMX solo queda `smishing`.

## Evaluación del clasificador de modalidades

La tabla de contingencia es determinista:

| Modalidad | IMC25 | SpearPhishMX | SMS | Correo |
| --- | ---: | ---: | ---: | ---: |
| Smishing | 3.715 | 0 | 3.715 | 0 |
| Spear phishing | 0 | 1.883 | 0 | 1.883 |

El 100 % puede explicarse completamente por la asociación entre etiqueta, fuente y canal. El experimento no permite
saber si el modelo reconoce la modalidad, el formato de la fuente o ambos.

Para una validación adecuada se necesitan:

1. Al menos dos fuentes independientes por modalidad, idealmente con países, periodos y plantillas diferentes.
2. Una fuente que contenga más de una modalidad o un diseño que impida identificar la clase por el corpus de origen.
3. Separación por fuente y, cuando exista información temporal, una evaluación en periodos posteriores.
4. Más modalidades de phishing y una definición operativa de si el canal forma parte de la etiqueta.
5. Evaluación de mensajes reales del flujo de PhisLens con el mismo preprocesamiento que usará la API.

## Limitaciones

- No se entrenaron modelos ni se ejecutaron pruebas de fuente fuera; solo se documentó su viabilidad.
- El test pertenece a las mismas fuentes que train y validation.
- No hay validación externa ni temporal.
- Phishling tiene tres registros y no aporta evidencia de generalización.
- Las posiciones de señales usan un léxico pequeño y expresiones regulares; son diagnósticos, no anotaciones semánticas.
- Las importancias del Random Forest pueden favorecer variables continuas o con más puntos de corte.
- No se auditó la calidad semántica de cada etiqueta; los ejemplos solo permiten señalar casos para revisión futura.
- No se evaluaron calibración, umbrales alternativos, latencia ni comportamiento de entrada fuera de distribución.

## Recomendaciones priorizadas

### Prioridad 0: antes de una decisión activa en FastAPI

1. Ejecutar validación dejando SpaPhish y SpearPhishMX fuera por separado, con protocolo fijado antes de observar los
   resultados.
2. Conseguir un conjunto externo de correos en español, ya que el recall observado en correo es 0,8915.
3. Mantener desactivado el clasificador de modalidades hasta disponer de varias fuentes por clase.
4. Definir el contrato de inferencia: columnas requeridas, cálculo idéntico de variables estructurales, versión de
   scikit-learn, control del hash del artefacto y respuesta ante datos incompletos.

### Prioridad 1: nueva experimentación

1. Comparar estrategias para correos largos sin usar el test actual para seleccionar: asunto y cuerpo separados,
   bloques o agregación de segmentos, y representaciones de caracteres.
2. Medir resultados por fuente y canal como métricas principales, además de la métrica global.
3. Revisar manualmente una muestra de los 43 falsos negativos para confirmar etiqueta y naturaleza del ataque, sin
   modificar este test histórico.
4. Evaluar marcadores de fuente mediante ablaciones futuras y documentar si los placeholders estarán presentes en
   producción.
5. Renombrar `pr_auc` como `average_precision` o calcular y reportar ambas definiciones de forma explícita.

### Prioridad 2: integración controlada

1. Si se necesita avanzar con FastAPI, cargar el modelo en modo sombra y registrar únicamente estadísticas y
   predicciones anonimizadas.
2. Añadir pruebas de compatibilidad del Joblib, validación de esquema y casos límite de mensajes extensos.
3. No fijar un umbral nuevo con el test existente. Reservar datos independientes para calibración y elección de umbral.

## Decisión técnica

**Requiere nueva experimentación.** La reproducibilidad interna es satisfactoria y no se observó fuga de grupos ni uso
del test durante el ajuste. Sin embargo, la dependencia del rendimiento respecto de fuente y canal, el recall inferior
en correo, los marcadores de corpus y la falta de evaluación externa impiden considerar el detector validado para una
decisión activa. El modelo de modalidades no está validado bajo el diseño actual.

