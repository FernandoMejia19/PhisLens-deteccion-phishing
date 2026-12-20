import json

import matplotlib.pyplot as plt
import pandas as pd

from .data import write_json
from .report_generator import table
from .search import rank


def compare(rows, folder, decisions, complete):
    folder.mkdir(exist_ok=True)
    eligible = sorted([row for row in rows if row['assessment']['eligible']], key=rank)
    selected = eligible[0] if eligible else None
    flat = []
    for row in rows:
        flat.append({'id': row['id'], 'phase': row['phase'], 'threshold': row['threshold'],
                     **row['validation'], 'fit_seconds': row['fit_seconds'],
                     'parameters': json.dumps(row['rf_params'], sort_keys=True),
                     'changes': json.dumps(row['changes']), 'decision': row['decision'],
                     'reasons': '; '.join(row['assessment']['reasons']),
                     **{'delta_' + k: v for k, v in row['assessment']['delta'].items()},
                     'run_id': row['run_id']})
    pd.DataFrame(flat).to_csv(folder / 'experiments_summary.csv', index=False)
    write_json(folder / 'experiments_summary.json', rows)
    write_json(folder / 'decisions.json', decisions)
    fig, axes = plt.subplots(2, 2, figsize=(13, 8))
    for ax, key in zip(axes.ravel(), ('precision', 'recall', 'f1', 'fp')):
        ax.plot([r['id'] for r in rows], [r['validation'][key] for r in rows], marker='o')
        ax.axhline(rows[0]['validation'][key], color='gray', linestyle='--', label='B3')
        ax.set_title(key)
        ax.tick_params(axis='x', rotation=90, labelsize=6)
        ax.legend()
    fig.tight_layout()
    fig.savefig(folder / 'evolution.png', dpi=130)
    plt.close(fig)
    conclusion = (f"Candidato de desarrollo: {selected['id']}, umbral {selected['threshold']}. "
                  f"FP {selected['validation']['fp']}, FN {selected['validation']['fn']}. "
                  'Cumple pisos de recall/F1, precision y brecha, y minimiza FP entre configuraciones elegibles.'
                  if selected else 'No se encontró una mejora satisfactoria; se conserva B3 como referencia.')
    text = f'''# Comparación de experimentos Random Forest

Estado de exploración: {'completa' if complete else 'parcial: límite de recursos o error; consultar decisiones'}.
{len(rows)} ejecuciones terminadas, {sum(r['parent_id'] is None for r in rows)} modelos entrenados.

{table(flat, ['id', 'phase', 'threshold', 'precision', 'recall', 'f1', 'ap', 'fp', 'fn', 'fpr', 'fnr', 'fit_seconds', 'changes', 'decision'])}

## Decisión y compromisos

{conclusion}

{table(flat, ['id', 'delta_fp', 'delta_fn', 'delta_precision', 'delta_recall', 'delta_f1', 'reasons'])}

## Evolución y justificación

Las primeras intervenciones cambian un parámetro frente a B3 para aislar su efecto.
Cada reporte conserva la evidencia previa; las combinaciones solo usan intervenciones elegibles.
Los umbrales reutilizan probabilidades; bajar FP puede elevar FN y por ello se aplican pisos.
`decisions.json` conserva decisiones de fases y límites; el CSV incluye todos los hiperparámetros.

![Evolución](evolution.png)

## Próximo paso

Congelar un candidato únicamente tras completar la búsqueda, evaluar una vez en test sin reajustes
y validar externamente correos/SMS y OCR. Si no hay mejora satisfactoria, no forzar ganador.
Examinar subgrupos y ampliar evidencia de fuentes independientes. Los resultados de validation
reutilizada no prueban generalización; test histórico tampoco es universalmente inédito.
No reemplazar el modelo de producción.
'''
    (folder / 'comparison_report.md').write_text(text, encoding='utf-8')
    return selected
