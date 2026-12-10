# Informe técnico de generalización y robustez

Fecha: 9 de diciembre de 2026.

## Resumen ejecutivo

La evaluación confirma que el detector original no generaliza adecuadamente a fuentes completamente ausentes del
entrenamiento. El holdout de SpaPhish obtiene recall 0,4190 y el de SpearPhishMX, 0,7053. Estos resultados son mucho
menores que los observados cuando las mismas fuentes estaban representadas en train, validation y test.

En validation original, la representación conjunta de palabras y caracteres (`b3_word_char`) supera al baseline de
palabras en recall global, recall de correo y recall de mensajes largos. Reduce los falsos negativos de 50 a 20, a
costa de aumentar los falsos positivos de 14 a 19. Su recall en correos largos aumenta de 0,7748 a 0,9099.

La normalización de marcadores produce una mejora pequeña de recall, de 0,9471 a 0,9503, pero reduce Average Precision
y añade tres falsos positivos. No hay evidencia suficiente para incorporarla al candidato principal.

**Recomendación:** `b3_word_char` puede avanzar a validación externa. No reemplaza al Random Forest original y no debe
integrarse todavía como decisión activa en FastAPI. La transferencia entre fuentes sigue siendo el riesgo principal.

## Protocolo y separación de datos

- Semilla: 42.
- Clase positiva: `is_phishing=1`.
- Métrica PR: `average_precision_score`.
- Clasificador constante: Random Forest de 300 árboles, profundidad máxima 35, hoja mínima 2 y pesos balanceados.
- Selección constante: chi-cuadrado con 2.000 variables.
- Experimento A: configuración fija; cada fuente objetivo se excluye por completo del ajuste.
- Experimentos B y C: ajuste con los 5.631 registros de train original y evaluación con los 1.208 de validation.
- Umbral de mensaje largo: más de 312 caracteres, percentil 75 de phishing en train original.
- B y C no cargaron el archivo de test original. Solo registraron su hash SHA-256.
- A usa cada fuente completa desde el maestro y, por ello, puede incluir registros pertenecientes a los splits
  históricos. Su configuración estaba fijada y sus métricas no se usaron para seleccionar representaciones.
- No se usaron fuente, canal, IDs ni etiquetas originales como predictores.

Las comparaciones B y C comparten exactamente training y evaluation. Los resultados A usan poblaciones diferentes y
no deben compararse numéricamente como si fueran la misma partición.

## Experimento A: generalización entre fuentes

### A1: SpaPhish completamente fuera

- Entrenamiento: 6.687 registros, 5.601 phishing y 1.086 legítimos.
- Evaluación: 1.355 registros SpaPhish, 704 phishing y 651 legítimos; todos son correos.
- Grupos relacionados compartidos: 0.
- Precision phishing: 0,3646.
- Recall phishing: 0,4190.
- F1 phishing: 0,3900.
- Average Precision: 0,4284.
- Matriz: TN 137, FP 514, FN 409, TP 295.

### A2: SpearPhishMX completamente fuera

- Entrenamiento: 5.073 registros, 4.422 phishing y 651 legítimos.
- Evaluación: 2.969 registros SpearPhishMX, 1.883 phishing y 1.086 legítimos; todos son correos.
- Grupos relacionados compartidos: 0.
- Precision phishing: 0,6997.
- Recall phishing: 0,7053.
- F1 phishing: 0,7025.
- Average Precision: 0,6891.
- Matriz: TN 516, FP 570, FN 555, TP 1.328.

Los holdouts contienen ambas clases y ninguna transformación observa la fuente evaluada. La caída no puede atribuirse
a contaminación entre grupos. Sí puede estar influida por el cambio simultáneo de plantillas, estilo, anonimización y
proporciones de clase.

La evaluación original reportó recall 0,8286 para SpaPhish y 0,9149 para SpearPhishMX. Esas cifras no son una
comparación controlada con A1/A2 porque usan subconjuntos y regímenes de entrenamiento distintos. La dirección y
magnitud de la caída, sin embargo, confirman dependencia de fuente.

## Experimento B: mensajes extensos

| Modelo | Precision | Recall | F1 | Average Precision | FP | FN |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| B1 palabras | 0,9846 | 0,9471 | 0,9655 | 0,9967 | 14 | 50 |
| B2 asunto/cuerpo | 0,9854 | 0,9260 | 0,9548 | 0,9947 | 13 | 70 |
| B3 palabras/caracteres | 0,9799 | 0,9789 | 0,9794 | 0,9981 | 19 | 20 |
| B4 bloques con máximo | 0,9868 | 0,9450 | 0,9654 | 0,9964 | 12 | 52 |

### Comparación por subgrupo

| Subgrupo | B1 recall | B3 recall | Diferencia |
| --- | ---: | ---: | ---: |
| Correo | 0,8711 | 0,9485 | +0,0773 |
| SMS | 1,0000 | 1,0000 | 0,0000 |
| Mensajes largos | 0,7835 | 0,9134 | +0,1299 |
| Correos largos | 0,7748 | 0,9099 | +0,1351 |
| Mensajes cortos | 1,0000 | 1,0000 | 0,0000 |

B3 añade n-gramas de caracteres de longitud 3 a 5 a los n-gramas de palabras. Todas las representaciones pasan por
la misma selección de 2.000 variables y el mismo Random Forest.

Separar asunto y cuerpo empeora el recall. Segmentar en bloques de 1.200 caracteres con 200 de solapamiento y máximo
por característica tampoco mejora el baseline. Por tanto, esta fase no respalda la segmentación como solución.

B3 intercambia cinco falsos positivos adicionales por treinta falsos negativos menos. Cumple la regla predefinida:
precision no más de 0,02 por debajo del baseline y recall de correo y mensajes largos no inferior.

## Experimento C: marcadores de fuente

| Variante | Precision | Recall | F1 | Average Precision | FP | FN |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Texto crudo | 0,9846 | 0,9471 | 0,9655 | 0,9967 | 14 | 50 |
| Marcadores normalizados | 0,9814 | 0,9503 | 0,9656 | 0,9961 | 17 | 47 |
| Marcadores enmascarados | 0,9835 | 0,9471 | 0,9650 | 0,9951 | 15 | 50 |

La normalización convierte variantes de URL en `URL_NORMALIZADA` y agrupa placeholders por tipo. Conserva la
presencia de la señal, pero elimina parte de la forma y del dominio. La ablación enmascarada elimina esos patrones y
se usa solo como diagnóstico.

Frecuencias confirmadas:

- IMC25: `<URL>` en 43,3 %, `NAMED_ENTITY` en 53,7 % y placeholders en mayúsculas en 81,8 %. Toda la fuente es
  phishing.
- SpearPhishMX phishing: `hxxp` en 84,9 % y `[.]` en 73,8 %.
- SpearPhishMX legítimo: `hxxp` en 26,6 % y `[.]` en 15,8 %.

En validation, los 229 registros con `<URL>` y los 313 con `NAMED_ENTITY` son phishing y el baseline los clasifica
todos como phishing. Esta asociación no prueba que el modelo dependa exclusivamente de los marcadores, pero confirma
que son atajos predictivos disponibles.

PhisLens recibe texto OCR de capturas. El flujo actual no inserta `<URL>`, `NAMED_ENTITY` ni placeholders del dataset.
Los patrones `hxxp` y `[.]` podrían aparecer si están escritos en la captura, pero son más habituales en corpus
desactivados que en mensajes recibidos directamente. La diferencia entre entrenamiento y producción permanece como
riesgo de cambio de distribución.

## Selección y limitaciones

La selección se hizo exclusivamente con validation original. No se evaluó B3 sobre el test original ni sobre una
fuente externa. Por esta razón, las mejoras de B3 son evidencia de desarrollo, no una estimación final sin sesgo.

Limitaciones principales:

1. Los holdouts por fuente cambian simultáneamente origen, estilo, canal y proporción de clases.
2. IMC25 y Phishling no permiten holdout binario completo porque contienen una sola clase.
3. No hay fechas comparables para una evaluación temporal consistente.
4. No se estimaron intervalos de confianza ni variación entre semillas.
5. El umbral 0,5 se mantuvo fijo; no se calibró con validation.
6. La normalización de URL también elimina información potencialmente real del dominio.
7. Validation ya forma parte del historial experimental y no sustituye una evaluación externa.

## Recomendación técnica

1. Mantener el modelo original sin cambios.
2. Llevar `b3_word_char` a un conjunto externo de correos y SMS en español, con fuentes no presentes aquí.
3. Medir como mínimo recall y precision por fuente, canal y longitud, junto con falsos positivos y negativos.
4. Repetir la validación en un corte temporal cuando existan fechas confiables.
5. No promover B3 si la mejora en correo largo no se mantiene fuera de validation.
6. No integrar ningún modelo como decisión activa en FastAPI durante esta fase.

**Decisión:** B3 es el candidato para validación externa. Todavía no existe una alternativa que haya demostrado
generalización suficiente para reemplazar el modelo original.

