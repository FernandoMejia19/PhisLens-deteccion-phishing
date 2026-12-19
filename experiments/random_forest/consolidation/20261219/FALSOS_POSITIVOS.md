# RF-012: mensajes legítimos marcados como phishing

**Resultado comprobado:** 16 FP entre 262 mensajes legítimos de validation (`FPR=6.11%`), frente a 19 FP en B3. RF-012 corrigió tres FP de B3 y no introdujo FP nuevos. Quedan 16 FP persistentes. [CSV de FP con metadatos y probabilidades](../../extended_campaigns/20261219T134600Z-0df05465/RF-012/features_005/errors/false_positives.csv); el texto completo está en `private_messages/`, excluido de Git y MLflow.

![Distribución de probabilidades](../../extended_campaigns/20261219T134600Z-0df05465/RF-012/features_005/errors/probability_distribution.png)

## Qué muestran los casos

| Observación en validation | Valor |
| --- | ---: |
| `spaphish_v5` / email | 7 FP de 98 legítimos |
| `spearphishmx_v1` / email | 9 FP de 164 legítimos |
| SMS legítimos en esta partición | 0; no se puede inferir FPR para SMS |
| Longitud mediana de los FP | 570.5 caracteres |
| FP de más de 312 caracteres | 12 de 16 |
| Mediana de probabilidad phishing en los FP | 0.815 |
| Probabilidades entre 0.40 y 0.60 | 4 de 16 |

Los cuatro FP más próximos al umbral merecen revisión manual, pero los demás incluyen puntajes bastante superiores a 0.5: mover ligeramente el umbral no resolvería todos. El grupo legítimo de hasta 100 caracteres contiene **solo un caso y ese caso es FP**; el 100% de la gráfica es una fracción `1/1`, no un patrón estable.

![Tasas por longitud con denominadores](errores_por_longitud.png)

Los tokens más frecuentes entre los 16 FP son `estimado` (10 documentos), `correo` (8), y `atención`, `sistema`, `enviado`, `cuenta`, `seguridad` y `hxxps` (5 cada uno). Son frecuencias documentales, **no explicaciones causales**: varias palabras también aparecen en FN y mensajes correctamente clasificados. Para investigar una hipótesis léxica habría que comparar tasas con denominadores adecuados y evidencia independiente, sin ajustar el modelo con test.

## Decisión

RF-012 reduce FP frente a B3, pero quedan alertas falsas en dos fuentes de correo. No se cambia el umbral ni la etiqueta para mejorar estas cifras. En un corpus externo, revisar estos subgrupos y registrar el costo de falsas alarmas antes de cualquier decisión de despliegue.
