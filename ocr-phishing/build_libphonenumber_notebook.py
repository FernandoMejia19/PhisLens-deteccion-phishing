"""Genera el notebook de evaluación de Google libphonenumber."""

from pathlib import Path

import nbformat as nbf


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "analisis-google-libphonenumber.ipynb"


def md(text: str):
    return nbf.v4.new_markdown_cell(text.strip())


def code(text: str):
    return nbf.v4.new_code_cell(text.strip())


def main() -> None:
    nb = nbf.v4.new_notebook()
    nb.metadata["kernelspec"] = {"display_name": ".venv (Python 3)", "language": "python", "name": "python3"}
    nb.metadata["language_info"] = {"name": "python", "version": "3"}
    nb.cells = [
        md("""
# Evaluación de Google libphonenumber para PhisLens

Este cuaderno analiza localmente los teléfonos extraídos por OCR usando `phonenumbers`, port en Python de Google libphonenumber. Obtiene formato E.164, país/región, ciudad o zona cuando el prefijo lo permite, tipo de línea, operador original, zonas horarias y validez según metadatos.

**Límite esencial:** un número válido para el plan de numeración no necesariamente está asignado, activo ni pertenece a quien dice ser. La ubicación describe el rango/prefijo, no la posición actual del dispositivo.
"""),
        code("""
from pathlib import Path
import sys
import pandas as pd
import matplotlib.pyplot as plt
import phonenumbers

HERE = Path.cwd()
if not (HERE / "analyze_libphonenumber.py").exists():
    HERE = HERE / "ocr-phishing"
sys.path.insert(0, str(HERE))
from analyze_libphonenumber import analyze_number

RESULTS = HERE / "results"
source = pd.read_csv(RESULTS / "whatsapp_phone_analysis.csv")
print("phonenumbers:", phonenumbers.__version__)
print("Registros OCR:", len(source))
"""),
        md("## 1. Metadatos obtenidos de los números de prueba"),
        code("""
enriched = source["telefono_ocr"].apply(analyze_number).apply(pd.Series)
columns = [
    "telefono_entrada", "telefono_e164", "pais", "region_iso", "ciudad_o_zona",
    "granularidad_ubicacion", "tipo_numero", "numero_posible",
    "motivo_posibilidad", "numero_valido_metadatos", "operador_original",
]
display(enriched[columns])
"""),
        md("""
En el ejemplo los diez números llevan `+1`, por lo que el país se identifica como Estados Unidos sin asumir una región por defecto. La ciudad sólo aparece cuando el plan norteamericano y los metadatos geográficos tienen precisión suficiente; en otros casos se devuelve estado o región. Los diez coinciden con rangos asignables, pero esto no confirma que esas líneas estén operativas.
"""),
        code("""
summary = pd.DataFrame({
    "métrica": ["parseados", "posibles", "válidos por metadatos", "con zona", "con operador original"],
    "cantidad": [
        int(enriched["parseado"].sum()), int(enriched["numero_posible"].sum()),
        int(enriched["numero_valido_metadatos"].sum()), int(enriched["ciudad_o_zona"].notna().sum()),
        int(enriched["operador_original"].notna().sum()),
    ],
})
display(summary)
enriched["ciudad_o_zona"].value_counts().sort_values().plot.barh(figsize=(8, 4), title="Zona asociada al prefijo")
plt.xlabel("números"); plt.tight_layout(); plt.show()
"""),
        md("## 2. Casos de control: válidos, inválidos y región asumida"),
        code("""
cases = pd.DataFrame([
    ("+593 2 246 0000", "EC", "Ejemplo fijo de Ecuador con prefijo internacional"),
    ("0987654321", "EC", "Formato nacional: Ecuador se asume por contexto"),
    ("12345", "EC", "Demasiado corto"),
    ("+593 999999999999", "EC", "Demasiado largo"),
], columns=["entrada", "region", "caso"])
case_info = cases.apply(lambda row: analyze_number(row["entrada"], row["region"]), axis=1).apply(pd.Series)
display(pd.concat([cases, case_info[["region_asumida", "telefono_e164", "pais", "ciudad_o_zona", "tipo_numero", "motivo_posibilidad", "numero_valido_metadatos"]]], axis=1))
"""),
        md("""
## 3. Utilidad para PhisLens

**Sí sirve**, pero como enriquecimiento y control de calidad, no como detector de phishing independiente.

Características recomendadas para el modelo: región del plan, tipo de número, posible/válido, región asumida, presencia de prefijo internacional, discrepancia entre país declarado y región telefónica, número geográfico y zona horaria. El teléfono completo y el prefijo exacto no deben usarse como identificadores memorizables.

No debe inferirse fraude porque el número sea extranjero, VoIP o inválido: puede ser un error OCR, roaming, portabilidad o un contacto legítimo. La señal gana valor al combinarse con texto, URL, suplantación, urgencia y solicitud de credenciales.
"""),
        md("""
## 4. Privacidad y despliegue

`libphonenumber` trabaja sin API y no transmite el número. Es preferible a servicios externos para la primera fase. Guardar E.164 sólo si es necesario; para entrenamiento se recomienda un hash con sal del número y variables derivadas. Aplicar acceso restringido, cifrado y retención limitada.

Actualizar periódicamente la dependencia porque los planes de numeración cambian. Registrar `version_phonenumbers` junto con cada extracción para reproducibilidad.
"""),
    ]
    nbf.write(nb, OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    main()
