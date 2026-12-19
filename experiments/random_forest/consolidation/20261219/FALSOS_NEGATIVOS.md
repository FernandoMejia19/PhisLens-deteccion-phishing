# RF-012: phishing clasificado como legítimo

**Resultado comprobado:** 17 FN entre 946 mensajes phishing de validation (`FNR=1.80%`), frente a 20 FN en B3. RF-012 corrigió cuatro FN de B3, introdujo un FN nuevo y conserva 16 FN persistentes. [CSV de FN con metadatos y probabilidades](../../extended_campaigns/20261219T134600Z-0df05465/RF-012/features_005/errors/false_negatives.csv). Los mensajes completos permanecen en la carpeta privada excluida de Git y MLflow.

| Observación en validation | Valor |
| --- | ---: |
| `spaphish_v5` / email | 13 FN de 105 phishing |
| `spearphishmx_v1` / email | 4 FN de 282 phishing |
| `imc25_smishing` / SMS | 0 FN de 558 phishing |
| `phishling_es` / email | 0 FN de 1 phishing; muestra insuficiente |
| Longitud mediana de los FN | 715 caracteres |
| FN de más de 312 caracteres | 17 de 17 |
| Phishing de más de 1200 caracteres | 6 FN de 40 mensajes (15%) |
| Mediana de probabilidad phishing en FN | 0.335 |
| Probabilidades entre 0.40 y 0.60 | 4 de 17 |

![Errores por longitud con denominadores](errores_por_longitud.png)

La concentración de FN en mensajes largos es una **observación** de esta partición: 715 phishing tienen hasta 312 caracteres y ninguno es FN, mientras que los 231 restantes contienen los 17 FN. La composición de fuentes y estilos difiere entre longitudes; no se ha probado que la longitud por sí sola cause el fallo. El umbral 0.5 clasifica como legítimos mensajes con probabilidades incluso bastante inferiores a 0.4. Bajar el umbral puede recuperar FN, pero RF-014 mostró que también aumenta FP y no pasó los criterios fijados.

Los tokens más frecuentes entre FN son `cuenta` (10 documentos), `correo` (9), `todos` (8), `estimado`, `cliente`, `hola` e `información` (7 cada uno). Describen los casos observados; no demuestran qué rasgos usa el bosque para equivocarse.

## Decisión

La mejora de tres FN netos frente a B3 es importante desde la perspectiva de detección, pero el FN nuevo merece revisión humana separada. Para validación externa, estratificar el reporte por longitud y fuente con denominadores explícitos, sin seleccionar parámetros ni umbrales a partir de test.
