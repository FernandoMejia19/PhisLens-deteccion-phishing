"""Genera el notebook de demostración para la extracción OCR estructurada."""

from __future__ import annotations

from pathlib import Path

import nbformat as nbf


ROOT = Path(__file__).resolve().parent
NOTEBOOK = ROOT / "analisis-ocr-estructurado.ipynb"


def md(text: str) -> nbf.NotebookNode:
    return nbf.v4.new_markdown_cell(text.strip())


def code(text: str) -> nbf.NotebookNode:
    return nbf.v4.new_code_cell(text.strip())


def build() -> nbf.NotebookNode:
    nb = nbf.v4.new_notebook()
    nb.metadata["kernelspec"] = {"display_name": ".venv (Python 3)", "language": "python", "name": "python3"}
    nb.cells = [
        md(
            """
# OCR estructurado: email y WhatsApp

Este notebook inspecciona el contrato generado por `structured_ocr_extraction.py`. El flujo clasifica la captura y aplica una estructura distinta:

- **Email:** asunto, emisor visible, destinatarios, fecha, cuerpo, correos y URL.
- **WhatsApp/conversación:** contacto o teléfono, estado, fecha y mensajes con hora/dirección.
- **WhatsApp/lista:** un registro independiente por número con su vista previa y hora.

Los campos no visibles quedan en `None`; no se inventa identidad ni titularidad.
"""
        ),
        code(
            """
from pathlib import Path
import json
import sys
import pandas as pd
from IPython.display import display

ROOT = Path.cwd()
if not (ROOT / "structured_ocr_extraction.py").exists():
    ROOT = ROOT / "ocr-phishing"
sys.path.insert(0, str(ROOT))

from structured_ocr_extraction import analyze_screenshot

RESULT_PATH = ROOT / "results" / "structured_ocr_analysis.json"
payload = json.loads(RESULT_PATH.read_text(encoding="utf-8"))
analyses = payload["analyses"]
"""
        ),
        md("## Resumen de clasificación"),
        code(
            """
summary = pd.DataFrame([
    {
        "imagen": Path(item["source_image"]).name,
        "tipo": item["document_type"],
        "subtipo": item["subtype"],
        "confianza_clasificacion": item["classification_confidence"],
        "regiones_ocr": item["ocr"]["region_count"],
        "confianza_ocr": item["ocr"]["mean_confidence"],
        "advertencias": len(item.get("warnings", [])),
    }
    for item in analyses
])
display(summary)
"""
        ),
        md("## Estructura de correo"),
        code(
            """
for item in analyses:
    if item["document_type"] != "email":
        continue
    email = item["email"]
    display(pd.DataFrame([{
        "imagen": Path(item["source_image"]).name,
        "asunto": email["subject"],
        "emisor_nombre": email["sender"]["display_name"],
        "emisor_email": email["sender"]["email"],
        "emisor_inferido": email["sender"]["inferred"],
        "destinatarios": email["recipients"],
        "fecha_visible": email["sent_at_visible"],
        "cuerpo": email["body"],
        "correos_mencionados": email["emails_mentioned"],
        "urls": email["urls"],
    }]))
    print("Advertencias:", *item["warnings"], sep="\\n- ")
"""
        ),
        md("## Estructura de WhatsApp"),
        code(
            """
conversation_rows = []
chat_list_rows = []
for item in analyses:
    if item["document_type"] != "whatsapp":
        continue
    whatsapp = item["whatsapp"]
    if item["subtype"] == "conversation":
        for message in whatsapp["messages"]:
            conversation_rows.append({
                "imagen": Path(item["source_image"]).name,
                "contacto": whatsapp["chat_name"],
                "telefono": whatsapp["phone_e164"],
                "fecha": whatsapp["date_separator"],
                **message,
            })
    elif item["subtype"] == "chat_list":
        for chat in whatsapp["chats"]:
            chat_list_rows.append({"imagen": Path(item["source_image"]).name, **chat})

print("Conversaciones")
display(pd.DataFrame(conversation_rows))
print("Lista de chats")
display(pd.DataFrame(chat_list_rows))
"""
        ),
        md(
            """
## Analizar una captura nueva

La función siguiente devuelve directamente el diccionario que pueden consumir los análisis de URLs, teléfonos, lenguaje o phishing. EasyOCR se inicializa al llamarla; para lotes grandes conviene reutilizar un mismo `easyocr.Reader`, como hace el script de línea de comandos.
"""
        ),
        code(
            """
# Ejemplo (descomentar y cambiar la ruta):
# resultado = analyze_screenshot(ROOT / "data" / "otra_captura.png")
# display(resultado)
"""
        ),
        md(
            """
## Campos comunes para distribuir

Todos los resultados incluyen `document_type`, `subtype`, `raw_text`, `entities`, `ocr` y `warnings`. Los consumidores deben leer sólo la rama correspondiente (`email` o `whatsapp`) y conservar las advertencias para evitar tratar inferencias como datos confirmados.

Documentación completa: [`../notebooks/reports/ocr_extraccion_estructurada.md`](../notebooks/reports/ocr_extraccion_estructurada.md).
"""
        ),
    ]
    return nb


def main() -> None:
    nbf.write(build(), NOTEBOOK)
    print(f"Generado: {NOTEBOOK}")


if __name__ == "__main__":
    main()
