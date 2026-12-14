# Informe del inventario inicial del piloto

Fecha: 10 de diciembre de 2026.

## 1. Cantidad de imágenes

Se encontraron cinco imágenes en `notebooks/data/datos-recolectados/`. No se encontraron subcarpetas ni otros tipos de
archivo antes de crear este inventario.

- Tres archivos PNG.
- Dos archivos JPEG.
- Los cinco archivos se abrieron y verificaron correctamente.

## 2. Archivos inspeccionados

| ID | Nombre original | Formato | Dimensiones | Tamaño en bytes | Apertura |
| --- | --- | --- | --- | ---: | --- |
| EXT-001 | `Captura de pantalla 2026-12-10 100048.png` | PNG | 1538 × 657 | 120840 | correcta |
| EXT-002 | `Captura de pantalla 2026-12-10 100310.png` | PNG | 1916 × 923 | 155164 | correcta |
| EXT-003 | `Captura de pantalla 2026-12-10 225507.png` | PNG | 873 × 347 | 106696 | correcta |
| EXT-004 | `WhatsApp Image 2026-12-10 at 7.45.34 PM.jpeg` | JPEG | 1118 × 602 | 53449 | correcta |
| EXT-005 | `WhatsApp Image 2026-12-10 at 9.46.31 AM.jpeg` | JPEG | 1488 × 680 | 128568 | correcta |

## 3. Correspondencia de nombres

| ID | Nombre original | Nombre actual |
| --- | --- | --- |
| EXT-001 | `Captura de pantalla 2026-12-10 100048.png` | `EXT-001_email_screenshot.png` |
| EXT-002 | `Captura de pantalla 2026-12-10 100310.png` | `EXT-002_email_screenshot.png` |
| EXT-003 | `Captura de pantalla 2026-12-10 225507.png` | `EXT-003_whatsapp_screenshot.png` |
| EXT-004 | `WhatsApp Image 2026-12-10 at 7.45.34 PM.jpeg` | `EXT-004_email_screenshot.jpeg` |
| EXT-005 | `WhatsApp Image 2026-12-10 at 9.46.31 AM.jpeg` | `EXT-005_email_screenshot.jpeg` |

Los nombres actuales no contienen personas, teléfonos, correos ni entidades visibles en las imágenes. Las extensiones
originales se conservaron.

## 4. Descripción neutral

| ID | Canal observado | Descripción |
| --- | --- | --- |
| EXT-001 | email | Correo sobre recuperación de acceso. Muestra texto, un enlace y datos sensibles del destinatario. |
| EXT-002 | email | Correo sobre actualización de datos de acceso. Muestra texto, un código de verificación y enlaces. |
| EXT-003 | whatsapp | Conversación sobre condiciones de pago y solicitud de datos. Muestra texto y números. |
| EXT-004 | email | Correo con una oferta de trabajo remoto. Muestra texto y un enlace de contacto por mensajería. |
| EXT-005 | email | Correo tipo boletín de una plataforma social. Muestra texto sensible y elementos de navegación. |

Estas descripciones no determinan autenticidad, intención ni etiqueta. Los cinco registros permanecen `pending`.

## 5. Legibilidad

Las cinco capturas tienen legibilidad visual alta para una revisión humana general. No se realizó OCR ni se evaluó aún
la calidad de extracción automática. Parte del contenido visible incluye datos personales o sensibles que no deben
reproducirse en documentos públicos.

## 6. Integridad SHA-256

| ID | SHA-256 | Antes y después del renombrado |
| --- | --- | --- |
| EXT-001 | `1df2b5c831af6d8c2746cafd897c0dd4ea0cbca749761d53e53001f22b15a683` | coincide |
| EXT-002 | `d0d27bd8aae07f8fa1e5ee6ffdb6cd93068ff2a37dc201d29fbd46dbdb19757b` | coincide |
| EXT-003 | `56ceadac5b9e01e0130c792bb798eaafbe31bc3f0ca40cf10b142c4d8fdc07fc` | coincide |
| EXT-004 | `08d5873f3fa8b5e221b9ed6a49535942816562d8fb1ab9e00f9ec95c65c08677` | coincide |
| EXT-005 | `8f8fb106c84900b010f3f6e97242cf8e61d4f13e6f0ac20feee25bc3370df014` | coincide |

No se modificaron, comprimieron, recortaron ni convirtieron las imágenes.

## 7. Protección de privacidad

La carpeta **no está protegida actualmente por `.gitignore`**. `git check-ignore` no devolvió ninguna regla aplicable y
`git status` mostró la carpeta como no rastreada. Esto crea riesgo de incorporar las imágenes accidentalmente a un
commit.

No se modificó `.gitignore`, conforme a la restricción de esta tarea. Se recomienda aprobar reglas específicas para
ignorar imágenes en esta ubicación, manteniendo versionables únicamente los documentos del inventario. Una propuesta
es:

```gitignore
/notebooks/data/datos-recolectados/*.png
/notebooks/data/datos-recolectados/*.jpg
/notebooks/data/datos-recolectados/*.jpeg
/notebooks/data/datos-recolectados/*.webp
/notebooks/data/datos-recolectados/*.tif
/notebooks/data/datos-recolectados/*.tiff
```

Hasta aplicar una protección aprobada, no debe utilizarse `git add` sobre la carpeta completa.

## 8. Archivos generados

- `INVENTARIO_PILOTO.md`.
- `manifest_piloto.csv`.
- `INFORME_INVENTARIO_PILOTO.md`.

El manifiesto es un inventario preliminar. No reemplaza ni completa `corpus_external_template.csv`.

## 9. Limitaciones

- La identificación del canal se basa únicamente en elementos visuales de la interfaz.
- No se verificó la autenticidad del remitente, del contenido ni de los enlaces.
- No se asignó una etiqueta binaria ni un tipo de ataque.
- No se ejecutó OCR, extracción de texto, análisis de metadatos internos ni comparación con el dataset maestro.
- No se puede confirmar que un mensaje sea phishing a partir de esta inspección.
- La legibilidad automática puede diferir de la legibilidad humana observada.

## 10. Próximo paso recomendado

Revisar este inventario y decidir qué IDs pasan a OCR. Después de la aprobación, conservar cada imagen en almacenamiento
privado, utilizar su nombre actual como `capture_reference` y verificar de nuevo el SHA-256 antes de extraer texto. Los
resultados OCR deben mantenerse separados de la transcripción humana y de la evidencia original.

B3 y la infraestructura de validación externa no se utilizaron durante esta etapa.
