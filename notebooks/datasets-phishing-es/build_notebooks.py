"""Genera los cuadernos reproducibles del estudio de datasets de phishing en español."""

from __future__ import annotations

import json
import hashlib
from pathlib import Path


ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"


def markdown(text: str) -> dict:
    source = text.strip() + "\n"
    return {
        "cell_type": "markdown",
        "id": hashlib.sha1(source.encode("utf-8")).hexdigest()[:8],
        "metadata": {},
        "source": source,
    }


def code(source: str) -> dict:
    source = source.strip() + "\n"
    return {
        "cell_type": "code",
        "id": hashlib.sha1(source.encode("utf-8")).hexdigest()[:8],
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": source,
    }


def notebook(cells: list[dict]) -> dict:
    return {
        "cells": cells,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python", "version": "3"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }


SETUP = r"""
from pathlib import Path
import json
import pandas as pd
import matplotlib.pyplot as plt

HERE = Path.cwd()
while not (HERE / "notebooks" / "datasets-phishing-es").exists() and HERE != HERE.parent:
    HERE = HERE.parent
ROOT = HERE / "notebooks" / "datasets-phishing-es"
DATA = ROOT / "data"
pd.set_option("display.max_colwidth", 100)
plt.style.use("seaborn-v0_8-whitegrid")
"""


def phishling() -> dict:
    return notebook([
        markdown("""
# PhishLing-ES: análisis de correo phishing

**Tipo cubierto:** phishing por correo electrónico y patrones lingüísticos.  
**Fuente:** [Hugging Face](https://huggingface.co/datasets/dana4programming/PhishLing_ES_Phishing_Linguistic_Analysis).  
**Licencia declarada:** CC BY 4.0.

Corpus personal, pequeño y manualmente anotado de correos recibidos por una usuaria mexicana. El objetivo de este cuaderno es comprobar el contenido descargado, no repetir únicamente la ficha publicada.
"""),
        code(SETUP + '\ndf = pd.read_csv(DATA / "phishling_es.csv")\ndf.head(3)'),
        markdown("""
## Procedencia y fechas

- Recopilado de la carpeta de spam de una estudiante de lingüística; correos dirigidos a usuarios mexicanos.
- Fechas observadas: junio–julio de 2026.
- La ficha indica 25 correos de spam/phishing y reconoce sesgo de una sola recolectora.
- No contiene el cuerpo completo del correo; conserva asunto, dominios y anotaciones lingüísticas.
"""),
        code(r"""
fechas = pd.to_datetime(df["Fecha"], dayfirst=True, errors="coerce")
resumen = pd.DataFrame({
    "métrica": ["registros", "columnas", "fecha mínima", "fecha máxima", "duplicados completos"],
    "valor": [len(df), len(df.columns), fechas.min().date(), fechas.max().date(), int(df.duplicated().sum())],
})
resumen
"""),
        markdown("## Etiquetas y cobertura lingüística"),
        code(r"""
fig, axes = plt.subplots(1, 2, figsize=(12, 4))
df["Veredicto final"].value_counts().plot.bar(ax=axes[0], title="Veredicto final", color="#dc6b5f")
df["Idioma"].value_counts().plot.bar(ax=axes[1], title="Idioma", color="#4c78a8")
for ax in axes:
    ax.set_ylabel("correos")
    ax.tick_params(axis="x", rotation=30)
plt.tight_layout()
plt.show()
pd.DataFrame({
    "veredicto": df["Veredicto final"].value_counts(),
}).join(df.groupby("Veredicto final")["Idioma"].agg(lambda x: ", ".join(sorted(x.unique()))))
"""),
        markdown("""
## Etiquetas disponibles

`Veredicto final` distingue **Phishing confirmado**, **Ambiguo** y **Spam comercial agresivo**. Otras anotaciones describen tipo de engaño, urgencia, manipulación de caracteres, registro lingüístico, personalización, coherencia del dominio, infraestructura y riesgo.

El nombre puede inducir a error: sólo **9 de 25** registros están marcados como español y 16 como inglés. Tampoco existe una clase legítima. Por eso no permite entrenar por sí solo un clasificador phishing/no-phishing.
"""),
        code(r"""
campos = ["Tipo de engaño", "Estrategia de urgencia", "Manipulación de caracteres", "Riesgo"]
for campo in campos:
    print(f"\n{campo}")
    display(df[campo].value_counts(dropna=False).head(10).to_frame("cantidad"))
"""),
        markdown("""
## ¿Sirve para PhisLens?

**Sí, con utilidad limitada y auxiliar.** Sirve para diseñar atributos lingüísticos, estudiar infraestructura compartida y crear casos cualitativos de correo mexicano. No es suficiente para entrenar ni evaluar un modelo general: es muy pequeño, mezcla idiomas, carece de correos legítimos, no incluye el cuerpo completo y proviene de una sola persona.

**Uso recomendado:** conservar sus etiquetas finas como una tarea auxiliar; no duplicar registros en train/test; añadir `source_dataset=phishling_es`; usar SpaPhish/SpearPhishMX como núcleo de correo y reservar PhishLing-ES para validación cualitativa o enriquecimiento manual.
"""),
    ])


def imc25() -> dict:
    return notebook([
        markdown("""
# IMC25 Smishing: subconjunto en español

**Tipo cubierto:** smishing (phishing por SMS).  
**Fuente:** [repositorio oficial](https://github.com/reportsmishing/Smishing-Dataset-IMC25) y [artículo IMC 2025](https://doi.org/10.1145/3730567.3764431).  
**Licencia:** CC BY 4.0.

El CSV completo se conserva localmente porque permite reproducir el filtrado por idioma y auditar la distribución real.
"""),
        code(SETUP + '\ndf = pd.read_csv(DATA / "imc25_smishing.csv")\nes = df[df["language"].astype(str).str.casefold().eq("spanish")].copy()\n(len(df), len(es), es.head(3))'),
        markdown("""
## Procedencia y recolección

Los autores reunieron reportes públicos de Twitter/X, Reddit, Smishing.eu, Pastebin y Smishtank. Las ventanas por fuente abarcan **2017–2024**: Twitter y Reddit 2017–2023, Smishing.eu 2021–2023, Pastebin 2021–2022 y Smishtank 2022–2024. El texto y metadatos fueron extraídos de reportes e imágenes, con seudonimización de datos personales.

El archivo publicado tiene 33.869 filas; 4.639 están etiquetadas como español. Todos son reportes de smishing: no hay clase legítima.
"""),
        code(r"""
pd.DataFrame({
    "métrica": ["filas totales", "filas en español", "% español", "columnas", "duplicados de texto ES", "textos ES nulos"],
    "valor": [len(df), len(es), round(100*len(es)/len(df), 2), len(df.columns),
              int(es["text"].duplicated().sum()), int(es["text"].isna().sum())],
})
"""),
        markdown("## Etiquetas: categoría de estafa y principios de persuasión"),
        code(r"""
tipos = es["scam_type"].fillna("sin etiqueta").value_counts()
ax = tipos.sort_values().plot.barh(figsize=(9, 5), color="#e45756", title="Categorías de smishing en español")
ax.set_xlabel("mensajes")
ax.set_ylabel("")
plt.tight_layout(); plt.show()
tipos.to_frame("cantidad").assign(porcentaje=lambda x: (100*x["cantidad"]/len(es)).round(2))
"""),
        code(r"""
lures = (es["lure_principles"].fillna("").str.split(",").explode().str.strip())
lures = lures[lures.ne("")].value_counts()
lures.to_frame("cantidad").assign(porcentaje=lambda x: (100*x["cantidad"]/len(es)).round(2))
"""),
        markdown("""
## Calidad y riesgos

- `scam_type` ofrece clases útiles: banca, entregas, gobierno, telecomunicaciones, “hey mum/dad”, spam y otros.
- `lure_principles` permite modelar autoridad, urgencia, distracción, necesidad/codicia y amabilidad.
- El texto reemplaza PII, URLs y fechas por marcadores; mejora privacidad pero elimina señales léxicas del dominio.
- La selección nace de reportes públicos: sobre-representa a víctimas que publican y campañas visibles.
- Parte del texto se extrajo de capturas mediante visión/OCR; puede contener errores.
- Deduplicar por texto normalizado antes de dividir y agrupar por campaña/entidad para evitar fuga.
"""),
        markdown("""
## ¿Sirve para PhisLens?

**Sí, es el hallazgo más útil.** Es grande, reciente, real, multiclase, tiene 4.639 mensajes en español y licencia clara. Es adecuado para entrenar un clasificador de **subtipo de smishing** y analizar señuelos.

**No sirve solo para detección binaria**, porque todas las filas son maliciosas. Debe combinarse con SMS legítimos en español bajo una licencia compatible. Se recomienda mantener dos objetivos separados: `channel=smishing` y `smishing_scam_type`; conservar `source_dataset`, idioma y marcadores; y evaluar con un holdout por fuente o campaña.
"""),
    ])


def habla() -> dict:
    return notebook([
        markdown("""
# HABLA: audio español como apoyo para vishing

**Tipo relacionado:** vishing y suplantación de voz.  
**Fuente:** [Zenodo DOI 10.5281/zenodo.7370804](https://doi.org/10.5281/zenodo.7370804) y [artículo Interspeech 2023](https://doi.org/10.21437/Interspeech.2023-2272).  
**Publicación del dataset:** 1 de diciembre de 2022.  
**Licencia:** CC BY 4.0 para las fuentes de voz auténtica y la distribución indicada por los autores.

No se descargan los audios por su tamaño. El análisis usa la ficha técnica y las cantidades publicadas.
"""),
        code(SETUP + r'''
clases = pd.DataFrame({
    "etiqueta": ["bonafide", "spoof"],
    "cantidad": [22816, 58000],
})
metodos = pd.DataFrame({
    "método": ["StarGAN", "CycleGAN", "Diffusion", "TTS", "TTS-StarGAN", "TTS-Diff"],
    "tipo": ["VC", "VC", "VC", "TTS", "TTS+VC", "TTS+VC"],
    "cantidad": [16000, 16000, 16000, 5000, 2500, 2500],
})
clases
'''),
        markdown("""
## Origen y etiquetas

Las 22.816 muestras reales proceden de corpus OpenSLR de Argentina, Chile, Colombia, Perú y Venezuela (162 hablantes). Los autores generaron 58.000 falsificaciones con conversión de voz y texto-a-voz. Cada audio queda etiquetado como `bonafide` o `spoof`, y los falsos incluyen el método generador. La ficha no informa una ventana exacta de grabación de todos los corpus de origen; sí documenta la publicación en 2022 y el artículo en 2023.
"""),
        code(r"""
fig, axes = plt.subplots(1, 2, figsize=(12, 4))
clases.set_index("etiqueta")["cantidad"].plot.bar(ax=axes[0], color=["#4c78a8", "#e45756"], title="Clases")
metodos.set_index("método")["cantidad"].plot.bar(ax=axes[1], color="#72b7b2", title="Métodos de falsificación")
axes[0].tick_params(axis="x", rotation=0)
axes[1].tick_params(axis="x", rotation=35)
plt.tight_layout(); plt.show()
metodos
"""),
        markdown("""
## ¿Sirve para PhisLens?

**Sirve como dataset auxiliar de anti-spoofing de voz, no como dataset de vishing.** Ayuda a detectar voz sintética o convertida en español y cubre cinco acentos latinoamericanos, algo valioso para ataques que usan clonación de voz.

No contiene llamadas fraudulentas, transcripciones de engaño, intención, marca suplantada, urgencia ni etiqueta `vishing`. Un vishing realizado por una persona real aparecería como `bonafide`. Por eso no debe etiquetarse automáticamente como vishing ni mezclarse con texto de correo/SMS en un único clasificador. Úsese en un módulo acústico separado cuya salida sea `voz_auténtica/voz_sintética`, combinada después con un modelo semántico de transcripción y metadatos de llamada.
"""),
    ])


def trap4phish() -> dict:
    return notebook([
        markdown("""
# CIC-Trap4Phish 2025: apoyo para quishing

**Tipo cubierto:** quishing (phishing mediante códigos QR) y adjuntos maliciosos.  
**Fuente:** [Canadian Institute for Cybersecurity, UNB](https://www.unb.ca/cic/datasets/trap4phish2025.html).  
**Publicación/paper:** dataset denominado 2025; artículo publicado en febrero de 2026.  
**Licencia/condiciones:** la política de CIC permite uso y redistribución con cita al dataset y al artículo; no se muestra un identificador SPDX específico en la ficha.

El millón de imágenes QR no se copia al repositorio. Este cuaderno audita los metadatos publicados y la adecuación al objetivo.
"""),
        code(SETUP + r'''
formatos = pd.DataFrame({
    "formato": ["Word", "Excel", "PDF", "HTML", "QR Code", "URL Strings"],
    "benigno": [10000, 10000, 10000, 10000, 430000, 433918],
    "malicioso": [10000, 10000, 10000, 10000, 575000, 614656],
    "total_publicado": [20000, 20000, 20000, 20000, 1000000, 1048576],
})
formatos["suma_clases"] = formatos["benigno"] + formatos["malicioso"]
formatos["diferencia_ficha"] = formatos["suma_clases"] - formatos["total_publicado"]
formatos
'''),
        markdown("""
## Origen, etiquetas y control de consistencia

Combina muestras maliciosas de repositorios verificados con benignas obtenidas mediante rastreo web controlado y documentos sintéticos. Las etiquetas son `benign` y `malicious` por formato. La ficha no publica fechas exactas de recolección de cada fuente.

Hay una inconsistencia menor pero relevante: para QR se publican 430.000 benignos + 575.000 maliciosos (= 1.005.000), mientras la columna total dice 1.000.000. El cuaderno la conserva en vez de corregirla sin evidencia.
"""),
        code(r"""
ax = formatos.set_index("formato")[["benigno", "malicioso"]].plot.bar(figsize=(10, 5), color=["#4c78a8", "#e45756"])
ax.set_yscale("log")
ax.set_ylabel("muestras (escala log)")
ax.set_title("CIC-Trap4Phish: distribución publicada")
plt.xticks(rotation=30, ha="right"); plt.tight_layout(); plt.show()
formatos[["formato", "diferencia_ficha"]]
"""),
        markdown("""
## ¿Sirve para PhisLens?

**Sí para un detector visual/URL de quishing; no como corpus español.** Un QR no tiene idioma hasta que se analiza el contexto o la página de destino. El dataset es muy grande y útil para aprender `QR benigno/malicioso` o `URL benigna/maliciosa`, pero no enseña lenguaje español, intención ni modalidad de mensaje.

Recomendación: entrenar o evaluar un módulo independiente que decodifique el QR de forma segura y clasifique la URL, sin abrirla. Después combinar su salida con OCR del texto circundante en español. Antes de descargar, confirmar espacio, condiciones exactas incluidas en el paquete y hashes. No mezclar las imágenes QR con filas textuales de SpaPhish como si compartieran las mismas variables.
"""),
    ])


def comparativo() -> dict:
    return notebook([
        markdown("""
# Comparación y selección para PhisLens

Se priorizaron cuatro modalidades actuales con datos públicos analizables: correo, SMS, voz y QR. El spear phishing ya está cubierto en el repositorio por **SpearPhishMX**, por lo que no se añadió una traducción sintética de menor calidad.
"""),
        code(SETUP + r'''
catalogo = pd.DataFrame([
    ["PhishLing-ES", "correo", "mixto: 9 ES/16 EN", 25, "CC BY 4.0", "Auxiliar", "No tiene legítimos ni cuerpo completo"],
    ["IMC25 Smishing ES", "SMS/smishing", "español", 4639, "CC BY 4.0", "Alta", "Sólo maliciosos; añadir SMS legítimos"],
    ["HABLA", "voz/anti-spoof", "español LATAM", 80816, "CC BY 4.0", "Auxiliar", "No etiqueta intención de vishing"],
    ["CIC-Trap4Phish", "QR/quishing", "independiente del idioma", 1000000, "uso con cita (CIC)", "Alta por módulo", "No es corpus lingüístico español"],
], columns=["dataset", "modalidad", "idioma", "registros", "licencia", "utilidad", "limitación principal"])
catalogo
'''),
        code(r"""
ax = catalogo.set_index("dataset")["registros"].sort_values().plot.barh(figsize=(9, 4), color="#4c78a8")
ax.set_xscale("log")
ax.set_xlabel("registros (escala log)")
ax.set_title("Tamaño publicado / subconjunto analizado")
plt.tight_layout(); plt.show()
"""),
        markdown("""
## Decisión

1. **Adoptar IMC25 (español)** para la rama de smishing y clasificación de subtipos.
2. **Usar CIC-Trap4Phish** en una rama visual/URL específica de quishing, tras revisar el paquete descargable.
3. **Usar HABLA** sólo si PhisLens incorporará audio; su tarea es autenticidad de voz, no vishing semántico.
4. **Mantener PhishLing-ES como corpus cualitativo**, no como base de entrenamiento.
5. **Conservar SpaPhish y SpearPhishMX** como núcleo de correo/spear phishing. No añadir por cantidad datasets traducidos automáticamente cuya procedencia original duplica corpus ingleses.

## Esquema de entrenamiento recomendado

No forzar una sola tabla plana. Usar expertos por modalidad y una capa final:

- `email_model`: texto + cabeceras → legítimo/phishing y señales de spear phishing.
- `sms_model`: texto → legítimo/smishing; si es smishing → subtipo (`banking`, `delivery`, etc.).
- `voice_model`: audio → auténtico/sintético; transcripción → señales semánticas de fraude.
- `qr_model`: imagen/URL decodificada → benigno/malicioso; OCR circundante → señales en español.

Cada partición debe conservar `source_dataset`, `record_id`, `channel`, `language`, `is_synthetic` y un `group_id` de campaña. La división debe hacerse por grupo/fuente, no aleatoriamente por fila, para reducir fuga de campañas duplicadas.
"""),
    ])


OUTPUTS = {
    "00_comparativo.ipynb": comparativo,
    "01_phishling_es.ipynb": phishling,
    "02_imc25_smishing_es.ipynb": imc25,
    "03_habla_vishing_auxiliar.ipynb": habla,
    "04_cic_trap4phish_quishing.ipynb": trap4phish,
}


def main() -> None:
    for filename, factory in OUTPUTS.items():
        (ROOT / filename).write_text(
            json.dumps(factory(), ensure_ascii=False, indent=1), encoding="utf-8"
        )
        print(f"Creado: {filename}")


if __name__ == "__main__":
    main()
