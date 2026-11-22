# Instrucciones de revisión humana

## Archivos

- `audit_similarity_candidates.py`: verifica los resultados originales y regenera los archivos de revisión sin cambiar corpus, etiquetas, grupos ni particiones.
- `spaphish-v5-human-review.ipynb`: muestra un par por vez y registra la decisión humana.
- `../../data/review/spaphish_v5_similarity/critical_cross_split_pairs.csv`: contiene los 142 pares críticos y las columnas editables `review_decision` y `review_reason`.

## Flujo recomendado

1. Ejecutar `audit_similarity_candidates.py` y confirmar `integrity_result: passed`.
2. Abrir `spaphish-v5-human-review.ipynb` desde la raíz del repositorio.
3. Seleccionar un `pair_id` y pulsar **Mostrar par**, o ejecutar `show_pair(pair_id)`.
4. Comparar asunto, cuerpo, diferencias textuales, etiquetas, grupos y particiones.
5. Registrar una de estas decisiones:
   - `group`: existe evidencia textual suficiente de una misma familia o plantilla;
   - `separate`: la similitud se explica por contenido común, pero los mensajes son independientes;
   - `pending`: la evidencia disponible no permite decidir.
6. Escribir una justificación específica. `group` y `separate` no se guardan sin justificación.
7. Pulsar **Guardar decisión**, o ejecutar `save_decision(pair_id, decision, reason)`.
8. Revisar la tabla de progreso al final del notebook.

## Criterios mínimos

No decidir únicamente por el valor del coseno. Revisar, como mínimo:

- estructura y secuencia del cuerpo;
- asunto y cambios de personalización;
- dominios, URL, teléfonos, identificadores y cantidades;
- bloques institucionales o pies compartidos;
- marcas, intención y llamada a la acción;
- diferencias que indiquen campañas o contextos independientes.

Una coincidencia de pie institucional no basta para `group`. Una diferencia de identificador, destinatario o fecha no basta para `separate` cuando el resto de la plantilla coincide.

## Seguridad e integridad

- El notebook consulta el CSV original mediante `record_id`/hash, pero no lo modifica.
- Solo se editan `review_decision` y `review_reason` en el CSV de revisión.
- El guardado es atómico y preserva las demás columnas.
- Volver a ejecutar el script conserva las decisiones existentes si el conjunto de 142 `pair_id` no cambió.
- No ejecutar enlaces incluidos en los mensajes.
- No compartir cuerpos que contengan datos personales fuera del entorno autorizado.

## Después de adjudicar los 142 pares

No cambiar grupos manualmente en el corpus actual. Crear una nueva versión derivada y reproducible:

1. validar que no queden decisiones `pending` o documentar las excepciones;
2. construir componentes conectados con los grupos existentes y las aristas `group` aprobadas;
3. mantener separados los pares marcados `separate` y conservar un registro de la adjudicación;
4. detener el proceso si un componente nuevo reúne etiquetas diferentes;
5. generar nuevos `group_id` estables desde los `record_id` del componente;
6. volver a ejecutar la partición estratificada por grupos con semilla 42;
7. verificar que ningún grupo atraviese train, validation y test;
8. generar un nuevo corpus versionado y un manifiesto con hashes, decisiones aplicadas y cambios de proporción;
9. conservar sin cambios el corpus y manifiesto actuales como línea base.
