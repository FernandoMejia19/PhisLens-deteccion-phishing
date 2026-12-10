from __future__ import annotations

from pathlib import Path

import nbformat as nbf
from nbclient import NotebookClient


ROOT = Path(__file__).resolve().parent
REPORTS = ROOT / "reports"
OUTPUT = REPORTS / "03_resultados_modelos.ipynb"


def md(text: str):
    return nbf.v4.new_markdown_cell(text.strip())


def code(text: str):
    return nbf.v4.new_code_cell(text.strip())


def build():
    notebook = nbf.v4.new_notebook()
    notebook.metadata["kernelspec"] = {"display_name": ".venv (Python 3)", "language": "python", "name": "python3"}
    notebook.metadata["language_info"] = {"name": "python", "version": "3"}
    notebook.cells = [
        md("""
# Preparación experimental y primeros modelos de PhisLens

Este cuaderno registra las particiones, configuraciones, resultados, errores y decisiones de los primeros
modelos en español. Todos los resultados provienen de artefactos reproducibles; no se inventan métricas ni se
reentrena dentro del cuaderno.

El detector binario es el experimento principal. El clasificador de modalidades se presenta como diagnóstico
limitado porque cada clase coincide con una fuente y un canal diferentes.
"""),
        code("""
from pathlib import Path
import json
import matplotlib.pyplot as plt
import pandas as pd
from IPython.display import display, Image

plt.style.use("seaborn-v0_8-whitegrid")
pd.set_option("display.max_columns", 50)
pd.set_option("display.max_colwidth", 160)

HERE = Path.cwd()
if not (HERE / "reports" / "experiment_summary.json").exists():
    HERE = HERE / "notebooks" / "modelado-experimental"

REPORTS = HERE / "reports"
METRICS = REPORTS / "metrics"
ERRORS = REPORTS / "error_analysis"
SPLITS = HERE / "splits"
ARTIFACTS = HERE / "artifacts"

summary = json.loads((REPORTS / "experiment_summary.json").read_text(encoding="utf-8"))
split_manifests = json.loads((REPORTS / "split_manifests.json").read_text(encoding="utf-8"))
configurations = json.loads((REPORTS / "experiment_configurations.json").read_text(encoding="utf-8"))

print("Semilla:", configurations["seed"])
print("Candidatos por tarea:", len(configurations["candidates"]))
"""),
        md("""
## 1. Particiones sin fuga de grupos

La asignación usa 20 pliegues estratificados por objetivo, fuente y canal, agrupados por `related_group_id`.
Se destinan 14 pliegues a train, tres a validación y tres a test. Fuente y canal sólo ayudan a repartir; no son
features.
"""),
        code("""
split_rows = []
for task, manifest in split_manifests.items():
    for split, records in manifest["split_records"].items():
        split_rows.append({
            "tarea": task,
            "partición": split,
            "registros": records,
            "grupos": manifest["group_distribution"][split],
            "porcentaje": round(records / manifest["records"] * 100, 2),
        })
display(pd.DataFrame(split_rows))
display(pd.DataFrame({task: data["group_overlap"] for task, data in split_manifests.items()}))
"""),
        md("""
## 2. Configuraciones evaluadas

Se comparan regresión logística, Multinomial Naive Bayes, Linear SVM y Random Forest. Hay unigramas,
unigramas+bigramas, tres límites de vocabulario, variantes balanceadas y dos ablaciones de texto sin variables
estructurales. No se eliminan stopwords ni acentos.
"""),
        code("""
candidate_table = pd.DataFrame(configurations["candidates"])
display(candidate_table)
display(pd.DataFrame(configurations["text_configs"]).T)
"""),
        md("""
## 3. Comparación del detector binario en validación

La selección se realiza por PR-AUC; macro-F1 y recall de phishing actúan como desempate. Accuracy no decide por
sí sola.
"""),
        code("""
binary_val = pd.read_csv(METRICS / "binary_validation_metrics.csv")
display(binary_val.style.format({
    "pr_auc": "{:.4f}", "macro_f1": "{:.4f}", "positive_precision": "{:.4f}",
    "positive_recall": "{:.4f}", "fit_seconds": "{:.2f}",
}))

plot = binary_val.sort_values("pr_auc")
fig, axes = plt.subplots(1, 2, figsize=(13, 6))
axes[0].barh(plot["candidate"], plot["pr_auc"], color="#2563eb")
axes[0].set_title("PR-AUC de validación")
axes[0].set_xlim(0.80, 1.002)
axes[1].barh(plot["candidate"], plot["macro_f1"], color="#0f766e")
axes[1].set_title("Macro-F1 de validación")
axes[1].set_xlim(0.75, 1.002)
plt.tight_layout()
plt.show()
"""),
        md("""
## 4. Ablación de variables estructurales

Las comparaciones emparejadas permiten evaluar las cinco variables estructurales sin confundir el efecto con un
algoritmo distinto. En estos datos suelen mejorar macro-F1 y recall, aunque texto solo conserva PR-AUC alta.
"""),
        code("""
ablation_names = [
    "logreg_uni_balanced", "logreg_uni_balanced_text_only",
    "svm_uni_balanced", "svm_uni_balanced_text_only",
]
display(binary_val.loc[binary_val["candidate"].isin(ablation_names), [
    "candidate", "include_structural", "pr_auc", "macro_f1", "positive_precision", "positive_recall"
]].sort_values("candidate"))
"""),
        md("""
## 5. Resultado final del detector binario

El ganador de validación se reajusta con train+validation y se evalúa una sola vez en test. El pipeline completo
incluye TF-IDF, variables estructurales, selección chi-cuadrado y Random Forest, por lo que inferencia y
preprocesamiento quedan persistidos juntos.
"""),
        code("""
binary_test = pd.read_csv(METRICS / "binary_test_metrics.csv")
binary_classes = pd.read_csv(METRICS / "binary_test_class_metrics.csv")
binary_confusion = pd.read_csv(METRICS / "binary_test_confusion.csv", index_col=0)
display(binary_test)
display(binary_classes)
display(binary_confusion)

binary_confusion.plot(kind="bar", figsize=(8, 4), rot=0, color=["#16a34a", "#dc2626"])
plt.title("Matriz de confusión binaria en test")
plt.ylabel("Registros")
plt.tight_layout()
plt.show()
"""),
        md("""
## 6. Rendimiento por fuente y canal

La diferencia entre fuentes es más informativa que la métrica global. IMC25 es casi perfecto, mientras SpaPhish
es el dominio más difícil. Esto sugiere que la evaluación global todavía está influida por procedencia y estilo.
"""),
        code("""
binary_source = pd.read_csv(ERRORS / "binary_metrics_by_source.csv")
binary_channel = pd.read_csv(ERRORS / "binary_metrics_by_channel.csv")
display(binary_source)
display(binary_channel)

binary_source.plot.bar(
    x="source_dataset", y=["accuracy", "positive_recall", "positive_f1"],
    figsize=(10, 4), rot=20, ylim=(0.75, 1.01), title="Detector binario por fuente"
)
plt.tight_layout()
plt.show()
"""),
        md("""
## 7. Análisis de errores binarios

Los ejemplos mostrados ya están enmascarados y truncados. Las etiquetas no se modifican para mejorar métricas.
"""),
        code("""
predictions = pd.read_csv(ERRORS / "binary_test_predictions.csv")
errors = predictions.loc[predictions["error_type"].ne("correct")].copy()
display(errors["error_type"].value_counts().rename("registros").to_frame())
display(pd.crosstab(errors["error_type"], errors["source_dataset"], margins=True))
display(predictions.groupby("error_type")[[
    "message_length", "url_count", "special_char_count", "positive_score"
]].mean().round(3))
"""),
        code("""
false_positives = errors.loc[errors["error_type"].eq("false_positive")].sort_values("positive_score", ascending=False)
false_negatives = errors.loc[errors["error_type"].eq("false_negative")].sort_values("positive_score")
print("Falsos positivos con mayor confianza:")
display(false_positives[["source_dataset", "channel", "positive_score", "message_length", "url_count", "text_preview"]].head(8))
print("Falsos negativos con mayor confianza equivocada:")
display(false_negatives[["source_dataset", "channel", "positive_score", "message_length", "url_count", "text_preview"]].head(8))
"""),
        md("""
### Patrón principal de error

Los falsos negativos se concentran en correo, son bastante más largos y contienen más URLs y caracteres
especiales que el promedio. El modelo parece resolver bien SMS/IMC25, pero confunde campañas de correo largas o
con formato cercano a comunicaciones legítimas. Los falsos positivos son pocos y también se concentran en
correo.
"""),
        md("""
## 8. Clasificación de modalidades

Se repite el mismo protocolo, pero el resultado debe interpretarse como separación entre dos datasets, no como
una taxonomía general. `smishing` = IMC25/SMS y `spear_phishing` = SpearPhishMX/correo.
"""),
        code("""
types_val = pd.read_csv(METRICS / "types_validation_metrics.csv")
types_test = pd.read_csv(METRICS / "types_test_metrics.csv")
types_confusion = pd.read_csv(METRICS / "types_test_confusion.csv", index_col=0)
display(types_val.style.format({"pr_auc": "{:.4f}", "macro_f1": "{:.4f}", "positive_recall": "{:.4f}"}))
display(types_test)
display(types_confusion)
"""),
        md("""
La perfección en modalidades no se acepta como evidencia de generalización. Incluso los modelos de texto solo
se aproximan a 1,00 porque longitud, vocabulario, formato y estilo difieren entre las dos fuentes. Se necesitan
varias fuentes de smishing y spear phishing, idealmente con ambos canales o un diseño que desacople modalidad de
procedencia.
"""),
        md("""
## 9. Artefactos y reproducción

Los modelos guardados son pipelines Joblib completos. Sus archivos JSON registran hash, versión de scikit-learn,
columnas de entrada, número de features y métricas. La semilla es 42.
"""),
        code("""
artifact_rows = []
for task in ("binary", "types"):
    metadata = json.loads((ARTIFACTS / f"{task}_best_pipeline.json").read_text(encoding="utf-8"))
    artifact_rows.append({
        "tarea": task,
        "modelo": metadata["selected_candidate"],
        "features": metadata["feature_count_model"],
        "tamaño_MB": round(metadata["artifact_bytes"] / 1024**2, 3),
        "sha256": metadata["artifact_sha256"],
        "sklearn": metadata["sklearn_version"],
    })
display(pd.DataFrame(artifact_rows))
"""),
        md("""
## 10. Decisión experimental

- **Detector binario:** Random Forest con bigramas, class weight balanceado y 2.000 features seleccionadas es el
  mejor candidato de esta ronda. Debe compararse más adelante con validación externa y calibración.
- **Modalidades:** Linear SVM se conserva como artefacto diagnóstico, no como modelo generalizable.
- **Siguiente paso:** evaluación externa por fuente, curvas precision-recall, calibración de probabilidades del
  detector binario y ampliación de fuentes por modalidad.

No se aplicó SMOTE ni se usó test para seleccionar configuraciones.
"""),
    ]
    return notebook


def main():
    REPORTS.mkdir(parents=True, exist_ok=True)
    notebook = build()
    NotebookClient(
        notebook, timeout=600, kernel_name="python3",
        resources={"metadata": {"path": str(ROOT)}},
    ).execute()
    nbf.write(notebook, OUTPUT)
    print(f"Cuaderno creado y ejecutado: {OUTPUT}")


if __name__ == "__main__":
    main()
