from __future__ import annotations

from pathlib import Path

import nbformat as nbf
from nbclient import NotebookClient


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "02_analisis_dataset_es.ipynb"


def md(value: str):
    return nbf.v4.new_markdown_cell(value.strip())


def code(value: str):
    return nbf.v4.new_code_cell(value.strip())


def build():
    notebook = nbf.v4.new_notebook()
    notebook.metadata["kernelspec"] = {"display_name": ".venv (Python 3)", "language": "python", "name": "python3"}
    notebook.metadata["language_info"] = {"name": "python", "version": "3"}
    notebook.cells = [
        md("""
# Dataset maestro exclusivamente en español

Este cuaderno verifica el corpus español generado con Lingua 2.2.0. Explica qué entró, qué se excluyó y cuál
de los tres archivos debe utilizarse en cada futura tarea. No entrena modelos ni crea particiones definitivas.
"""),
        code("""
from pathlib import Path
import json
import re
import matplotlib.pyplot as plt
import pandas as pd
from IPython.display import display

plt.style.use("seaborn-v0_8-whitegrid")
pd.set_option("display.max_columns", 50)
pd.set_option("display.max_colwidth", 100)

HERE = Path.cwd()
if not (HERE / "processed" / "manifest_es.json").exists():
    HERE = HERE / "notebooks" / "dataset-maestro"

manifest = json.loads((HERE / "processed" / "manifest_es.json").read_text(encoding="utf-8"))
master = pd.read_csv(HERE / "processed" / "phishing_master_es.csv", low_memory=False)
binary = pd.read_csv(HERE / "processed" / "phishing_master_binary_es.csv", low_memory=False)
types = pd.read_csv(HERE / "processed" / "phishing_master_types_es.csv", low_memory=False)
excluded = pd.read_csv(HERE / "intermediate" / "language_exclusions_es.csv", low_memory=False)
all_sources = pd.read_csv(HERE / "reports" / "spanish" / "language_distribution_all_sources.csv")
dictionary = pd.read_csv(HERE / "processed" / "data_dictionary_es.csv")

print(f"Maestro español: {len(master):,} registros")
print(f"Detector: {manifest['detector']['name']} {manifest['detector']['version']}")
"""),
        md("""
## 1. Regla de idioma

La detección usa el contenido real, no sólo la columna declarada. Para decidir se retiran temporalmente URLs,
correos, teléfonos y códigos; el texto guardado no cambia. Se incluyen español claro y contenido principalmente
español. Inglés, otros idiomas, bilingües sustanciales y texto insuficiente se excluyen.
"""),
        code("""
display(pd.Series(manifest["thresholds"], name="valor").to_frame())

checks = {
    "language_sólo_es": sorted(master["language"].unique().tolist()),
    "detected_language_sólo_es": sorted(master["detected_language"].unique().tolist()),
    "filas_con_texto": int((master["subject"].fillna("").str.strip().ne("") | master["message"].fillna("").str.strip().ne("")).sum()),
    "ids_únicos": bool(master["id"].is_unique),
}
display(pd.Series(checks, name="resultado").to_frame())
"""),
        md("""
## 2. Revisión de las diez fuentes

El inventario incluye fuentes que no se integran por duplicación, etiqueta ambigua o traducción. Esto permite
conocer su contenido español sin convertirlas automáticamente en datos de entrenamiento.
"""),
        code("""
display(all_sources)
plot = all_sources.set_index("source_dataset")[["spanish", "english", "other", "bilingual", "undetermined"]]
plot.plot.barh(stacked=True, figsize=(11, 7), color=["#16a34a", "#2563eb", "#dc2626", "#f59e0b", "#64748b"])
plt.title("Idioma detectado por fuente original")
plt.xlabel("Registros")
plt.ylabel("")
plt.tight_layout()
plt.show()
"""),
        md("""
## 3. Productos españoles

- `phishing_master_es.csv`: todas las filas españolas aceptadas, incluidas modalidades `unknown`.
- `phishing_master_binary_es.csv`: vista verificada para la futura detección binaria.
- `phishing_master_types_es.csv`: sólo phishing con modalidad conocida para clasificación supervisada.

`unknown` no se inventa ni se transforma: permanece en el maestro y se excluye de la vista multiclase.
"""),
        code("""
products = pd.DataFrame([
    ["Maestro español", len(master), "Auditoría y corpus completo"],
    ["Binario español", len(binary), "Legítimo frente a phishing"],
    ["Modalidades españolas", len(types), "Smishing frente a spear phishing"],
], columns=["producto", "registros", "uso"])
display(products)
"""),
        md("""
## 4. Distribución binaria

El corpus permite un primer experimento, pero phishing representa una mayoría clara. No se debe aplicar SMOTE
antes de resolver grupos y particiones; posteriormente puede evaluarse `class_weight` dentro del entrenamiento.
"""),
        code("""
binary_counts = master["is_phishing"].map({0: "Legítimo", 1: "Phishing"}).value_counts()
display(binary_counts.rename("registros").to_frame().assign(porcentaje=lambda x: (x.registros / len(master) * 100).round(2)))
binary_counts.plot.bar(rot=0, color=["#dc2626", "#16a34a"], figsize=(7, 4), title="Clase binaria en español")
plt.ylabel("Registros")
plt.tight_layout()
plt.show()
"""),
        md("""
## 5. Modalidades disponibles

Sólo hay volumen para `smishing` y `spear_phishing`. No existen ejemplos suficientes y justificados de whaling,
clone phishing u otras categorías. El modelo futuro no podrá aprender clases ausentes.
"""),
        code("""
type_counts = master["phishing_type"].value_counts()
display(type_counts.rename("registros").to_frame().assign(porcentaje=lambda x: (x.registros / len(master) * 100).round(2)))
type_counts.plot.bar(rot=20, color="#7c3aed", figsize=(8, 4), title="Modalidad en el maestro español")
plt.ylabel("Registros")
plt.tight_layout()
plt.show()

print("Clases entrenables:", sorted(types["phishing_type"].unique()))
"""),
        md("""
## 6. Sesgo por fuente

Cada modalidad está fuertemente asociada a una fuente. Un clasificador puede aprender estilo o procedencia en
vez de modalidad. La evaluación debe separar grupos similares y, si es posible, reservar una fuente externa.
"""),
        code("""
source_class = pd.crosstab(master["source_dataset"], master["is_phishing"])
source_class.columns = ["Legítimo" if value == 0 else "Phishing" for value in source_class.columns]
display(source_class)
source_class.plot.barh(stacked=True, figsize=(9, 5), color=["#16a34a", "#dc2626"], title="Clase por fuente")
plt.xlabel("Registros")
plt.ylabel("")
plt.tight_layout()
plt.show()
"""),
        md("""
## 7. Motivos de exclusión

Las exclusiones conservan ID, fuente, confianza, margen, participación española y decisión. No incluyen una copia
del mensaje completo, evitando duplicación innecesaria.
"""),
        code("""
reasons = excluded["exclusion_reason"].value_counts()
display(reasons.rename("registros").to_frame())
reasons.sort_values().plot.barh(figsize=(8, 4), color="#ea580c", title="Registros excluidos del maestro integrado")
plt.xlabel("Registros")
plt.tight_layout()
plt.show()
"""),
        md("""
## 8. Confianza de las filas aceptadas

La confianza y el margen son metadatos de auditoría. No deben utilizarse como features predictoras del phishing.
"""),
        code("""
display(master[["confidence", "margin", "spanish_confidence", "spanish_share", "letters", "words"]].describe().T)
fig, axes = plt.subplots(1, 2, figsize=(11, 4))
master["confidence"].hist(bins=30, ax=axes[0], color="#2563eb")
axes[0].set_title("Confianza del idioma principal")
master["margin"].hist(bins=30, ax=axes[1], color="#0f766e")
axes[1].set_title("Margen entre primer y segundo idioma")
plt.tight_layout()
plt.show()
"""),
        md("""
## 9. Calidad, duplicados y similitud

Los duplicados no se eliminan automáticamente. `exact_group_id` y `related_group_id` deben mantener campañas y
variantes juntas durante la futura partición.
"""),
        code("""
exact = pd.read_csv(HERE / "reports" / "spanish" / "exact_duplicate_groups_es.csv")
similar = pd.read_csv(HERE / "reports" / "spanish" / "similar_message_candidates_es.csv")
conflicts = pd.read_csv(HERE / "reports" / "spanish" / "label_conflicts_es.csv")
quality = pd.DataFrame([
    ["Grupos duplicados exactos", len(exact), int(exact["group_size"].sum())],
    ["Candidatos similares", len(similar), int(similar["group_size"].sum())],
    ["Conflictos binarios", len(conflicts), int(conflicts["group_size"].sum()) if len(conflicts) else 0],
], columns=["control", "grupos", "filas_involucradas"])
display(quality)
display(exact.sort_values("group_size", ascending=False).head(10))
"""),
        md("""
## 10. Texto original y texto normalizado

`message` y `subject` conservan el contenido. `text_normalized` sólo aplica Unicode NFKC y uniforma espacios; no
elimina acentos, interrogaciones, exclamaciones, URLs, correos ni teléfonos.
"""),
        code(r"""
def protect(value):
    text = str(value or "")
    text = re.sub(r"[\w.+-]+@[\w.-]+", "<EMAIL>", text)
    text = re.sub(r"(?i)\b(?:https?://|www\.)\S+", "<URL>", text)
    text = re.sub(r"(?<!\w)(?:\+?\d[\d ()-]{6,}\d)(?!\w)", "<PHONE>", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:220] + ("…" if len(text) > 220 else "")

indices = [group.sample(1, random_state=42).index[0] for _, group in master.groupby(["source_dataset", "is_phishing"])]
sample = master.loc[indices].copy()
sample["vista_protegida"] = sample["text_normalized"].map(protect)
display(sample[["source_dataset", "is_phishing", "phishing_type", "confidence", "vista_protegida"]])
"""),
        md("""
## 11. Variables para futuros modelos

### Features iniciales

`subject`, `message` o `text_normalized`, más `message_length`, `url_count`, `special_char_count`,
`urgency_term_count` y `credential_term_count`. `channel` puede funcionar como enrutador o evaluarse mediante
ablación.

### No usar como features

Fuente, IDs, etiqueta original, licencia, estado de etiqueta, fecha, grupos, decisión de idioma, confianza de
idioma y advertencias de calidad. Son variables de trazabilidad o revelarían la construcción del dataset.
"""),
        code("""
display(dictionary)
"""),
        md("""
## 12. Recomendación

El conjunto binario tiene volumen para comenzar experimentos controlados, aunque su proporción aproximada es
78 % phishing y 22 % legítimo. La clasificación de modalidades puede iniciar como problema binario entre
smishing y spear phishing, pero no como taxonomía completa. Debe reportarse rendimiento por fuente y conservar
`unknown` para evaluación abierta o detección fuera de distribución.

Antes de entrenar: resolver grupos relacionados, crear particiones por grupo, comprobar el balance por fuente y
ajustar cualquier vectorizador únicamente con train.
"""),
    ]
    return notebook


def main():
    notebook = build()
    NotebookClient(
        notebook, timeout=600, kernel_name="python3",
        resources={"metadata": {"path": str(ROOT)}},
    ).execute()
    nbf.write(notebook, OUTPUT)
    print(f"Cuaderno creado y ejecutado: {OUTPUT}")


if __name__ == "__main__":
    main()
