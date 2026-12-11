# Implementación del esquema para la prueba piloto

Fecha: 10 de diciembre de 2026.

## Resultado

Se implementaron las decisiones aprobadas para recopilar y auditar el piloto externo. La recopilación real no ha
comenzado: la plantilla continúa vacía, no se incorporaron mensajes y no se ejecutó la evaluación externa.

B3 no fue entrenado, cargado ni modificado durante la auditoría piloto. Su clase positiva continúa siendo 1, el
umbral continúa en 0,5 y el Joblib conserva el SHA-256
`7a78487a2ee1e495096001bd8f810e900815b45c6df32defd991f99377545a99`.

## Cambios y justificación

| Cambio | Justificación |
| --- | --- |
| Estados `pending`, `verified`, `ambiguous` y `rejected` | Permiten conservar registros no resueltos sin forzar etiquetas. |
| `verified_label` nullable | Solo un registro `verified` puede contener 0/1; los demás quedan fuera de inferencia. |
| Dos revisores independientes | Conserva cada dictamen real y convierte discrepancias en `ambiguous`. El segundo revisor es opcional. |
| Canal y captura separados | `channel` registra el medio original y `capture_type` la forma de entrada. Se retiró `text` como canal. |
| Tipo de ataque | Describe el caso sin alterar la etiqueta binaria ni convertirse en predictor. |
| Evidencia de etiqueta | Evita etiquetas sin sustento y prohíbe usar B3, scores o predicciones como evidencia. |
| Procedencia controlada | Facilita la revisión documental de independencia. |
| Referencia, hash y transcripción de captura | Identifica la evidencia exacta y separa transcripción humana de OCR crudo. |
| Eliminación de `message_length_reported` | Era redundante; el pipeline calcula la longitud de la entrada efectiva. |
| Auditoría sin modelo | Valida esquema, hashes, procedencia y duplicados antes de cualquier carga del Joblib. |
| Salidas sin contenido sensible | Los reportes usan IDs, estados y hashes; no reproducen mensajes, teléfonos, correos ni URLs privadas. |

## Archivos modificados

- `esquema/DICCIONARIO_DATOS.md`: campos, vocabularios, obligatoriedad y elegibilidad.
- `esquema/corpus_external_template.csv`: nueva cabecera vacía; se retiró `message_length_reported`.
- `esquema/external_corpus.schema.json`: contrato formal y condiciones por estado, revisión, captura y OCR.
- `PROTOCOLO_OCR.md`: almacenamiento privado, hash, transcripción de referencia y separación del OCR.
- `README.md`: instrucciones de auditoría sin modelo.
- `reportes/INFORME_TECNICO.md`: estados, metadatos y auditoría previa.
- `reportes/AUDITORIA_ESQUEMA_PILOTO.md`: estado histórico de las propuestas aprobadas.
- `validation_lib/schema.py`: validaciones y cálculo de elegibilidad.
- `validation_lib/evaluator.py`: exclusión de registros no elegibles y reutilización de la auditoría independiente.
- `build_report_notebook.py` y `reportes/05_preparacion_validacion_externa.ipynb`: flujo recomendado actualizado.
- `resultados/auditoria_duplicados.csv`: cabecera alineada con la auditoría del dataset maestro.
- `tests/test_external_validation_infrastructure.py`: cobertura de estados, revisores, hashes, duplicados y aislamiento.

## Archivos creados

- `audit_external.py`: comando de auditoría previa.
- `validation_lib/audit.py`: integridad de referencias, SHA-256, duplicados e independencia sin dependencia del modelo.
- `resultados-auditoria/`: salida pendiente producida con la plantilla vacía; declara explícitamente que el modelo no
  fue cargado y que no se calcularon predicciones ni métricas.

## Reglas implementadas

1. Solo `verified` admite `verified_label` 0/1.
2. `pending`, `ambiguous` y `rejected` exigen etiqueta final vacía.
3. Un registro `verified` requiere evidencia, primer revisor y fechas ISO 8601.
4. Si dos revisores coinciden, el estado y la etiqueta final deben reflejar el acuerdo.
5. Si dos revisores discrepan, el estado debe ser `ambiguous` y la etiqueta final queda vacía.
6. No se exige ni se simula un segundo revisor.
7. B3, sus scores y sus predicciones están prohibidos como método o evidencia de etiquetado.
8. Capturas e imágenes requieren referencia relativa, SHA-256 y transcripción humana.
9. OCR requiere imagen, texto crudo, motor y versión.
10. Solo un registro verificado, válido y con entrada reproducible queda marcado como elegible.

## Auditoría de independencia

La auditoría calcula hashes exactos y normalizados de:

- texto original para entradas textuales;
- transcripción humana para capturas;
- salida OCR cuando existe.

Compara esos hashes contra el dataset maestro completo y contra los demás registros externos. Una coincidencia exacta
o normalizada bloquea la independencia. La auditoría no detecta todas las paráfrasis, traducciones o recortes; la
procedencia todavía requiere revisión documental.

## Ejecución exacta sin modelo

Con evidencias privadas disponibles:

```powershell
.\.venv\Scripts\python.exe notebooks\modelado-experimental\validacion-externa\audit_external.py `
  --input C:\ruta\privada\corpus_piloto.csv `
  --output C:\ruta\privada\salida_auditoria `
  --evidence-root C:\ruta\privada\evidencias
```

Sin imágenes puede omitirse `--evidence-root`. Si existen capturas y se omite, la auditoría termina con
`review_required` porque no puede comprobar físicamente sus hashes.

El comando genera:

- `auditoria_esquema.csv`;
- `auditoria_duplicados.csv`;
- `auditoria_integridad.csv`;
- `resumen_registros.csv`, cuando hay registros válidos;
- `STATUS_AUDITORIA.json`.

No genera `predicciones.csv`, `metricas.csv` ni matrices de confusión. El módulo de auditoría no importa
`validation_lib.candidate`, Joblib ni el evaluador.

## Pruebas realizadas

- Pruebas específicas de validación externa: **13 aprobadas**.
- Suite completa del proyecto: **46 aprobadas**.
- Advertencias: una advertencia deprecada preexistente de FastAPI/Starlette sobre `httpx`; no corresponde a esta fase.
- Auditoría de la plantilla vacía: estado `pending`, `model_loaded=false`, `predictions_calculated=false` y
  `metrics_calculated=false`.

## Estado para revisión

La infraestructura está implementada, pero la recopilación real permanece detenida. El siguiente paso es revisar este
esquema, la plantilla vacía y las salidas de auditoría antes de autorizar la incorporación de los 5 a 10 mensajes del
piloto.
