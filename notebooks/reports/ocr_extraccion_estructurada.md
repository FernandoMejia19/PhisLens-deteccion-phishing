# OCR estructurado para correo y WhatsApp

## Objetivo

Transformar una captura en un objeto estable que pueda distribuirse a los demás componentes de PhisLens. El sistema clasifica primero el tipo de captura y después utiliza reglas específicas para email o WhatsApp.

Archivos principales:

- `ocr-phishing/structured_ocr_extraction.py`: clasificador y extractores reutilizables.
- `ocr-phishing/analisis-ocr-estructurado.ipynb`: inspección interactiva.
- `ocr-phishing/results/structured_ocr_analysis.json`: ejecución sobre los ejemplos.

## Contrato común

```json
{
  "schema_version": "1.0",
  "source_image": "...",
  "document_type": "email | whatsapp | unknown",
  "subtype": "email_message | conversation | chat_list | unknown",
  "classification_confidence": 0.923,
  "raw_text": "...",
  "ocr": {
    "engine": "EasyOCR",
    "languages": ["es", "en"],
    "region_count": 18,
    "mean_confidence": 0.8768
  },
  "entities": {
    "emails": [],
    "phones": [],
    "urls": []
  },
  "warnings": []
}
```

`classification_confidence` expresa la proporción de evidencia heurística a favor del tipo elegido; no es una probabilidad calibrada.

## Estructura de email

```json
{
  "subtype": "email_message",
  "email": {
    "subject": "Asunto visible",
    "sender": {
      "display_name": "Nombre visible",
      "email": "remitente@example.com",
      "inferred": false
    },
    "recipients": ["destino@example.org"],
    "sent_at_visible": "fecha mostrada",
    "body": "texto del mensaje",
    "emails_mentioned": [],
    "urls": []
  }
}
```

El emisor sólo se considera confirmado cuando aparece con una etiqueta como `From`, `De` o `Remitente`. Un nombre aislado de la interfaz puede almacenarse con `inferred=true`, acompañado de una advertencia.

## Estructura de WhatsApp

### Conversación

```json
{
  "subtype": "conversation",
  "whatsapp": {
    "chat_name": "Abuela",
    "phone_raw": null,
    "phone_e164": null,
    "status_visible": "en línea",
    "date_separator": "22 DE AGOSTO DE 2014",
    "messages": [
      {
        "text": "Mensaje",
        "time": "23:10",
        "direction": "incoming",
        "ocr_confidence": 0.92,
        "urls": [],
        "emails": []
      }
    ]
  }
}
```

`direction` se infiere a partir de la posición horizontal: izquierda como recibido y derecha como enviado. Capturas recortadas o diseños distintos pueden requerir calibración.

### Lista de chats

```json
{
  "subtype": "chat_list",
  "whatsapp": {
    "chats": [
      {
        "chat_name": null,
        "phone_raw": "+1 (707) 744-5834",
        "phone_e164": "+17077445834",
        "message_preview": "Vista previa",
        "time": "15:44",
        "urls": [],
        "ocr_confidence": 0.88
      }
    ]
  }
}
```

Cada número se asocia con el texto OCR situado dentro de su banda vertical. Las vistas previas pueden estar truncadas por la propia interfaz.

## Resultados de validación

| Imagen | Tipo | Subtipo | Resultado principal |
|---|---|---|---|
| `ejcorreo.png` | email | email_message | Asunto, agente visible, fecha, cuerpo y correo mencionado. |
| `ejwpp.jpg` | whatsapp | conversation | Contacto `Abuela` y tres mensajes con hora/dirección. |
| `ejnumeros.png` | whatsapp | chat_list | Diez números normalizados con su vista previa; la última fila está cortada. |

En `ejcorreo.png`, `Agent` es un elemento visible de la interfaz, no un remitente SMTP confirmado. En `ejwpp.jpg`, la captura no muestra el teléfono de `Abuela`, por lo que se conserva `null`.

## Uso

Desde la raíz del proyecto:

```powershell
.\.venv\Scripts\python.exe ocr-phishing\structured_ocr_extraction.py
```

Con imágenes específicas:

```powershell
.\.venv\Scripts\python.exe ocr-phishing\structured_ocr_extraction.py ruta1.png ruta2.jpg --output ocr-phishing\results\mi_lote.json
```

Desde Python, agregando `ocr-phishing` al `sys.path`:

```python
from structured_ocr_extraction import analyze_screenshot

resultado = analyze_screenshot("captura.png")
if resultado["document_type"] == "email":
    texto = resultado["email"]["body"]
elif resultado["document_type"] == "whatsapp":
    datos = resultado["whatsapp"]
```

## Distribución recomendada

- Clasificador de phishing: `email.body` o textos de `whatsapp.messages`/`whatsapp.chats`.
- Analizador de enlaces: `entities.urls` y las URL asociadas a cada mensaje.
- Analizador telefónico: `phone_e164`.
- Análisis de identidad: `sender`, `chat_name` y advertencias, sin afirmar titularidad.
- Auditoría: `raw_text`, confianza OCR y `source_image`.

## Limitaciones

- La clasificación utiliza evidencia textual y no reconoce todavía todas las interfaces de correo o mensajería.
- OCR puede confundir `O/0`, `I/1`, puntuación, URL y direcciones de correo.
- La dirección entrante/saliente depende del diseño espacial de WhatsApp.
- Una captura no demuestra que un nombre o número pertenezca realmente a una persona.
- Antes de producción se necesita un conjunto anotado con múltiples clientes de correo, versiones de WhatsApp, modos claro/oscuro y resoluciones.
