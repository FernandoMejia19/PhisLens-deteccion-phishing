# Etapa 1B.2. Persistencia OCR local

La persistencia se aplica a `?contract=normalized-v1` en las rutas modernas de imagen y confirmación. El modo v1 continúa usando sus sesiones y respuestas heredadas en memoria. El texto manual sigue siendo una operación sin historial de servidor. No hay duplicación de una sesión entre SQLite y el diccionario de v1.

## Configuración e inicialización

Se usa `sqlite3` de Python y una base independiente de MLflow. La ruta por defecto es `%LOCALAPPDATA%/PhisLens/ocr/sessions.sqlite3` en Windows o `$XDG_STATE_HOME/PhisLens/ocr/sessions.sqlite3` en otros sistemas. Si falta el directorio de estado de la plataforma, se usa `~/.local/state/PhisLens/ocr/sessions.sqlite3`. Para cambiarlo, definir `PHISLENS_OCR_DB` con una ruta absoluta en un directorio local privado fuera del repositorio. No usar un disco de red, una carpeta sincronizada ni un directorio compartido con otros usuarios. En POSIX se exigen permisos sin acceso para grupo u otros. En Windows la base hereda la ACL del directorio; la cuenta que ejecuta FastAPI debe tener acceso y las demás no deben heredarlo.

El arranque prepara el esquema y purga vencidos. Los procesos del mismo host abren conexiones cortas al mismo archivo y activan claves foráneas y eliminación segura de páginas de SQLite. El código inicializa una base vacía en transacción con identificador de aplicación `0x50484F43` y `PRAGMA user_version=1`. Rechaza archivos de otra aplicación y versiones no reconocidas mediante 503 en OCR canónico. V1 sigue disponible. No se migran sesiones efímeras de procesos anteriores. Una futura revisión del esquema requiere una migración transaccional de versión explícita, con las comprobaciones de integridad correspondientes. No sustituir ni copiar la base de MLflow.

## Representación

| Tabla | Responsabilidad |
| --- | --- |
| `metadata` | Clave aleatoria para huellas HMAC, conservada con la base entre reinicios. La clave no cifra el archivo. |
| `analyses` | Identificador estable, versión vigente y vencimiento UTC absoluto. |
| `attempts` | Identidad del intento y sesión, versión, indicador activo, huella de los bytes y borrador inmutable. Un análisis tiene como máximo un intento activo. El borrador conserva la primera referencia y el texto del intento al que pertenece. |
| `snapshots` | Versión publicada por análisis, sesión del intento, hora de publicación y resultado inmutable. El replay reconstruye el original y los metadatos OCR desde el borrador vinculado. El snapshot no vuelve a almacenar esos datos. |
| `confirmations` | Clave por análisis y sesión, huella del payload canónico, estado y referencia a la publicación. Un marcador mínimo impide reutilizar una clave después de vencer el replay. |
| `reservations` | Un permiso temporal por análisis, compartido entre confirmar y reintentar OCR. Contiene token, sesión, versión base, plazo y clave de confirmación cuando corresponda. |

La huella usa HMAC con SHA-256 sobre JSON UTF-8 determinista. Incluye el ámbito, la versión esperada, el canal, el texto confirmado y la presencia y valor efectivo del asunto. Preserva Unicode y saltos del texto. Un asunto omitido y uno borrado tienen huellas distintas. Se guarda la huella, sin copia adicional del payload pendiente. La clave y el token de sesión se excluyen de los logs.

## Publicación, reintento y respuesta

Una transacción `BEGIN IMMEDIATE` verifica sesión, plazo, huella y versión antes de reservar. La inferencia u OCR se ejecutan fuera de la transacción. Otra transacción verifica el token, la sesión, la versión y el plazo antes de publicar y avanzar la cabecera. Inserción, avance y liberación son atómicos. La versión publicada es única por análisis. Si el archivo permanece bloqueado tras dos segundos, la API devuelve 503. Una reserva dura hasta 120 segundos, acotada por el vencimiento de la sesión. Una vez vencida, otro trabajador puede reclamar la operación con otro token. Un trabajador tardío no puede publicar ni liberar la reserva nueva.

- Misma clave y misma entrada durante una operación activa devuelve `202 confirmation_pending`, con demora de reenvío en el cuerpo y cabecera `Retry-After`. Luego de publicar, recupera el snapshot con 200 dentro de su ventana.
- Clave con una huella distinta, versión obsoleta para una operación nueva o una operación diferente que compite por la reserva devuelve 409. Una sesión vencida o un replay fuera de plazo devuelve 404.
- Un fallo temporal anterior al commit libera la reserva propia y deja la operación reintentable con la misma clave y entrada. Si el proceso cae después del commit, el replay recupera el resultado existente.
- Una corrección intencional sobre la cabecera usa la sesión activa, la versión vigente y otra clave. Los snapshots anteriores permanecen históricos. El replay de una versión anterior no la convierte en versión vigente.
- Para repetir OCR en la misma captura, enviar `analysis_id`, `session_id` y `expected_content_version` juntos con el mismo archivo al multipart de imagen canónico. La huella de los bytes debe coincidir. Si OCR termina bien, se crea otro intento con borrador y sesión propios y se reemplaza la sesión activa. Si falla, queda vigente el intento anterior. Una imagen diferente se sube sin esos campos para iniciar otro análisis.

## Retención y límites del piloto

El análisis y todas sus sesiones, borradores y snapshots vencen a los **30 minutos** del primer borrador. La corrección y el reintento no amplían ese plazo. La respuesta de una operación se puede recuperar durante **10 minutos desde que se publica**, como máximo hasta el vencimiento del análisis. Después se quita la huella y la referencia de replay de la operación y se conserva un marcador hasta el vencimiento absoluto. El snapshot sigue almacenado como histórico hasta ese mismo vencimiento. Esto permite corregir y recuperar confirmaciones recientes durante la revisión, y evita conservar indefinidamente mensajes privados o crear un historial de usuario.

El servicio rechaza las lecturas y publicaciones vencidas de inmediato. La purga física se intenta al arrancar, antes de registrar una nueva sesión y cada minuto mientras la API permanezca activa. El borrado en cascada retira intentos, resultados, operaciones y reservas del análisis vencido. Los límites locales son 32 análisis vivos, 5 intentos, 10 snapshots y 64 claves por análisis, además de 1 MiB por documento de borrador o resultado. Con varios workers, las restricciones y límites usan el mismo archivo local. No se garantiza continuidad ante pérdida del volumen, borrado forense, cifrado en reposo ni soporte para varios hosts.

El OCR canónico decodifica la imagen en memoria y no crea un archivo de imagen propio ni almacena bytes en SQLite. El multipart puede usar temporales gestionados por el servidor HTTP; la ruta cierra la subida tras leerla. En v1 sigue vigente el temporal eliminado con `finally`. El directorio de SQLite debe excluirse de respaldos y sincronización. El acceso canónico depende de un ID de sesión portador en el cuerpo. Para exposición remota o distintos usuarios se requiere aislamiento y transporte protegido. El frontend heredado aún no consume estos estados canónicos.

Véanse el [diseño aprobado](diseno-contrato-entrada.md) y las pruebas de persistencia, concurrencia y OCR bajo `tests/`.
