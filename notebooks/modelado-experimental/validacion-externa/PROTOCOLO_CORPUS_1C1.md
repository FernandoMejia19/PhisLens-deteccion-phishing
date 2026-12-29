# Etapa 1C.1. Preparación y auditoría del corpus externo

**Dictamen de preparación: aceptada con observaciones. Estado del corpus: pendiente.** La plantilla externa contiene cero registros. No se admitió una fuente externa, no se verificaron etiquetas y no se produjo una evaluación. Esta etapa no deserializó RF-012 ni B3.

## Infraestructura y datos de desarrollo

| Evidencia | Uso y límite |
| --- | --- |
| [Diccionario](esquema/DICCIONARIO_DATOS.md), [esquema JSON](esquema/external_corpus.schema.json), [plantilla](esquema/corpus_external_template.csv), [validador Python](validation_lib/schema.py) | Validan campos, etiquetas, revisores y OCR. El validador histórico permite un solo revisor. Obtener elegibilidad técnica en él no satisface la revisión humana doble ni las condiciones documentales de 1C.1. |
| [Auditor base](audit_external.py) | Verifica esquema, evidencias y hashes de capturas, duplicados internos y coincidencias exactas o relacionadas con el maestro. La normalización sustituye URLs, correos, teléfonos y números. Puede agrupar mensajes breves distintos y omitir paráfrasis. |
| [Auditor complementario](audit_independence.py) | Detecta solapamientos de IDs y grupos entre las particiones históricas y produce candidatos de similitud léxica. No adjudica campañas ni sustituye la verificación de procedencia. |
| [Evaluador pareado](evaluate_external_pair.py), [preparación experimental](../../../experiments/random_forest/consolidation/20261219/PREPARACION_VALIDACION_EXTERNA.md), [estado](resultados/STATUS.json) | Evalúa después de aplicar los controles técnicos y mínimos predefinidos. Falta un corpus verificado y una autorización específica. Las actas de permisos y campaña son condiciones del protocolo. |

El [manifiesto binario](../splits/binary/manifest.json) relaciona las particiones con el maestro en español. B3 usa train y validation binarios originales. Los hashes observados de ambos archivos coinciden también con la [procedencia de la campaña RF-012](../../../experiments/random_forest/extended_campaigns/20261219T134600Z-0df05465/provenance.json). Para independencia se considera material de desarrollo el maestro completo y las tres particiones. Test se usa solo como referencia para evitar fugas.

## Fuentes y permisos

| Fuente o inventario | Situación |
| --- | --- |
| SpaPhish v5, SpearPhishMX, IMC25 Smishing y PhishLing ES | Figuran en el manifiesto de desarrollo. Sus licencias históricas no cambian esa relación. Excluir originales, reexportaciones y derivados que coincidan con esas familias. |
| [Inventario histórico EXT-001 a EXT-005](../../data/datos-recolectados/INVENTARIO_PILOTO.md) | Cinco capturas de piloto, cuatro email y una WhatsApp. La preparación experimental registra OCR previo y etiquetas y transcripciones humanas pendientes. La autorización de uso como corpus externo y redistribución no quedó acreditada. No se importaron ni etiquetaron. |
| Capturas locales de interfaz y pruebas | Material del piloto funcional o privado. Queda fuera del corpus externo. |
| Fuentes nuevas | Ninguna fuente admitida. Faltan fuentes con permiso documentado y procedencia comprobable. No se descargó contenido ni se incorporaron registros. |

## Unidad, modalidades y selección

Una fila representa un mensaje recibido con su contexto mínimo indispensable. Captura, transcripción humana y OCR bruto son variantes del mismo registro. Otra copia, captura o aparición en una colección distinta no es otra observación independiente. Vincular los mensajes de una misma conversación y agrupar observaciones relacionadas por campaña o plantilla.

Usar email, sms, whatsapp, other para otros canales observados y unknown si el canal original no se puede establecer. Pegar texto no cambia el canal de origen. Registrar modalidad nativa o pegada, o captura/foto/imagen con referencia humana y OCR bruto separados. Conservar una captura sin OCR como evidencia pendiente de entrada reproducible. El asunto corresponde a email. Aplicar el [protocolo de transcripción](PROTOCOLO_OCR.md).

Incluir mensajes con permiso comprobable, entrada reproducible y evidencia suficiente para la etiqueta. Mantener el texto y URLs observados sin abrir enlaces ni reconstruirlos. Si el mensaje está incompleto o la atribución es dudosa, documentar lo que falta. Una URL rota o ausente no basta para asignar una clase. Usar pending si falta información, ambiguous ante evidencia insuficiente o contradictoria y rejected para casos fuera de alcance, sin permiso o no auditables. En los tres casos la etiqueta final queda vacía.

Conservar la distribución de ingreso. Informar conteos por clase, canal, modalidad y fuente, además de exclusiones. No equilibrar mediante copias, generación o descarte selectivo. Declarar estratos escasos con sus denominadores y limitar las conclusiones sobre ellos.

## Registros locales de procedencia, revisión y congelación

Conservar los registros auxiliares fuera del repositorio y vinculados al CSV mediante IDs opacos. Los siguientes encabezados sirven para crear registros locales vacíos. La URL de origen y la fecha original se dejan sin completar si no constan. Las demás omisiones justificadas se registran como pendientes.

~~~text
fuentes: source_id,origin,source_url,access_date,permission_ref,license,use_scope,redistribution_terms,permission_sha256,development_relation,verified_by
muestras: record_id,source_id,private_origin_reference,collection_date,message_date,channel,modality,original_sha256,transformations,prepared_sha256,verified_by,family_id
adjudicaciones: record_id,match_id,review_type,reviewer_id,reviewed_at,decision,evidence_reference,rationale,family_id
exclusiones: record_id,reason,evidence_reference,decision_by,decision_date
~~~

El futuro manifiesto debe incluir versión, fecha, commit de herramientas, SHA-256 de los bytes del CSV elegible, hashes y referencias privadas de permisos, exclusiones e informes, conteos por clase, canal, modalidad y fuente, y responsables del cierre. En GitHub solo pueden versionarse herramientas, esquemas, documentación y metadatos autorizados. No publicar las filas, los hashes por mensaje ni los registros locales.

## Revisión ciega y discrepancias

1. Dos revisores con IDs distintos reciben contenido y evidencia documental autorizados. No ven el dictamen del otro, predicciones, puntuaciones ni campos de selección que revelen la clase. Para la transcripción de referencia, tampoco consultan el OCR bruto.
2. Cada revisor registra phishing, legítimo o incierto, con evidencia, fundamento y fecha. Phishing exige indicios documentados de engaño para obtener información, acceso o una acción perjudicial. La etiqueta legítima requiere evidencia positiva de autenticidad o procedencia. Una apariencia verosímil o un resultado de modelo no justifica ninguna de las dos clases.
3. Dos dictámenes concordantes con evidencia suficiente permiten registrar verified y 0 o 1. Si difieren, conservar ambos y usar ambiguous. Un adjudicador registra la discrepancia y la nueva evidencia. Si dos revisiones independientes posteriores coinciden con esa evidencia, trasladar al CSV las concordantes y conservar en privado los dictámenes iniciales. Sin dos revisores confirmados no se acredita verificación independiente.

## Auditoría reproducible

Ejecutar con rutas privadas fuera del repositorio. El auditor complementario exige esa ubicación para su salida.

~~~powershell
$v = 'notebooks/modelado-experimental/validacion-externa'
.\.venv\Scripts\python.exe "$v/audit_external.py" --input $corpusPrivado --output $auditoriaPrivada --evidence-root $capturasPrivadas
.\.venv\Scripts\python.exe "$v/audit_independence.py" --input $corpusPrivado --output $independenciaPrivada
~~~

El complemento compara texto original, referencia humana y OCR bruto con el maestro y otros registros externos. Reutiliza la normalización existente y calcula Jaccard de secuencias de cinco caracteres. Señala candidatos con similitud de al menos 0.85 y variantes normalizadas de al menos 32 caracteres. Es un umbral de revisión léxica, independiente del umbral de los clasificadores. Textos más breves, traducciones, paráfrasis y campañas con mensajes diferentes requieren revisión documental. La salida contiene IDs, variantes, partición y similitud y permanece privada.

Adjudicar campañas y plantillas por procedencia original, coincidencias textuales e infraestructura observada, sin visitar enlaces. Registrar evidencia y motivo por par y familia. Excluir del corpus externo la familia completa si un miembro confirmado pertenece a desarrollo, y mantener fuera los casos cuya independencia quede sin resolver. Deduplicar las observaciones y conservar familia o campaña para explicitar dependencia residual.

## Resultados y condiciones de congelación

- Se ejecutaron ambos auditores sobre la plantilla sin filas, con salida temporal. Ambos devolvieron pending. No hay medidas de cobertura, calidad o independencia de muestras externas.
- Pruebas de infraestructura sin cargar Joblib ni ejecutar el evaluador: 20 aprobadas, un fallo heredado y dos omitidas. Las dos pruebas nuevas cubren cruces y atribución a particiones, candidatos entre variantes y ausencia de texto en la salida. El fallo heredado test_manifest_hashes_are_current conserva la discrepancia de tamaño del README histórico (3304 frente a 2849 bytes).
- Se comprobaron 5631 filas de train, 1208 de validation y 1203 de test. La unión de IDs coincide con las 8042 filas del maestro. No se observaron solapamientos de ID ni de grupos exactos o relacionados entre las particiones, ni diferencias de grupos frente al maestro. Esto no descarta similitud semántica ni demuestra independencia para fuentes nuevas.
- Para aceptar el corpus se necesitan permisos documentados, trazabilidad, dos revisiones concordantes, auditoría técnica aprobada, candidatos de duplicación adjudicados, exclusiones justificadas y cobertura declarada. La comparación descriptiva exige el mínimo predefinido de 50 observaciones elegibles por clase y dos fuentes de procedencia independiente. Es un mínimo operativo, no una cuota de recolección ni una estimación de potencia.
- Congelar únicamente tras aprobar el corpus y firmar su manifiesto. Ambos candidatos usarán esas mismas filas. Mantener separados los resultados de texto nativo y OCR y su incertidumbre. No ajustar umbrales, seleccionar configuraciones ni entrenar con el corpus. La evaluación pareada exige otra autorización.

Para cerrar la preparación empírica se requieren fuentes con permisos documentados y dos revisores independientes designados. Hasta entonces no existe una versión congelada ni un manifiesto de observaciones.
