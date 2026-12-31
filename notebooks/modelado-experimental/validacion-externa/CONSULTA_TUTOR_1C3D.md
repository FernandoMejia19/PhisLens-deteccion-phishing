# Etapa 1C.3-D — Consulta al tutor

**Decisión solicitada.** Determinar si las cinco evidencias piloto pueden utilizarse en la tesis PhisLens, qué autorizaciones y medidas de protección se requieren y cómo se verificarían las etiquetas. La consulta está preparada para su revisión. Todas las decisiones están pendientes.

## A. Situación actual

| Tipo de evidencia | Qué se sabe |
| --- | --- |
| **Confirmado por el inventario** | EXT-001, EXT-002, EXT-004 y EXT-005 están registradas como capturas de correos. EXT-003 está registrada como una captura de WhatsApp. Los originales siguen bajo custodia local y fuera de Git. No existen copias anonimizadas ni han sido designados dos revisores independientes. [Fichas de evidencia](PREPARACION_EVIDENCIAS_1C3B.md) |
| **Declarado por el receptor** | Los mensajes fueron recibidos en cuentas personales. Describe cuatro correos de remitentes desconocidos que invitan a acceder a enlaces y un WhatsApp de una cuenta que aparenta representar a una compañía. Declara que algunas capturas pueden contener nombres, cédula o celular propios que no proporcionó a los remitentes. |
| **Pendiente de verificar** | Fuente primaria y autenticidad por mensaje, idioma original, categorías de datos por captura, autorización aplicable, transcripción y clase. Se desconoce cómo los remitentes obtuvieron los datos. No se ha demostrado una filtración ni se atribuye responsabilidad. |

Ya están documentados la separación entre originales y copias, el acceso restringido, la redacción irreversible, la verificación independiente de las copias y la trazabilidad por versión. Falta determinar si la institución autoriza aplicar esas medidas a estas evidencias y bajo qué condiciones. No consta permiso para compartirlas o publicarlas. [Protocolo de protección](PROTOCOLO_PROTECCION_DATOS_1C3C.md) · [Instrucciones de anonimización](INSTRUCCIONES_COPIAS_ANONIMIZADAS_1C3C.md)

El corpus permanece en **pending**, con **cero muestras elegibles**. Las cinco evidencias documentan un piloto y todavía carecen de las verificaciones necesarias para ingresar al corpus. No hay un corpus externo autorizado, auditado y congelado, ni una ejecución de evaluación externa. Por ello no existen métricas externas de RF-012 o B3. [Estado del corpus](resultados/STATUS.json)

## B. Decisiones que se solicitan al tutor

Solicitamos una respuesta explícita a cada pregunta, con alcance, condiciones y referencia documental cuando corresponda. La decisión metodológica del tutor y una autorización institucional obligatoria son requisitos distintos.

| ID | Pregunta para la reunión |
| --- | --- |
| D01 | ¿Es metodológicamente admisible usar mensajes recibidos en cuentas personales? ¿En qué alcance se aceptan, como evidencia piloto, como posible insumo del corpus tras superar admisión, o deben excluirse? |
| D02 | ¿Qué autorización, revisión ética o consulta de protección de datos corresponde? ¿Qué instancia es competente y qué constancia debe archivarse antes de tratar los originales o sus derivados? |
| D03 | ¿Se aprueba el procedimiento manual de 1C.3-C, con redacción irreversible, exportación plana, control de riesgo residual y trazabilidad por versión? ¿Quién podrá editar y quién verificará las copias? |
| D04 | ¿Los revisores recibirán solo transcripciones anonimizadas o también imágenes anonimizadas cuando sean necesarias? ¿Qué restricciones de acceso, copia y uso se aplicarán a cada modalidad? |
| D05 | ¿Qué enlaces, dominios y nombres comerciales son indispensables para estudiar una posible suplantación y en qué forma se permite conservarlos? ¿Qué resultados agregados o extractos anonimizados pueden divulgarse, si procede? |
| D06 | ¿Qué condiciones de almacenamiento, custodia, acceso, retención y eliminación rigen para originales, temporales, copias y registros? ¿Cómo se tratarán respaldos y versiones retiradas? |
| D07 | ¿Pueden participar dos revisores independientes externos al proyecto? ¿Qué perfil, declaración de independencia, confidencialidad y autorización de acceso debe cumplir cada uno? |
| D08 | Si no se consiguen dos revisores, ¿se aplaza la admisión o se inicia una solicitud formal de cambio para una de las alternativas de la sección C? ¿Qué evidencia, límites y responsables exigiría esa solicitud? |

## C. Alternativas para revisión humana

| Alternativa | Ventajas | Limitaciones | Condiciones de aceptación |
| --- | --- | --- | --- |
| **A. Dos revisores independientes** | Ofrece dos dictámenes por muestra y permite documentar desacuerdos y acuerdo sobre la misma evidencia. | Requiere dos personas disponibles, autorizadas y capaces de revisar todo el conjunto. Los casos inciertos quedan pendientes. | Es el método previsto por 1C.1. Dos personas distintas revisan cada muestra en forma separada, sin conocer el dictamen de la otra ni las predicciones de RF-012 o B3. Se documentan y adjudican desacuerdos y se conservan los dictámenes iniciales. Confirmar perfil, independencia, versiones de acceso y autorización antes de empezar. |
| **B. Un revisor principal y auditoría independiente parcial** | Reduce la carga de revisión doble y puede detectar errores sistemáticos en el subconjunto auditado. | El acuerdo solo describe ese subconjunto. Existe riesgo de selección y la cobertura parcial no acredita dos revisiones del conjunto completo. | Requiere aprobación expresa del tutor y formalización de una versión autorizada del protocolo antes de aplicarla. Predefinir cantidad y proporción auditada, selección por estratos y casos difíciles, independencia, cegamiento, reglas de adjudicación y respuesta a hallazgos antes de observar resultados. Informar denominadores, cobertura, desacuerdos y registros con revisión única. |
| **C. Etiquetas publicadas de fuentes externas** | Puede aprovechar anotaciones previas y su documentación sin rehacer por completo el trabajo de referencia. | La calidad depende del origen y del significado efectivo de cada clase. No resuelve los permisos ni la independencia de la fuente, y no valida las capturas del piloto por asociación. | Requiere aprobación expresa y formalizar su incorporación al protocolo. Exigir clases explícitas de phishing y legítimo y respaldo por muestra, metodología humana verificable, trazabilidad, autenticidad, español original y derechos de uso. Excluir predicciones de modelos como verdad de referencia y etiquetas de spam, segmentación, tema u otras categorías que no correspondan a la clase. |

El método A sigue vigente como criterio documental. La decisión para este piloto aún no se ha recibido. Preparar o discutir B o C no cambia 1C.1. Si se elige una vía distinta, habrá que aprobarla y versionarla mediante el cauce correspondiente antes de aplicarla. Si ninguna se aprueba, el trabajo de tesis puede presentar el piloto y la evaluación interna, y dejar la generalización externa como pregunta pendiente. [Protocolo vigente](PROTOCOLO_CORPUS_1C1.md)

## D. Condiciones mínimas de admisión

- Texto escrito originalmente en español, verificado por mensaje.
- Procedencia trazable y autenticidad suficientemente documentada.
- Autorización de uso, tratamiento y acceso según la modalidad y las condiciones institucionales.
- Transcripción fiel y trazable cuando corresponda, vinculada a la evidencia y versión autorizadas. La imagen y el texto derivado representan la misma observación.
- Dos dictámenes independientes sobre el mismo caso y versión. Una alternativa exige aprobación formal y documentación antes de sustituir el procedimiento vigente.
- Independencia frente al maestro y a las particiones de entrenamiento, validación y prueba, con duplicados y familias o campañas adjudicados.
- Clase binaria phishing o legítimo sustentada en evidencia. Los casos ambiguos o sin evidencia suficiente quedan fuera de las métricas.

El mínimo vigente para una futura comparación descriptiva es de 50 observaciones elegibles por clase y dos fuentes independientes. Una autorización sobre las cinco capturas no acredita ese mínimo. Para capturas, la transcripción humana y la entrada reproducible para el evaluador son controles distintos. Esta consulta no autoriza OCR ni evaluación. [Condiciones de 1C.1](PROTOCOLO_CORPUS_1C1.md)

## E. Registro para completar después de la reunión

Completar una copia privada después de la reunión. Mantener en el repositorio únicamente la plantilla vacía y usar referencias opacas a las constancias de decisión.

| Campo | Respuesta |
| --- | --- |
| Fecha de consulta | |
| Tutor o responsable que responde | |
| Decisión sobre uso académico y alcance | |
| Autorizaciones o requisitos institucionales | |
| Procedimiento de anonimización aprobado | |
| Modalidad de revisión humana y acceso aprobados | |
| Número y perfil de revisores | |
| Condiciones de conservación de elementos analíticos y publicación | |
| Restricciones de almacenamiento, retención y eliminación | |
| Observaciones | |
| Acciones siguientes y responsables | |

El [registro de decisiones](REGISTRO_DECISIONES_TUTOR_1C3D.csv) recoge las ocho preguntas y la [matriz de continuación](MATRIZ_CONTINUACION_1C3D.md) indica qué puede comenzar cuando exista respaldo documentado.
