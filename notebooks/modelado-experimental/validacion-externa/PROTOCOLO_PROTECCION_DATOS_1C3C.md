# Etapa 1C.3-C — Protocolo de protección de datos

**Preparación documental. Anonimización real no iniciada. Corpus externo en pending con cero muestras elegibles.** Las cinco evidencias del piloto están inventariadas como EXT-001 a EXT-005. El procedimiento siguiente se aplica solo después de documentar las autorizaciones correspondientes. En 1C.3-C no se abrieron ni visualizaron capturas originales y no se crearon copias.

## Alcance y situación declarada

El receptor describe cuatro correos de remitentes desconocidos con invitaciones a acceder a enlaces y un mensaje de WhatsApp de una cuenta que aparenta representar a una compañía. Declara que aparecen datos propios, como nombres, cédula o celular, y que no se los proporcionó a los remitentes. La declaración es general para el conjunto. La presencia y las categorías exactas aún no se verificaron por captura. La vía por la que se obtuvieron los datos es desconocida. No se atribuye una filtración ni responsabilidad a ninguna parte. Estas observaciones no son etiquetas de clasificación.

El [manifiesto histórico](../../data/datos-recolectados/manifest_piloto.csv) conserva las referencias y SHA-256 de los originales. Las [fichas 1C.3-B](PREPARACION_EVIDENCIAS_1C3B.md) enlazan a cada fila y documentan la última comprobación de contenido por hash. En 1C.3-C se revisaron existencia, tamaño y metadatos de archivo, sin volver a leer los bytes de las capturas. La [auditoría previa](AUDITORIA_ASISTIDA_1C3A.md) identifica a LOCAL-4 como copia binaria de EXT-003, que sigue siendo una sola evidencia.

## Custodia y permisos

- Conservar cada original con su nombre, bytes, referencia y SHA-256 histórico. Mantener los originales donde están, con acceso limitado al custodio y a personas específicamente autorizadas. No subirlos a GitHub, repositorios públicos, servicios de edición en nube, chats ni herramientas externas. Mantener sus rutas excluidas de Git. Registrar los accesos y cambios de custodia cuando corresponda.
- Mantener fuera del repositorio los archivos de trabajo, exportaciones y registros operativos. Usar almacenamiento local de acceso restringido. Separar originales, copias de trabajo y exportaciones aprobadas. Un borrador o exportación pendiente sigue sujeto al mismo control de acceso que el original.
- Confirmar con el tutor si se permite estudiar evidencias recibidas en cuentas personales. Obtener y registrar las condiciones institucionales de protección de datos, custodia, transformaciones, acceso de revisores y eventual publicación. Documentar quién puede autorizar cada uso, el alcance y su vigencia. La condición de receptor o titular de datos propios no concede por sí sola permiso para redistribuir el mensaje completo. Crear una copia anonimizada tampoco concede autorización académica.
- Definir y aprobar con el tutor y la institución plazos diferenciados para originales, temporales, exportaciones y registros. Establecer responsables, eventuales obligaciones de conservación y método institucional de eliminación segura para almacenamiento, copias de respaldo y archivos temporales. Registrar fecha, alcance y responsable de cualquier eliminación autorizada. No fijar plazos por defecto ni eliminar originales en esta etapa.

## Datos que deben revisarse

| Información a proteger | Marcador en la copia cuando facilite indicar la omisión |
| --- | --- |
| Nombres y apellidos del receptor, incluso en el saludo o la vista previa | [NOMBRE_PROPIO] |
| Cédula y otros números de identificación | [CEDULA_PROPIA] para la cédula; [IDENTIFICADOR_PROPIO] para otros identificadores |
| Números de teléfono o celular | [CELULAR_PROPIO] |
| Direcciones de correo personales | [CORREO_PROPIO] |
| Usuarios, perfiles, identificadores de cuenta, códigos y referencias vinculadas a una persona | [IDENTIFICADOR_PROPIO] |
| Fotografías, avatares, firmas, domicilios y cualquier otro elemento identificativo | [IDENTIFICADOR_PROPIO] cuando corresponda o una cobertura opaca completa |

Revisar también datos de terceros, combinaciones que permitan reidentificación, cabeceras, barras de notificación, pies y datos contenidos en enlaces, parámetros, códigos QR o miniaturas. No reproducir valores reales en el registro ni sustituirlos por datos plausibles inventados. El marcador describe una omisión y debe quedar sobre el área ya cubierta. Conservar elementos analíticos solo cuando sean necesarios y esté permitido hacerlo.

## Ejecución manual y control de calidad

1. Una persona autorizada prepara una copia de trabajo local, con vínculo al ID y SHA-256 histórico del original. Antes de la intervención, comprobar nuevamente el hash original solo dentro del procedimiento autorizado. Mantener los originales en solo lectura para el trabajo de edición.
2. Aplicar la cobertura y exportación descritas en las [instrucciones manuales](INSTRUCCIONES_COPIAS_ANONIMIZADAS_1C3C.md). Registrar por separado la persona que editó, la fecha, la versión y las categorías tratadas. Conservar el valor original fuera de las notas de trabajo.
3. Otra persona autorizada para el control de anonimización reabre el archivo final exportado y revisa legibilidad residual, contexto que permite reidentificación y ausencia de capas, texto oculto o metadatos identificativos. Registrar quién comprobó la exportación, cuándo y con qué resultado. Si no hay quien haga ese control, mantener la copia pendiente de revisión y no compartirla.
4. Calcular el SHA-256 de cada versión exportada y guardarlo junto con la referencia privada. No reemplazar ni duplicar en el registro la huella histórica del original. Una corrección genera una nueva versión con vínculo a la anterior, fecha, responsable y motivo sin datos personales.
5. Si se detecta alguna exposición o se envió una versión incorrecta, bloquear su uso y acceso posterior, registrar la incidencia sin repetir los datos expuestos y avisar al responsable institucional pertinente. Retirar el acceso según el procedimiento aprobado. Las copias corregidas se verifican desde cero. Conservar o eliminar la versión anterior según la política aprobada.

## Registro y uso por revisores

El [registro de anonimización](REGISTRO_ANONIMIZACION_1C3C.csv) es una plantilla pública con metadatos no sensibles. Completar una copia privada fuera de Git. Las referencias al original son selectores por ID y columna del manifiesto, sin nombres de capturas ni huellas copiadas. En la plantilla, original_preserved queda not_verified para la recomprobación criptográfica de esta etapa. Se conserva la verificación previa de 1C.3-B. personal_data_present y data_categories quedan not_verified por evidencia, aunque existe una declaración general sobre el conjunto. not_authorized indica que no consta la autorización necesaria para iniciar el trámite con esa evidencia.

Al crear versiones reales, registrar ID, referencia opaca de exportación, versión y versión previa, nuevo SHA-256, fecha y persona que anonimizó. reviewer_of_anonymization identifica a quien verificó la copia, no al editor ni a los dos revisores de clase. Registrar también su fecha y el riesgo residual. Las decisiones de edición, revisión y autorización son controles distintos.

Una copia se comparte con revisores humanos solo después de comprobar su versión, registrar el control de anonimización, resolver el riesgo residual y acreditar autorización para esos destinatarios. Facilitar acceso privado a la versión mínima necesaria y fijar plazo de acceso, restricciones de copia y retirada. Usar transcripciones anonimizadas autorizadas con la [plantilla de revisión humana](PLANTILLA_REVISION_HUMANA_1C3B.csv) cuando existan. Quedan pendientes dos revisores independientes, comprobación del español original y autenticidad. Si la redacción impide verificar una característica relevante, registrarla como no disponible o inconclusa.

El [protocolo de admisión 1C.1](PROTOCOLO_CORPUS_1C1.md) se mantiene. El estado pending permanece en los [resultados de evaluación](resultados/STATUS.json), [auditoría](resultados-auditoria/STATUS_AUDITORIA.json) y el registro pareado local. Completar y revisar cinco copias manuales permitiría cerrar la anonimización operativa; la admisión al corpus requiere su propia autorización y sus comprobaciones.
