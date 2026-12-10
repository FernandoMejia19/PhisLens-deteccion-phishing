from __future__ import annotations

import hashlib
from pathlib import Path

import nbformat
import pandas as pd
from nbclient import NotebookClient


ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = ROOT.parents[2]
TARGET = ROOT / "reportes" / "05_preparacion_validacion_externa.ipynb"
MANIFEST = ROOT / "reportes" / "manifest_sha256.csv"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_notebook() -> None:
    notebook = nbformat.v4.new_notebook()
    notebook["metadata"]["kernelspec"] = {
        "display_name": "Python 3", "language": "python", "name": "python3"
    }
    notebook["metadata"]["language_info"] = {"name": "python", "version": "3"}
    notebook["cells"] = [
        nbformat.v4.new_markdown_cell(
            "# Preparación de validación externa de B3\n\n"
            "Este cuaderno documenta el candidato congelado, su contrato de inferencia y el estado de la "
            "infraestructura. No entrena modelos ni calcula métricas si el corpus externo está vacío."
        ),
        nbformat.v4.new_code_cell(
            "from pathlib import Path\n"
            "import json\n"
            "import pandas as pd\n\n"
            "ROOT = Path.cwd().resolve().parent\n"
            "lock = json.loads((ROOT / 'candidate' / 'candidate_lock.json').read_text(encoding='utf-8'))\n"
            "status = json.loads((ROOT / 'resultados' / 'STATUS.json').read_text(encoding='utf-8'))\n"
            "{'candidato': lock['candidate_name'], 'sha256': lock['artifact_sha256'], 'estado': status['status']}"
        ),
        nbformat.v4.new_markdown_cell("## Artefacto y entorno congelados"),
        nbformat.v4.new_code_cell(
            "pd.DataFrame({\n"
            "    'campo': ['artefacto', 'SHA-256', 'clase positiva', 'umbral', 'registros de entrenamiento'],\n"
            "    'valor': [lock['artifact_relative_path'], lock['artifact_sha256'], lock['positive_class'], "
            "lock['decision_threshold'], lock['training_records']]\n"
            "})"
        ),
        nbformat.v4.new_code_cell("pd.Series(lock['runtime_versions'], name='version').to_frame()"),
        nbformat.v4.new_markdown_cell("## Contrato de entrada y transformaciones"),
        nbformat.v4.new_code_cell(
            "pd.DataFrame({\n"
            "    'entrada_modelo': lock['model_input_columns'],\n"
            "    'uso': ['texto', 'texto', 'texto combinado', 'estructural', 'estructural', 'estructural', 'estructural', 'estructural']\n"
            "})"
        ),
        nbformat.v4.new_code_cell(
            "{\n"
            " 'construccion_model_text': lock['model_text_construction'],\n"
            " 'tfidf_palabras': lock['word_tfidf'],\n"
            " 'tfidf_caracteres': lock['char_tfidf'],\n"
            " 'selector': lock['selector'],\n"
            " 'clasificador': lock['classifier'],\n"
            "}"
        ),
        nbformat.v4.new_markdown_cell(
            "Los metadatos se conservan para trazabilidad y métricas por subgrupo, pero no se entregan al modelo."
        ),
        nbformat.v4.new_code_cell("pd.Series(lock['metadata_excluded_from_features'], name='metadata_excluida').to_frame()"),
        nbformat.v4.new_markdown_cell("## Compatibilidad entrenamiento–inferencia"),
        nbformat.v4.new_code_cell(
            "checks = pd.read_csv(ROOT / 'candidate' / 'compatibility_checks.csv')\n"
            "checks"
        ),
        nbformat.v4.new_code_cell(
            "assert checks['status'].eq('PASS').all(), 'Hay comprobaciones de compatibilidad fallidas'\n"
            "checks['status'].value_counts().rename_axis('estado').to_frame('comprobaciones')"
        ),
        nbformat.v4.new_markdown_cell("## Estado del corpus y salidas"),
        nbformat.v4.new_code_cell(
            "template = pd.read_csv(ROOT / 'esquema' / 'corpus_external_template.csv')\n"
            "metrics = pd.read_csv(ROOT / 'resultados' / 'metricas.csv')\n"
            "{'registros_externos': len(template), 'metricas_calculadas': len(metrics), "
            "'validacion_completada': status['external_validation_completed'], 'motivo': status['reason']}"
        ),
        nbformat.v4.new_code_cell(
            "assert template.empty\n"
            "assert metrics.empty\n"
            "assert status['external_validation_completed'] is False\n"
            "'Validación externa pendiente: no se inventaron registros ni resultados.'"
        ),
        nbformat.v4.new_markdown_cell(
            "## Próximo paso\n\n"
            "Incorporar un corpus realmente independiente con etiquetas verificadas, ejecutar `evaluate_external.py` "
            "sin cambiar el umbral 0,5 y revisar la auditoría de duplicados antes de interpretar métricas."
        ),
    ]
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    nbformat.write(notebook, TARGET)
    executed = NotebookClient(notebook, timeout=300, kernel_name="python3").execute(cwd=str(TARGET.parent))
    nbformat.write(executed, TARGET)


def build_manifest() -> None:
    files = [
        path for path in ROOT.rglob("*")
        if path.is_file()
        and path != MANIFEST
        and "__pycache__" not in path.parts
        and path.suffix != ".pyc"
    ]
    candidate = ROOT.parent / "robustez-generalizacion" / "modelos" / "candidate_for_external_validation.joblib"
    files.append(candidate)
    rows = []
    for path in sorted(files, key=lambda item: item.as_posix()):
        rows.append({
            "path": path.relative_to(PROJECT_ROOT).as_posix(),
            "bytes": path.stat().st_size,
            "sha256": sha256(path),
        })
    pd.DataFrame(rows).to_csv(MANIFEST, index=False, encoding="utf-8")


if __name__ == "__main__":
    build_notebook()
    build_manifest()
