# Fase 1A. Pruebas y criterios de aceptación para Fase 1B

Casos diseñados, sin ejecutar. Las expectativas corresponden al [diseño consolidado](diseno-contrato-entrada.md) y a la [estrategia de compatibilidad](matriz-compatibilidad.md).

## Entrada, OCR y disponibilidad

Los casos A01–A05 y O01–O04 verifican que el campo `subject` sólo aplica a email, incluido el requisito de confirmación explícita de canal en OCR.

| ID | Nivel | Caso y aceptación |
| --- | --- | --- |
| A01 | Unidad y API | Email pegado con asunto explícito y encabezado alternativo. Prevalece el explícito; si se omite, se extrae un encabezado atribuible. Cuerpo independiente y procedencia resoluble. |
| A02 | Unidad y API | Email sin asunto y borrado deliberado frente a candidato. `not_provided/omitted` o `cleared`; no repone el anterior. |
| A03 | API y navegador | SMS sin remitente. Teléfono `not_provided`. Asunto `not_applicable` sin valor y editor oculto. |
| A04 | Unidad y API | WhatsApp con número en encabezado atribuible y otro en cuerpo. Sólo el del encabezado puede ser identidad. Asunto `not_applicable`. |
| A05 | API y navegador | Para SMS, WhatsApp y general, omitir asunto y repetir con blanco de transporte o valor no blanco. Los dos primeros dan `not_applicable`, el tercero 422 antes de cualquier analizador. Una línea del mismo nombre dentro del cuerpo se conserva. |
| O01 | API y navegador con dobles | Borrador OCR clasificado como email. No hay asunto efectivo y el control sigue deshabilitado. |
| O02 | API y navegador con dobles | Confirmar canal email y aceptar o editar asunto. El editor se habilita tras elegir email. Las dos procedencias se distinguen por sus referencias, incluso si coinciden los valores. |
| O03 | Unidad y API con dobles | Email OCR sin asunto. Recorte con evidencia, región ilegible y borrado se distinguen. Si se escribe un valor admisible prevalece sobre el recorte o fallo. |
| O04 | API y navegador con dobles | Corregir hipótesis email a SMS, WhatsApp y general. Limpiar editor, omitir clave y publicar asunto `not_applicable`. Un asunto separado no blanco enviado en esos canales produce 422 sin contaminar la extracción de URLs. |
| O05 | API y almacenamiento | Confirmar transcripción editada y una corrección nueva con la misma sesión. Versiones consecutivas, mismo intento, fuente inicial y confirmaciones separadas. Un replay no incrementa versión. |
| O06 | Unidad, API y navegador | Cambiar o eliminar remitente y asunto. Recalcular dominio, evidencias y entrada del predictor. El valor eliminado no regresa desde OCR original. |
| O07 | API y navegador con dobles de servicios | Corregir URL o dominio; entregar después resultado de la versión anterior. No se adjunta al actual, incluso si una URL literal reaparece. Asociar por análisis, versión y observación. No invocar proveedor sin consentimiento. |
| O08 | API y almacenamiento con doble OCR | Reintentar misma imagen con la misma identidad del análisis y nueva sesión e intento. Versión aumenta sin reset; la sesión previa rechaza escrituras. Imagen distinta no pasa como reintento. Falla OCR de un reintento y confirma que queda vigente la sesión anterior. |
| O09 | API con reloj inyectado | Confirmar al límite de expiración. 404, sin publicación ni cambio en disponibilidad de los campos. |
| O10 | API y almacenamiento | Reproducir una confirmación tras una corrección posterior y tras reemplazar sesión. Durante la ventana obtiene su snapshot histórico; la UI no lo presenta como cabecera. |
| O11 | Unidad y contrato | Texto manual y OCR con reintento. Se preserva la fuente inicial, cada transcripción se almacena una vez y el snapshot indica el intento correcto. Coordenadas del primer intento no se trasladan al segundo. |
| O12 | Integración con OCR local real | Capturas sintéticas controladas de correo y WhatsApp con EasyOCR y pesos ya disponibles. Verificar texto, regiones, confianza, confirmación de canal y resultado. No usar capturas personales ni descargas automáticas. |
| D01 | Unidad Pydantic | Parametrizar las cinco ramas y sus motivos. Rechazar motivos cruzados, campos extra, `null` como valor ausente, texto blanco como disponible y falta de procedencia obligatoria. |
| D02 | Unidad y contrato | OCR se omite en variante manual y es obligatorio en variante imagen. Texto confirmado manual no aplica. Validar combinaciones de canal/estado de asunto, incluso si el JSON es estructuralmente válido. |
| D03 | Unidad | Distinguir región recortada con procedencia de recorte y no coincidencia con texto presente; el segundo caso no inventa visibilidad. |
| D04 | Unidad y API con dobles | Error de campo en extracción parcial frente al fallo total del motor. El último devuelve error de operación y no crea snapshot. |
| D05 | Unidad | Colección disponible vacía con inspección, colección no intentada sin valor y fallo de parser. Separar estados de DNS/reputación de disponibilidad de entrada. Aceptar confianza 0 y rechazar valores no finitos. |
| D06 | Unidad | Validar offsets de puntos de código contra emojis, caracteres combinados y saltos. Conversión JS a UTF-16 correcta. Rechazar fuera de rango, campo inválido o literal que no coincide. |
| D07 | Unidad y almacenamiento | Rechazar referencias a otro análisis, versión ajena, región inexistente y rectángulo fuera de límites. Usar referencia de campo cuando no existe rango verificable. |
| D08 | Unidad | La procedencia de declaración y aceptación se distingue de extracción y heurística. Un candidato histórico sin respaldo no satisface identidad disponible. |
| D09 | Unidad | URL ambigua conserva literal y localizador, normalización con fallo y estado de reputación independiente. Probar delimitadores, `www` y espacios OCR, con semántica decidida en lugar de replicar expectativas incompatibles. |

## Concurrencia, reinicio y retención

Pruebas de integración con SQLite en directorio temporal aislado, procesos o conexiones independientes, reloj controlado, barreras para forzar carreras y dobles de inferencia/OCR para controlar pausas. El objetivo es medir publicación observable, no el número de invocaciones al modelo tras una caída.

| ID | Caso y aceptación |
| --- | --- |
| I01 | Primer envío 200 con un snapshot. Misma clave y payload retorna la misma publicación, sin volver a inferir. Una permutación de claves JSON produce la misma huella. |
| I02 | Cambiar texto, versión, canal o presencia de asunto manteniendo clave. 409 por huella distinta durante la ventana pertinente. Rechazar versión antigua con clave nueva antes de reservar. |
| I03 | Dos solicitudes simultáneas iguales. Una reserva y un commit; la otra recibe 202 con demora, o 200 si ya terminó. Repetición posterior obtiene 200 con mismo snapshot. |
| I04 | Confirmaciones simultáneas con claves distintas y misma base. La segunda recibe 409 durante reserva o por versión obsoleta después del commit. Una sola versión publicada. |
| I05 | Inyectar 503 previo al commit. Cabecera y borrador siguen. Misma clave y payload puede reintentar; clave con contenido distinto no sobrescribe la operación existente. |
| I06 | Simular caída del worker y vencimiento de reserva. Otro worker toma la operación si la base sigue vigente. El token previo no publica ni libera la reserva nueva. |
| I07 | Interrumpir entre inserción y avance de cabecera para verificar rollback conjunto. Interrumpir respuesta después del commit y comprobar recuperación desde otra conexión sin publicar de nuevo. |
| I08 | Carrera entre reintento OCR, confirmación y limpieza. La reserva por análisis coordina las escrituras y no publica después del vencimiento. Un fallo del reintento conserva la versión anterior. |
| R01 | Reiniciar servicio con archivo y clave persistentes. Leer sesión no vencida y recuperar respuesta de operación publicada durante su ventana. No reiniciar reloj de retención. |
| R02 | Abrir API en dos workers del mismo host con volumen local compartido y comprobar sesión y snapshot. Un bloqueo prolongado se reporta 503, sin degradación a memoria en canónico. |
| R03 | Con reloj simulado, alcanzar 10 minutos de replay o el techo de 30 minutos, lo que ocurra primero. 404 fuera de ventana. Marcador mínimo evita reutilizar clave hasta expiración total. |
| R04 | Purga al arranque y periódica elimina vencidos y sus dependencias sin romper referencias retenidas. Verificar que una lectura no expone datos vencidos antes de la purga física. Documentar los límites relativos a archivos auxiliares y borrado físico. |
| R05 | Validar temporales eliminados tras éxito y fallo; abandono simulado se recoge sin tocar archivo asociado a una reserva vigente. Vencimiento y reintento no requieren conservar bytes de la imagen. |
| R06 | Verificar aislamiento entre análisis/sesiones, ausencia de textos, claves y huellas en logs y no persistencia de texto manual. Confirmar cabeceras de no caché para resultados canónicos. |
| R07 | Simular base indisponible o clave de servidor ausente. OCR canónico no promete durabilidad y devuelve 503; v1 sigue disponible. Verificar límites de volumen y limpieza con material sintético. |

## Compatibilidad, navegador y ML

| ID | Nivel | Caso y aceptación |
| --- | --- | --- |
| C01 | API | Comparar claves, tipos y códigos v1 para texto, imagen y confirmación. Aislar la corrección deliberada de asunto documentada. |
| C02 | API | V1 recibe asunto no aplicable o un asunto OCR sin confirmación del canal. Mantener envoltorio, devolver aviso, no usar el valor en ningún analizador. En el modo canónico el valor incompatible obtiene 422. Verificar que email manual válido mantiene el asunto. |
| C03 | API | Selector desconocido → 422. Modo incompatible con una sesión identificada y autorizada → 409. Sesión desconocida → 404, sin filtrar existencia a terceros. |
| C04 | Navegador con dobles | Servidor ignora query o responde marcador, esquema o `kind` inesperado. Error de compatibilidad visible y ningún reenvío silencioso en modo legado. |
| C05 | API | `/api/v1/analyze-image` y los dos endpoints de salud devuelven sus formas conocidas. Incluir `detail` de imagen legacy. |
| C06 | API | V1 mantiene consumo de sesión tras éxito y 404 ante su reuso posterior. La sesión canónica conserva su ciclo distinto. |
| C07 | Navegador con API controlada | UI muestra predicción, modelo, indicadores, remitente y recomendaciones en ambos modos. Se ve la causa de campo ausente donde aplique. Consulta de URLs conserva consentimiento y descarta respuesta tardía tras reinicio/cambio de pantalla. |
| C08 | Navegador y API | 202 o 503 de confirmación canónica reenvía misma clave y payload, con demora. No genera nueva clave salvo nueva edición; descarta snapshot atrasado. |
| C09 | Navegador y contrato | Corte gradual: backend con ambos modos y cliente sin selector sigue trabajando. Frontend en optativo usa el mismo modo en carga y confirmación. Modo legado explícito sólo antes de iniciar análisis nuevo. |
| M01 | Unidad | Comparar las ocho columnas y dtypes con `prepare_model_frame` para inputs efectivos idénticos. Incluye marcadores y contadores; el asunto vacío vive sólo en la proyección privada. |
| M02 | Integración con inferencia local real | RF-012 predeterminado y B3 explícito. Confirmar integridad, clase positiva y umbral 0,5. Comparar score bruto con tolerancia numérica declarada y score de API según redondeo, además de clase. |
| M03 | Integración con inferencia local real | Corregir asunto/cuerpo en resultado OCR con doble. Comparar contra ejecución directa sobre la nueva proyección. La predicción previa puede ser distinta. |
| M04 | Integración con inferencia local real | Distinguir diferencias entre split de asunto/cuerpo y modelo. Bloquear entrenamiento durante la prueba y verificar artefactos, versiones y parámetros congelados. |

## Criterios para aceptar Fase 1B

- Contrato aceptado en unidad y API. Se rechazan combinaciones inválidas de estado, motivo, canal y referencia. El asunto excluido no llega a ninguno de los analizadores.
- Publicación única demostrada mediante procesos/conexiones independientes, fallo de commit, caída entre commit y respuesta, y vencimiento de reserva. Un resultado anterior nunca sobrescribe la versión vigente.
- Retención probada con reloj controlado, reinicio y consulta después de expiración. Preparar permisos y directorio local, cuantificar ventana útil, presupuesto de concurrencia y límites de disco. Verificar que el entorno de revisión tenga SQLite y disco local, no asumir soporte multihost.
- V1 conserva formas y códigos documentados, la excepción de asunto aprobada tiene prueba específica y los clientes canónicos detectan un servidor antiguo. Preparar inventario de consumidores externos antes de cambiar defaults o retirar alias.
- Ejecutar navegador con noticias y proveedores aislados. Registrar por separado casos con dobles, OCR local real e inferencia local real. Desactivar peticiones externas y descargas automáticas para la batería. Si el OCR real queda bloqueado por pesos, documentar el bloqueo y no presentar esa cobertura como completa.
- Demostrar paridad de frame y scores para ambas variantes sin tocar artefactos, datasets, parámetros ni umbral. La [Fase 0](../fase-00-diagnostico/diagnostico-estado-actual.md#11-estado-de-las-pruebas) registró 93 aprobadas y 6 fallidas. Revisar los dos desacuerdos de paridad usando entrada efectiva, el doble OCR que parchea un símbolo obsoleto y las tres diferencias de extracción. Informar nuevos resultados sólo al ejecutar Fase 1B.
