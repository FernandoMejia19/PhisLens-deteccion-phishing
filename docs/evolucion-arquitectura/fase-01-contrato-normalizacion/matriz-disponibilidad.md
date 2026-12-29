# Fase 1A. Matriz de disponibilidad

Cada campo visible usa una rama discriminada en Pydantic. En `available`, `value` y `provenance` son obligatorios y no se permite `reason`. En las demás ramas, el enum de motivo se restringe al estado y `value` se prohíbe, incluso si sería `null`. La unión se complementa con validación del tipo de entrada, canal confirmado y procedencia. La [estructura](diseno-contrato-entrada.md) describe los artefactos y cómo resolver referencias.

| Estado | Motivos permitidos | Condición y presentación |
| --- | --- | --- |
| `available` | Sin motivo de ausencia. | Valor tipado e inspección o fuente conocida. Un texto escalar debe ser no blanco. Cero de confianza se admite como valor. |
| `not_provided` | `omitted`, `cleared`, `not_confirmed`, `not_detected`, `ambiguous_attribution`, `not_attempted`. | Campo aplicable omitido, eliminado, pendiente de confirmación, sin evidencia suficiente o sin inspección. Mostrar causa. `not_detected` no afirma que el campo esté fuera de la vista. |
| `not_applicable` | `channel_without_subject`, `input_without_ocr`, `channel_without_sender_field`. | Campo fuera del alcance del canal/tipo. Mostrar «No aplica» donde sea necesario; omitir control de edición. |
| `not_visible` | `cropped`, `not_in_capture`. | Se sabe que la región queda fuera del área observable. Exige procedencia que respalde la observación o la declaración del usuario. |
| `extraction_failed` | `unreadable`, `ocr_failed`, `parser_failed`, `ambiguous_normalization`. | Se intentó extraer de una fuente aplicable y falló. Exige procedencia de la operación o región. Un OCR sin borrador utilizable se devuelve como error de operación, no como snapshot vacío. |

## Matriz por flujo

| Entrada | Asunto | Contenido e identidad |
| --- | --- | --- |
| Email manual | Disponible si explícito o si se omitió el campo y se extrae encabezado atribuible. Omitido sin candidato → `not_provided/omitted`; borrado → `not_provided/cleared`. | Cuerpo y texto original disponibles en entrada aceptada. Texto confirmado `not_applicable/input_without_ocr`; se omite bloque OCR. Email y nombre cuando atribuibles, dominio sólo si derivable. Teléfono citado puede ser evidencia, no identidad del remitente de email. |
| SMS | `not_applicable/channel_without_subject`, sin valor. | Cuerpo completo. Teléfono aplicable; si se omitió, `not_provided`. Nombre, email y dominio como identidad quedan fuera del flujo inicial SMS. |
| WhatsApp | `not_applicable/channel_without_subject`, sin valor. | Teléfono y nombre aplican con evidencia atribuible. Lista de posibles remitentes sin atribución única → `not_provided/ambiguous_attribution`, con candidatos en evidencia. |
| General | `not_applicable/channel_without_subject`, sin valor. | Cuerpo completo, incluso cuando contiene «Asunto:». Identidad del canal fuera de alcance. Correos, números o enlaces dentro del mensaje se pueden registrar como evidencia. |
| OCR pendiente de canal | El borrador no tiene asunto efectivo. Control deshabilitado incluso con sugerencia de email. | Texto original y regiones del intento. Texto confirmado `not_provided/not_confirmed`. Hipótesis y candidatos sólo en el borrador. |
| OCR confirmado como email | Disponible si validado en la confirmación. Puede ser `not_provided`, `not_visible` o `extraction_failed` con el motivo respaldado. La edición explícita prevalece sobre una lectura parcial. | Cuerpo e identidad desde la versión confirmada. Identidad y dominio anteriores dejan de ser vigentes al corregir o borrar remitente. |
| OCR confirmado como SMS, WhatsApp o general | `not_applicable/channel_without_subject` aunque hubiera una sugerencia de correo. Nunca usar un asunto separado excluido para extraer URLs o alimentar otro análisis. | Aplicar los campos del canal confirmado. Conservación del original sólo con sus referencias y durante retención. |

En campos aplicables, resolver corrección o borrado explícitos, luego extracción atribuible del texto confirmado. Para un recorte comprobado usar `not_visible`. Para una región visible con lectura fallida usar `extraction_failed/unreadable`. Si sólo faltó una coincidencia sin evidencia de la causa, usar `not_provided/not_detected`. El frontend no debe inferir visibilidad a partir de una confianza global.

## Colecciones y verificación

Una colección inspeccionada con cero hallazgos devuelve `available` y lista vacía con referencia a los campos inspeccionados y al método. Si la inspección no corrió, `not_provided/not_attempted` sin lista. Un fallo de parser usa `extraction_failed/parser_failed`. Un enlace parcialmente legible puede mantener un literal disponible con `extraction: "ambiguous"` y una normalización fallida. Las colecciones no requieren una jerarquía distinta y la regla de no vacío para texto no se aplica a sus listas.

Ejemplos canónicos:

```json
{"availability":"not_applicable","reason":"channel_without_subject"}
```

```json
{"availability":"not_provided","reason":"cleared"}
```

El estado de un proveedor no reemplaza disponibilidad. Una URL disponible puede estar `not_queried`, y DNS completado puede aportar registros o NXDOMAIN sin verificar legitimidad. Conservar técnico y semántico por separado con vínculo a observación y versión. La pérdida de una sesión es un 404 de operación y no reclasifica campos.

P3 y P8 del [diagnóstico](../fase-00-diagnostico/diagnostico-estado-actual.md) muestran el costo de los nulos y diccionarios abiertos. Un enum único de motivos o un estado global permitirían combinaciones inválidas. Se recomienda la unión con validadores de contexto. El riesgo es etiquetar recorte o fallo sin evidencia; los casos A01–A05, O01–O04 y D01–D09 del [plan](plan-pruebas.md) fijan esa distinción.
