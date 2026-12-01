"""Genera el notebook reproducible de extracción de teléfonos desde capturas de WhatsApp."""

from __future__ import annotations

from pathlib import Path

import nbformat as nbf


ROOT = Path(__file__).resolve().parent
NOTEBOOK = ROOT / "analisis-ocr-numeros-whatsapp.ipynb"


def code(source: str) -> nbf.NotebookNode:
    return nbf.v4.new_code_cell(source.strip())


def markdown(source: str) -> nbf.NotebookNode:
    return nbf.v4.new_markdown_cell(source.strip())


def build_notebook() -> nbf.NotebookNode:
    nb = nbf.v4.new_notebook()
    nb.metadata["kernelspec"] = {
        "display_name": ".venv (Python 3)",
        "language": "python",
        "name": "python3",
    }
    nb.metadata["language_info"] = {"name": "python", "version": "3"}
    nb.cells = [
        markdown(
            """
# OCR de números y conversaciones de WhatsApp

Extrae cada teléfono de una captura, lo asocia con el mensaje, hora y señales visibles de identidad de su misma fila, y lo enriquece con país/zona. El análisis local usa `phonenumbers`; opcionalmente, **Abstract Phone Validation API** agrega ubicación registrada, operador y tipo de línea.

El número identifica una línea o rango de numeración, **no demuestra la identidad, ubicación actual ni titularidad de una persona**. No se contacta al número ni se abren los enlaces detectados.

Informe de uso y funcionamiento: [`../notebooks/reports/ocr_numeros_whatsapp.md`](../notebooks/reports/ocr_numeros_whatsapp.md).
"""
        ),
        markdown(
            """
## 1. Configuración

La clave es opcional. Para activar la API sin escribir secretos en el notebook:

```powershell
$env:ABSTRACT_PHONE_API_KEY="TU_CLAVE"
```

Sin clave, todo el flujo OCR y la geolocalización aproximada local siguen funcionando.
"""
        ),
        code(
            """
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Any

import cv2
import easyocr
import pandas as pd
import phonenumbers
import requests
from IPython.display import display
from phonenumbers import carrier, geocoder, timezone

ROOT = Path.cwd()
if not (ROOT / "data" / "ejnumeros.png").exists():
    ROOT = ROOT / "ocr-phishing"

IMAGE_PATH = ROOT / "data" / "ejnumeros.png"
RESULTS_DIR = ROOT / "results"
RESULTS_DIR.mkdir(exist_ok=True)
DEFAULT_REGION = "EC"  # Se usa solo cuando el OCR encuentra un número sin prefijo internacional.
ABSTRACT_API_KEY = os.getenv("ABSTRACT_PHONE_API_KEY", "").strip()
ENABLE_ABSTRACT_API = False  # Cambiar a True sólo con autorización para enviar los números al proveedor.

print(f"Imagen: {IMAGE_PATH}")
print(
    "API Abstract:",
    "habilitada" if ENABLE_ABSTRACT_API and ABSTRACT_API_KEY
    else "deshabilitada por privacidad" if not ENABLE_ABSTRACT_API
    else "omitida (sin clave)",
)
"""
        ),
        markdown("## 2. OCR con coordenadas"),
        code(
            """
image_bgr = cv2.imread(str(IMAGE_PATH))
if image_bgr is None:
    raise FileNotFoundError(f"No se pudo leer {IMAGE_PATH}")

reader = easyocr.Reader(["es", "en"], gpu=False)
raw_ocr = reader.readtext(image_bgr, detail=1, paragraph=False)

def ocr_record(item: list[Any]) -> dict[str, Any]:
    bbox, text, confidence = item
    xs = [float(point[0]) for point in bbox]
    ys = [float(point[1]) for point in bbox]
    return {
        "text": text.strip(),
        "confidence": round(float(confidence), 4),
        "x_min": min(xs),
        "x_max": max(xs),
        "y_min": min(ys),
        "y_max": max(ys),
        "x_center": sum(xs) / len(xs),
        "y_center": sum(ys) / len(ys),
    }

ocr_df = pd.DataFrame(ocr_record(item) for item in raw_ocr).sort_values(["y_center", "x_min"])
display(ocr_df[["text", "confidence", "x_min", "y_min", "y_max"]].reset_index(drop=True))
"""
        ),
        markdown(
            """
## 3. Detección y asociación por fila

Se detectan candidatos con una expresión tolerante a espacios, paréntesis y guiones. Después se usa la geometría del OCR: los puntos medios entre teléfonos consecutivos delimitan cada fila. Dentro de esa banda se separan teléfono, hora, mensaje y etiqueta/nombre visible.
"""
        ),
        code(
            r'''
PHONE_PATTERN = re.compile(r"(?<!\w)(?:\+\s*\d{1,3}[\s.-]*)?(?:\(?\d{2,4}\)?[\s.-]*){2,4}\d{2,4}(?!\w)")
TIME_PATTERN = re.compile(r"^(?:[01]?\d|2[0-3])[:.]([0-5]\d)$")
URL_PATTERN = re.compile(r"(?i)\b(?:https?://|www\.)[^\s]+")

def normalized_time(text: str) -> str | None:
    return text.replace(".", ":") if TIME_PATTERN.fullmatch(text) else None

def order_reading_lines(regions: list[pd.Series]) -> list[pd.Series]:
    """Agrupa centros Y cercanos como una línea y ordena cada línea de izquierda a derecha."""
    if not regions:
        return []
    ordered_y = sorted(regions, key=lambda r: r["y_center"])
    lines: list[list[pd.Series]] = []
    for region in ordered_y:
        if not lines:
            lines.append([region])
            continue
        current_center = sum(item["y_center"] for item in lines[-1]) / len(lines[-1])
        current_height = max(item["y_max"] - item["y_min"] for item in lines[-1])
        region_height = region["y_max"] - region["y_min"]
        tolerance = max(18.0, 0.6 * max(current_height, region_height))
        if abs(region["y_center"] - current_center) <= tolerance:
            lines[-1].append(region)
        else:
            lines.append([region])
    return [item for line in lines for item in sorted(line, key=lambda r: r["x_min"])]

def phone_candidates(text: str) -> list[str]:
    values = []
    for match in PHONE_PATTERN.finditer(text):
        candidate = match.group(0).strip()
        digit_count = len(re.sub(r"\D", "", candidate))
        if 7 <= digit_count <= 15 and not TIME_PATTERN.fullmatch(candidate):
            values.append(candidate)
    return values

phone_rows = []
for idx, row in ocr_df.iterrows():
    for candidate in phone_candidates(row["text"]):
        phone_rows.append({"ocr_index": idx, "raw_phone": candidate, "y_center": row["y_center"]})

phones_df = pd.DataFrame(phone_rows).sort_values("y_center").reset_index(drop=True)
if phones_df.empty:
    raise RuntimeError("No se detectaron teléfonos. Revise el OCR o el patrón PHONE_PATTERN.")

def nearest_phone_distance(y: float) -> tuple[int, float]:
    distances = (phones_df["y_center"] - y).abs()
    pos = int(distances.values.argmin())
    return pos, float(distances.iloc[pos])

grouped: list[dict[str, Any]] = []
for pos, phone in phones_df.iterrows():
    phone_ocr_index = int(phone["ocr_index"])
    phone_region = ocr_df.loc[phone_ocr_index]
    assigned = []
    for idx, region in ocr_df.iterrows():
        nearest_pos, _ = nearest_phone_distance(float(region["y_center"]))
        if nearest_pos == pos:
            assigned.append((idx, region))

    times = [normalized_time(r["text"]) for i, r in assigned if normalized_time(r["text"])]
    below = [
        r for i, r in assigned
        if i != phone_ocr_index
        and r["y_center"] > phone_region["y_center"] + 8
        and not TIME_PATTERN.fullmatch(r["text"])
        and not phone_candidates(r["text"])
        and r["text"] not in {"1"}
    ]
    below = order_reading_lines(below)
    message = " ".join(r["text"] for r in below).strip()

    same_line = [
        r["text"] for i, r in assigned
        if i != phone_ocr_index
        and abs(r["y_center"] - phone_region["y_center"]) <= max(25, phone_region["y_max"] - phone_region["y_min"])
        and not TIME_PATTERN.fullmatch(r["text"])
        and not phone_candidates(r["text"])
        and not r["text"].isdigit()
    ]
    grouped.append({
        "telefono_ocr": phone["raw_phone"],
        "nombre_visible": " ".join(same_line).strip() or None,
        "mensaje": message or None,
        "hora_visible": times[0] if times else None,
        "urls": URL_PATTERN.findall(message),
        "confianza_telefono": phone_region["confidence"],
    })

conversations_df = pd.DataFrame(grouped)
display(conversations_df)
'''
        ),
        markdown(
            """
## 4. Normalización y geolocalización aproximada local

`phonenumbers` normaliza a E.164 y consulta metadatos del plan de numeración. `formato_valido` indica compatibilidad con el plan, no que la línea exista o esté activa. La zona es la asociada al prefijo/rango y puede diferir de la ubicación actual, especialmente por portabilidad, VoIP o roaming.
"""
        ),
        code(
            """
def local_phone_info(raw_phone: str, default_region: str = DEFAULT_REGION) -> dict[str, Any]:
    try:
        parsed = phonenumbers.parse(raw_phone, None if raw_phone.strip().startswith("+") else default_region)
        return {
            "telefono_e164": phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164),
            "telefono_nacional": phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.NATIONAL),
            "pais_codigo": phonenumbers.region_code_for_number(parsed),
            "pais_o_zona": geocoder.description_for_number(parsed, "es") or None,
            "operador_local": carrier.name_for_number(parsed, "es") or None,
            "zonas_horarias": list(timezone.time_zones_for_number(parsed)),
            "numero_posible": phonenumbers.is_possible_number(parsed),
            "formato_valido": phonenumbers.is_valid_number(parsed),
        }
    except phonenumbers.NumberParseException as exc:
        return {
            "telefono_e164": None,
            "telefono_nacional": None,
            "pais_codigo": None,
            "pais_o_zona": None,
            "operador_local": None,
            "zonas_horarias": [],
            "numero_posible": False,
            "formato_valido": False,
            "error_normalizacion": str(exc),
        }

local_info = conversations_df["telefono_ocr"].apply(local_phone_info).apply(pd.Series)
analysis_df = pd.concat([conversations_df, local_info], axis=1)
display(analysis_df)
"""
        ),
        markdown(
            """
## 5. Enriquecimiento opcional con Abstract Phone Validation API

El nivel gratuito anunciado permite 100 consultas mensuales. Se consulta una sola vez por número E.164, se aplican pausa y `timeout`, y los errores no interrumpen el análisis local. La clave nunca se incorpora a la URL registrada ni al archivo de resultados.
"""
        ),
        code(
            """
ABSTRACT_ENDPOINT = "https://phonevalidation.abstractapi.com/v1/"

def abstract_phone_lookup(phone_e164: str | None, api_key: str) -> dict[str, Any]:
    if not phone_e164 or not api_key:
        return {"api_estado": "omitida_sin_clave" if not api_key else "omitida_sin_numero"}
    try:
        response = requests.get(
            ABSTRACT_ENDPOINT,
            params={"api_key": api_key, "phone": phone_e164},
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
        location = payload.get("phone_location", {})
        phone_carrier = payload.get("phone_carrier", {})
        validation = payload.get("phone_validation", {})
        return {
            "api_estado": "ok",
            "api_valido": validation.get("is_valid", payload.get("valid")),
            "api_pais": location.get("country_name", payload.get("country_name")),
            "api_region": location.get("region"),
            "api_ciudad": location.get("city", payload.get("registered_location")),
            "api_operador": phone_carrier.get("name", payload.get("carrier")),
            "api_tipo_linea": phone_carrier.get("line_type", payload.get("line_type")),
        }
    except requests.RequestException as exc:
        return {"api_estado": "error_http", "api_error": str(exc)}
    except ValueError as exc:
        return {"api_estado": "error_json", "api_error": str(exc)}

api_cache: dict[str, dict[str, Any]] = {}
for phone_e164 in analysis_df["telefono_e164"].dropna().unique():
    if not ENABLE_ABSTRACT_API:
        api_cache[phone_e164] = {"api_estado": "deshabilitada_privacidad"}
    else:
        api_cache[phone_e164] = abstract_phone_lookup(phone_e164, ABSTRACT_API_KEY)
    if ENABLE_ABSTRACT_API and ABSTRACT_API_KEY:
        time.sleep(0.4)  # Máximo 2.5 solicitudes/s, debajo del límite gratuito publicado de 3/s.

api_info = analysis_df["telefono_e164"].apply(
    lambda value: api_cache.get(value, {"api_estado": "omitida_sin_numero"})
).apply(pd.Series)
final_df = pd.concat([analysis_df, api_info], axis=1)
display(final_df)
"""
        ),
        markdown("## 6. Indicadores de contenido y exportación"),
        code(
            r'''
def message_indicators(message: str | None) -> dict[str, Any]:
    text = message or ""
    lowered = text.lower()
    urgency_terms = ["urgente", "ahora", "inmediatamente", "último aviso", "1000"]
    credential_terms = ["contraseña", "clave", "código", "verifica", "cuenta", "login"]
    urls = URL_PATTERN.findall(text)
    return {
        "contiene_url": bool(urls),
        "cantidad_urls": len(urls),
        "indicio_urgencia": any(term in lowered for term in urgency_terms),
        "indicio_credenciales": any(term in lowered for term in credential_terms),
    }

indicators = final_df["mensaje"].apply(message_indicators).apply(pd.Series)
final_df = pd.concat([final_df, indicators], axis=1)

csv_path = RESULTS_DIR / "whatsapp_phone_analysis.csv"
json_path = RESULTS_DIR / "whatsapp_phone_analysis.json"
final_df.to_csv(csv_path, index=False, encoding="utf-8-sig")
json_path.write_text(
    json.dumps(final_df.where(pd.notna(final_df), None).to_dict(orient="records"), ensure_ascii=False, indent=2),
    encoding="utf-8",
)

columns = [
    "telefono_ocr", "telefono_e164", "nombre_visible", "mensaje", "hora_visible",
    "pais_codigo", "pais_o_zona", "formato_valido", "api_estado", "api_region",
    "api_ciudad", "api_operador", "api_tipo_linea", "contiene_url",
    "indicio_urgencia", "indicio_credenciales",
]
display(final_df.reindex(columns=columns))
print(f"CSV:  {csv_path}")
print(f"JSON: {json_path}")
'''
        ),
        markdown(
            """
## Interpretación responsable

- `pais_o_zona` y los datos de API son aproximaciones del plan de numeración o registro, no GPS.
- `formato_valido=True` no prueba que la línea esté activa ni que sea una cuenta de WhatsApp.
- `nombre_visible` sólo recoge texto mostrado junto al número; no confirma identidad legal.
- Una URL o palabra de urgencia es un indicador para revisión, no una sentencia automática de phishing.
- Para producción: cifrar o enmascarar teléfonos, definir retención, registrar consentimiento/base legal y limitar el acceso a los resultados.
"""
        ),
    ]
    return nb


def main() -> None:
    nbf.write(build_notebook(), NOTEBOOK)
    print(f"Generado: {NOTEBOOK}")


if __name__ == "__main__":
    main()
