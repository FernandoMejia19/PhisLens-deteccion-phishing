from __future__ import annotations

from pathlib import Path

import nbformat as nbf
from nbclient import NotebookClient


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "01_analisis_dataset_maestro.ipynb"


def markdown(text: str) -> nbf.NotebookNode:
    return nbf.v4.new_markdown_cell(text.strip())


def code(text: str) -> nbf.NotebookNode:
    return nbf.v4.new_code_cell(text.strip())


def build_notebook() -> nbf.NotebookNode:
    notebook = nbf.v4.new_notebook()
    notebook.metadata["kernelspec"] = {
        "display_name": ".venv (Python 3)",
        "language": "python",
        "name": "python3",
    }
    notebook.metadata["language_info"] = {"name": "python", "version": "3"}
    notebook.cells = [
        markdown("""
# Análisis y manejo del dataset maestro de PhisLens

Este cuaderno explica la composición, calidad y uso previsto del dataset maestro. No entrena modelos, no aplica
SMOTE y no crea una partición definitiva. Su propósito es evitar decisiones prematuras y mostrar qué archivo
usar en cada etapa.

**Preguntas que responde**

1. ¿Qué contiene el maestro y de dónde proviene?
2. ¿Qué tan equilibradas están las clases, modalidades, canales e idiomas?
3. ¿Qué registros están verificados y cuáles siguen provisionales?
4. ¿Qué variables pueden ser features y cuáles causarían fuga de información?
5. ¿Cómo deberían manejarse duplicados y futuras particiones?
"""),
        code("""
from pathlib import Path
import json
import re

import matplotlib.pyplot as plt
import pandas as pd
from IPython.display import display, Markdown

pd.set_option("display.max_columns", 40)
pd.set_option("display.max_colwidth", 100)
plt.style.use("seaborn-v0_8-whitegrid")

HERE = Path.cwd()
if not (HERE / "processed" / "manifest.json").exists():
    candidate = HERE / "notebooks" / "dataset-maestro"
    if (candidate / "processed" / "manifest.json").exists():
        HERE = candidate
    else:
        raise FileNotFoundError("Ejecuta el cuaderno desde su carpeta o desde la raíz del proyecto")

PROCESSED = HERE / "processed"
REPORTS = HERE / "reports"
manifest = json.loads((PROCESSED / "manifest.json").read_text(encoding="utf-8"))
master = pd.read_csv(PROCESSED / "phishing_master.csv", low_memory=False)
binary = pd.read_csv(PROCESSED / "phishing_master_binary.csv", low_memory=False)
types = pd.read_csv(PROCESSED / "phishing_master_types.csv", low_memory=False)
dictionary = pd.read_csv(PROCESSED / "data_dictionary.csv")

print(f"Carpeta de trabajo: {HERE.resolve()}")
print(f"Maestro: {len(master):,} registros y {master.shape[1]} columnas")
"""),
        markdown("""
## 1. Los tres productos de datos

- **`phishing_master.csv`**: catálogo completo para auditoría y trazabilidad. Incluye datos provisionales.
- **`phishing_master_binary.csv`**: registros verificados para detección legítimo/phishing.
- **`phishing_master_types.csv`**: sólo phishing verificado cuya modalidad es conocida.

Esta separación evita que una licencia pendiente, una etiqueta ambigua o una modalidad desconocida se convierta
silenciosamente en verdad de entrenamiento.
"""),
        code("""
products = pd.DataFrame([
    {"producto": "Maestro completo", "registros": len(master), "uso": "Auditoría, trazabilidad y decisiones"},
    {"producto": "Detección binaria", "registros": len(binary), "uso": "Futuro modelo legítimo/phishing"},
    {"producto": "Modalidades", "registros": len(types), "uso": "Futuro clasificador de tipo"},
])
products["porcentaje_del_maestro"] = (products["registros"] / len(master) * 100).round(2)
display(products)
"""),
        markdown("""
## 2. Resumen general

La modalidad conocida se cuenta sólo cuando existe evidencia para asignar `smishing` o `spear_phishing`.
`unknown` se conserva como desconocido y nunca se transforma en phishing genérico.
"""),
        code("""
summary = pd.Series({
    "Datasets inventariados": manifest["inventory_sources"],
    "Fuentes integradas": manifest["integrated_sources"],
    "Registros totales": manifest["master"]["records"],
    "Legítimos": manifest["master"]["legitimate"],
    "Phishing": manifest["master"]["phishing"],
    "Modalidad conocida": manifest["master"]["known_type"],
    "Modalidad desconocida": manifest["master"]["unknown_type"],
    "Estado provisional": manifest["master"]["needs_review"],
    "Grupos duplicados exactos": manifest["audit"]["exact_duplicate_groups"],
    "Grupos candidatos similares": manifest["audit"]["similar_candidate_groups"],
    "Conflictos de etiqueta": manifest["audit"]["label_conflict_groups"],
}, name="valor")
display(summary.to_frame().style.format({"valor": "{:,.0f}"}))
"""),
        markdown("""
## 3. Esquema y papel de cada variable

El diccionario separa objetivos, features, metadatos y variables de agrupación. En particular,
`source_dataset`, `original_label`, IDs y grupos son útiles para auditoría, pero producirían fuga si se entregan
al modelo.
"""),
        code("""
display(dictionary)
print("Columnas reales:")
print(master.columns.tolist())
"""),
        markdown("""
## 4. Composición por fuente

El corpus de 50 mil correos representa más de la mitad del maestro y está marcado como provisional. IMC25 aporta
la mayor parte de los SMS maliciosos. Por tanto, una partición aleatoria mediría en gran parte la capacidad de
reconocer estas fuentes, no necesariamente la generalización a ataques nuevos.
"""),
        code("""
source_table = (
    master.groupby(["source_dataset", "label_status"])
    .agg(registros=("id", "size"), legitimos=("is_phishing", lambda s: int((s == 0).sum())),
         phishing=("is_phishing", lambda s: int((s == 1).sum())))
    .reset_index()
    .sort_values("registros", ascending=False)
)
source_table["porcentaje"] = (source_table["registros"] / len(master) * 100).round(2)
display(source_table)

ax = source_table.sort_values("registros").plot.barh(
    x="source_dataset", y=["legitimos", "phishing"], stacked=True,
    figsize=(10, 5), color=["#16a34a", "#dc2626"]
)
ax.set_title("Clases por fuente")
ax.set_xlabel("Registros")
ax.set_ylabel("")
plt.tight_layout()
plt.show()
"""),
        markdown("""
## 5. Clase binaria y estado de confianza

La distribución global parece utilizable, pero 55.482 filas son provisionales. Para experimentos defendibles se
debe partir de la vista binaria verificada, no del maestro completo.
"""),
        code("""
fig, axes = plt.subplots(1, 2, figsize=(11, 4))
master["is_phishing"].map({0: "Legítimo", 1: "Phishing"}).value_counts().plot.bar(
    ax=axes[0], color=["#dc2626", "#16a34a"], rot=0, title="Clase binaria: maestro"
)
master["label_status"].value_counts().plot.bar(
    ax=axes[1], color=["#f59e0b", "#2563eb"], rot=0, title="Estado de etiqueta"
)
for axis in axes:
    axis.set_ylabel("Registros")
plt.tight_layout()
plt.show()

display(pd.crosstab(master["label_status"], master["is_phishing"], margins=True))
"""),
        markdown("""
## 6. Modalidades y objetivos

`phishing_type` responde *cómo se ejecuta el ataque*; `attack_objective` conserva el tema u objetivo original.
Por ejemplo, `banking` es un objetivo temático dentro de smishing, no una nueva modalidad.
"""),
        code("""
type_table = master["phishing_type"].value_counts().rename_axis("phishing_type").reset_index(name="registros")
type_table["porcentaje"] = (type_table["registros"] / len(master) * 100).round(2)
display(type_table)

fig, axes = plt.subplots(1, 2, figsize=(12, 4))
type_table.sort_values("registros").plot.barh(
    x="phishing_type", y="registros", ax=axes[0], legend=False, color="#7c3aed",
    title="Modalidad en el maestro"
)
types["phishing_type"].value_counts().plot.bar(
    ax=axes[1], rot=0, color="#0f766e", title="Vista verificada para modalidades"
)
plt.tight_layout()
plt.show()
"""),
        markdown("""
## 7. Canal e idioma

El canal debe usarse como enrutador o variable contextual, no como sustituto del objetivo. El predominio del
inglés exige reportar métricas por idioma y no presentar el resultado global como desempeño equivalente en
español.
"""),
        code("""
fig, axes = plt.subplots(1, 2, figsize=(12, 4))
pd.crosstab(master["channel"], master["is_phishing"]).rename(columns={0: "Legítimo", 1: "Phishing"}).plot.bar(
    ax=axes[0], stacked=True, rot=0, color=["#16a34a", "#dc2626"], title="Canal y clase"
)
master["language"].value_counts().plot.bar(
    ax=axes[1], rot=0, color="#2563eb", title="Idioma"
)
plt.tight_layout()
plt.show()

display(pd.crosstab([master["channel"], master["language"]], master["is_phishing"], margins=True))
"""),
        markdown("""
## 8. Cobertura de campos opcionales

Los CSV usan cadenas vacías en campos opcionales para conservar un esquema uniforme. Por eso se analiza
**ausencia efectiva** además de nulos de pandas. La ausencia de asunto en SMS es esperada; no debe imputarse con
texto inventado.
"""),
        code("""
optional = ["message", "subject", "sender", "recipient", "url", "phone", "date", "attack_objective", "quality_flags"]
coverage = pd.DataFrame({
    "variable": optional,
    "presentes": [int(master[column].fillna("").astype(str).str.strip().ne("").sum()) for column in optional],
})
coverage["ausentes"] = len(master) - coverage["presentes"]
coverage["cobertura_pct"] = (coverage["presentes"] / len(master) * 100).round(2)
display(coverage)

coverage.sort_values("cobertura_pct").plot.barh(
    x="variable", y="cobertura_pct", figsize=(9, 5), legend=False, color="#0891b2",
    title="Cobertura efectiva de variables opcionales"
)
plt.xlabel("Porcentaje con valor")
plt.tight_layout()
plt.show()
"""),
        markdown("""
## 9. Duplicados, similitud y partición futura

- `exact_group_id` agrupa contenido idéntico tras normalizar mayúsculas y espacios.
- `related_group_id` también enmascara URLs, correos, teléfonos y números para reunir variantes cercanas.
- Ninguno debe ser feature; ambos deben controlar la partición.

No se eliminan automáticamente mensajes repetidos porque pueden representar campañas reales. Sí deben permanecer
en el mismo grupo de train, validación o test.
"""),
        code("""
duplicates = pd.read_csv(REPORTS / "exact_duplicate_groups.csv")
similar = pd.read_csv(REPORTS / "similar_message_candidates.csv")
conflicts = pd.read_csv(REPORTS / "label_conflicts.csv")

duplicate_summary = pd.DataFrame([
    {"control": "Grupos exactos", "grupos": len(duplicates), "filas_involucradas": int(duplicates["group_size"].sum())},
    {"control": "Candidatos similares", "grupos": len(similar), "filas_involucradas": int(similar["group_size"].sum())},
    {"control": "Conflictos binarios", "grupos": len(conflicts), "filas_involucradas": int(conflicts["group_size"].sum()) if len(conflicts) else 0},
])
display(duplicate_summary)
display(duplicates.sort_values("group_size", ascending=False).head(10))
"""),
        markdown("""
## 10. Variables recomendadas y fuga de información

### Primera línea de features

- Texto: `subject`, `message`.
- Estructurales: `message_length`, `url_count`, `special_char_count`, `urgency_term_count`,
  `credential_term_count`.
- Contexto sujeto a ablación: `channel`, `language`.
- Remitente/URL/teléfono: sólo después de extraer rasgos generales; no memorizar valores concretos.

### Excluir de la matriz predictora

`id`, `original_id`, `source_dataset`, `source_file`, `original_label`, `label_status`, `license`, `date`,
`exact_group_id`, `related_group_id` y `quality_flags`.
"""),
        code("""
recommended = [
    "subject", "message", "message_length", "url_count", "special_char_count",
    "urgency_term_count", "credential_term_count", "channel", "language",
]
blocked = [
    "id", "original_id", "source_dataset", "source_file", "original_label", "label_status",
    "license", "date", "exact_group_id", "related_group_id", "quality_flags",
]
display(pd.DataFrame({
    "grupo": ["Feature inicial", "No usar como feature"],
    "variables": [", ".join(recommended), ", ".join(blocked)],
}))
"""),
        markdown("""
## 11. Ejemplos protegidos

La siguiente vista sirve para inspección cualitativa sin mostrar direcciones, URLs o teléfonos completos. Los
mensajes originales permanecen intactos en el CSV maestro.
"""),
        code(r"""
def protect(text):
    value = str(text or "")
    value = re.sub(r"[\w.+-]+@[\w.-]+", "<EMAIL>", value)
    value = re.sub(r"(?i)\b(?:https?://|www\.)\S+", "<URL>", value)
    value = re.sub(r"(?<!\w)(?:\+?\d[\d ()-]{6,}\d)(?!\w)", "<PHONE>", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value[:240] + ("…" if len(value) > 240 else "")

sample_indices = [
    group.sample(1, random_state=42).index[0]
    for _, group in master.groupby(["source_dataset", "is_phishing"])
]
sample = master.loc[sample_indices].copy()
sample["subject_preview"] = sample["subject"].map(protect)
sample["message_preview"] = sample["message"].map(protect)
display(sample[["source_dataset", "is_phishing", "phishing_type", "language", "subject_preview", "message_preview"]])
"""),
        markdown("""
## 12. Flujo recomendado antes de entrenar

1. Confirmar las licencias y criterios pendientes; después regenerar el pipeline.
2. Resolver los grupos de conflicto si aparecen y examinar las campañas similares más grandes.
3. Elegir el archivo según la tarea: binario o modalidades, nunca el maestro completo por comodidad.
4. Crear particiones por `related_group_id`, preservando proporciones de clase y fuente.
5. Reservar una fuente completa como evaluación externa cuando el volumen lo permita.
6. Ajustar todo el preprocesamiento únicamente con train.
7. Reportar métricas globales y también por fuente, canal e idioma.

### Conclusión

El dataset ya tiene un esquema coherente y trazabilidad completa, pero aún no debe considerarse una única
población homogénea. La mayor amenaza metodológica es que el modelo aprenda la fuente o las plantillas. La
separación de productos, el estado de etiqueta y los grupos de similitud existen precisamente para controlar
ese riesgo.
"""),
    ]
    return notebook


def main() -> None:
    notebook = build_notebook()
    client = NotebookClient(
        notebook,
        timeout=600,
        kernel_name="python3",
        resources={"metadata": {"path": str(ROOT)}},
    )
    client.execute()
    nbf.write(notebook, OUTPUT)
    print(f"Cuaderno creado y ejecutado: {OUTPUT}")


if __name__ == "__main__":
    main()
