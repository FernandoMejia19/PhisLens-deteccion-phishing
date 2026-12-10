from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import joblib
import nbformat
import pandas as pd
from nbclient import NotebookClient


ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = ROOT.parents[2]
REPORTS = ROOT / "reportes"
METRICS = ROOT / "metricas"
ARTIFACTS = ROOT / "modelos"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_selected_importance() -> None:
    sys.path.insert(0, str(ROOT))
    model = joblib.load(ARTIFACTS / "candidate_for_external_validation.joblib")
    names = model.named_steps["features"].get_feature_names_out()
    names = names[model.named_steps["selector"].get_support()]
    importance = model.named_steps["classifier"].feature_importances_
    output = pd.DataFrame({"feature": names, "importance": importance})
    output["feature_family"] = output["feature"].str.split("__").str[0]
    output.sort_values("importance", ascending=False).head(500).to_csv(
        METRICS / "selected_candidate_feature_importance.csv", index=False, encoding="utf-8"
    )


def build_notebook() -> Path:
    notebook = nbformat.v4.new_notebook()
    notebook["metadata"]["kernelspec"] = {
        "display_name": "Python 3",
        "language": "python",
        "name": "python3",
    }
    notebook["metadata"]["language_info"] = {"name": "python", "version": sys.version.split()[0]}
    cells = [
        nbformat.v4.new_markdown_cell(
            "# Generalización y robustez del detector binario\n\n"
            "Este cuaderno presenta resultados ya calculados. No entrena modelos ni usa el test original para selección."
        ),
        nbformat.v4.new_code_cell(
            "from pathlib import Path\n"
            "import json\n"
            "import pandas as pd\n"
            "from IPython.display import display, Markdown\n\n"
            "ROOT = Path.cwd()\n"
            "METRICS = ROOT / 'metricas'\n"
            "REPORTS = ROOT / 'reportes'\n"
            "summary = json.loads((REPORTS / 'experiment_summary.json').read_text(encoding='utf-8'))\n"
            "summary"
        ),
        nbformat.v4.new_markdown_cell(
            "## Protocolo\n\n"
            "A usa fuentes completas del maestro como holdout con configuración fija y puede incluir miembros de los "
            "splits históricos. B y C ajustan con train original, evalúan con validation y no cargan el test. "
            "Las métricas A no intervienen en la selección."
        ),
        nbformat.v4.new_code_cell(
            "config = json.loads((ROOT / 'configuraciones' / 'experiment_config.json').read_text(encoding='utf-8'))\n"
            "display(config)"
        ),
        nbformat.v4.new_markdown_cell("## Experimento A: fuente completamente fuera"),
        nbformat.v4.new_code_cell(
            "a = pd.read_csv(METRICS / 'experiment_a_metrics.csv')\n"
            "display(a[['experiment','held_source','training_records','evaluation_records','precision_phishing',"
            "'recall_phishing','f1_phishing','average_precision','false_positives','false_negatives']])"
        ),
        nbformat.v4.new_markdown_cell(
            "El descenso en ambos holdouts confirma que el rendimiento dentro de las fuentes conocidas no se "
            "transfiere de forma suficiente a una fuente completamente ausente del ajuste."
        ),
        nbformat.v4.new_code_cell(
            "dist = pd.read_csv(METRICS / 'experiment_a_distributions.csv')\n"
            "display(dist.pivot_table(index=['experiment','role','dimension'], columns='value', values='records', fill_value=0))"
        ),
        nbformat.v4.new_markdown_cell("## Experimento B: representación de mensajes extensos"),
        nbformat.v4.new_code_cell(
            "b = pd.read_csv(METRICS / 'experiment_b_metrics.csv')\n"
            "display(b[['model','description','precision_phishing','recall_phishing','f1_phishing','average_precision',"
            "'false_positives','false_negatives','fit_seconds']].sort_values('recall_phishing', ascending=False))"
        ),
        nbformat.v4.new_code_cell(
            "b_sub = pd.read_csv(METRICS / 'experiment_b_subgroups.csv')\n"
            "focus = b_sub[b_sub['dimension'].isin(['channel','length_group','channel_length'])]\n"
            "display(focus.pivot_table(index=['dimension','value'], columns='model', values='recall_phishing'))"
        ),
        nbformat.v4.new_markdown_cell(
            "`b3_word_char` mejora recall global, en correo y en correos largos. La segmentación con máximo no "
            "mejora el baseline, por lo que no se asume que dividir el texto sea beneficioso."
        ),
        nbformat.v4.new_markdown_cell("## Experimento C: marcadores de fuente"),
        nbformat.v4.new_code_cell(
            "c = pd.read_csv(METRICS / 'experiment_c_metrics.csv')\n"
            "display(c[['model','marker_mode','deployment_candidate','precision_phishing','recall_phishing',"
            "'f1_phishing','average_precision','false_positives','false_negatives']])"
        ),
        nbformat.v4.new_code_cell(
            "frequency = pd.read_csv(METRICS / 'marker_frequency.csv')\n"
            "display(frequency[frequency['prevalence'] > 0].sort_values(['marker','source_dataset','is_phishing']))"
        ),
        nbformat.v4.new_code_cell(
            "association = pd.read_csv(METRICS / 'marker_prediction_association.csv')\n"
            "display(association)"
        ),
        nbformat.v4.new_markdown_cell(
            "La normalización reduce 3 falsos negativos, pero añade 3 falsos positivos y reduce Average Precision. "
            "La ablación enmascarada es diagnóstica y no se propone para despliegue."
        ),
        nbformat.v4.new_markdown_cell("## Selección para validación externa"),
        nbformat.v4.new_code_cell(
            "selection = pd.read_csv(METRICS / 'candidate_selection.csv')\n"
            "display(selection)"
        ),
        nbformat.v4.new_code_cell(
            "selected = selection.loc[selection['selected_for_external_validation']].iloc[0]\n"
            "display(Markdown(f\"**Candidato:** `{selected['model']}`. Es candidato para validación externa, no reemplazo del modelo original.\"))"
        ),
        nbformat.v4.new_markdown_cell(
            "## Conclusión\n\n"
            "La representación de palabras y caracteres es la única alternativa que mejora claramente la detección "
            "de correos largos en validation. Los holdouts por fuente siguen mostrando una brecha de generalización "
            "grave. El siguiente paso es una validación externa y temporal; el test original permanece reservado."
        ),
    ]
    notebook["cells"] = cells
    target = REPORTS / "04_generalizacion_robustez.ipynb"
    nbformat.write(notebook, target)
    executed = NotebookClient(notebook, timeout=180, kernel_name="python3", resources={"metadata": {"path": str(ROOT)}}).execute()
    nbformat.write(executed, target)
    return target


def write_manifest() -> None:
    manifest_path = REPORTS / "manifest_outputs.csv"
    rows = []
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file() or path == manifest_path or "__pycache__" in path.parts:
            continue
        rows.append({
            "file": path.relative_to(ROOT).as_posix(),
            "bytes": path.stat().st_size,
            "sha256": sha256(path),
        })
    pd.DataFrame(rows).to_csv(manifest_path, index=False, encoding="utf-8")


def main() -> None:
    write_selected_importance()
    build_notebook()
    write_manifest()


if __name__ == "__main__":
    main()

