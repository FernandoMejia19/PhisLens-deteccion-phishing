import json

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd
from sklearn.metrics import (ConfusionMatrixDisplay, PrecisionRecallDisplay, RocCurveDisplay)

from .data import write_json


def table(rows, columns):
    def value(v):
        if isinstance(v, float):
            return f'{v:.6f}'
        return str(v).replace('|', '/').replace('\n', ' ')
    return '\n'.join(['| ' + ' | '.join(columns) + ' |',
                      '| ' + ' | '.join(['---'] * len(columns)) + ' |'] +
                     ['| ' + ' | '.join(value(row.get(k, '')) for k in columns) + ' |' for row in rows])


def figures(y, scores, threshold, folder):
    for name, display, kwargs in [
        ('confusion_matrix', ConfusionMatrixDisplay, {'y_pred': (scores > threshold).astype(int), 'labels': [0, 1]}),
        ('precision_recall_curve', PrecisionRecallDisplay, {'y_score': scores}),
        ('roc_curve', RocCurveDisplay, {'y_score': scores}),
    ]:
        fig, ax = plt.subplots(figsize=(6, 4.5))
        display.from_predictions(y, ax=ax, **kwargs)
        fig.tight_layout()
        fig.savefig(folder / f'{name}.png', dpi=120)
        plt.close(fig)


def individual(row, baseline, history, metadata, error_summary, folder):
    write_json(folder / 'metrics.json', {'train': row['train'], 'validation': row['validation'],
                                       'fit_seconds': row['fit_seconds']})
    write_json(folder / 'experiment.json', row)
    write_json(folder / 'error_summary.json', error_summary)
    results = [{'partition': p, **row[p]} for p in ('train', 'validation')]
    pd.DataFrame(results).to_csv(folder / 'metrics.csv', index=False)
    comparison = []
    for key in ('accuracy', 'precision', 'recall', 'f1', 'ap', 'fp', 'fn', 'fpr', 'fnr'):
        comparison.append({'metric': key, 'value': row['validation'][key],
                           'baseline': baseline['validation'][key],
                           'delta': row['assessment']['delta'][key], 'historical_B3': history.get(key, '')})
    pd.DataFrame(comparison).to_csv(folder / 'comparison.csv', index=False)
    observed = row['assessment']['delta']
    interpretation = (f"Observado en validation: FP {observed['fp']:+}, FN {observed['fn']:+}, "
                      f"precision {observed['precision']:+.6f}, recall {observed['recall']:+.6f}. "
                      f"Brecha F1 train-validation: {row['assessment']['f1_gap']:.6f}.")
    next_step = ('Explorar combinaciones con otras mejoras elegibles y analizar el umbral en validation.'
                 if row['assessment']['eligible'] else
                 'No combinar esta configuración automáticamente; comparar otras intervenciones y sus compromisos.')
    if row['phase'] == 1:
        next_step = 'Modificar por separado profundidad, mínimo de división y tamaño de hoja.'
    if row['phase'] == 6:
        next_step = 'Congelar candidato solo si supera los criterios; evaluar después en test y corpus externo.'
    text = f'''# {row['id']} — Random Forest, fase {row['phase']}

## 1. Identificación

Fecha UTC: {row['created_at']}. Campaña: {row['campaign']}. MLflow run: {row['run_id']}.
Dataset: phishing_master_binary_es.csv, versión {metadata['dataset_version']}.
SHA-256: `{metadata['hashes']['master']}`. Modelo: `{row['model_sha256']}`.
Split: train=5631, validation=1208; test no utilizado. Semilla: 42.

## 2. Objetivo

Reducir falsos positivos manteniendo detección competitiva y la representación original de B3.

## 3. Hipótesis

{row['hypothesis']}

Evidencia disponible antes de ejecutar: ver `prior_evidence.json`.

## 4. Configuración

Cambios respecto a B3: `{json.dumps(row['changes'], ensure_ascii=False)}`.
Umbral: {row['threshold']} (clase positiva si p > umbral; empate en clase 0).
Modelo reutilizado de: {row.get('parent_id') or 'entrenamiento nuevo'}.
Hiperparámetros completos de Random Forest:

```json
{json.dumps(row['rf_params'], ensure_ascii=False, indent=2)}
```

TF-IDF y procesamiento completos: `parameters.json`. Configuración de campaña: `provenance.json`.
Tiempo fit de esta ejecución: {row['fit_seconds']:.4f} s.
En análisis de umbral no se reentrena; tiempo predict corresponde a probabilidades cacheadas del padre.

## 5. Resultados

{table(results, ['partition', 'accuracy', 'precision', 'recall', 'f1', 'ap', 'tn', 'fp', 'fn', 'tp', 'fpr', 'fnr', 'prediction_seconds'])}

## 6. Análisis de errores

```json
{json.dumps(error_summary, ensure_ascii=False, indent=2)}
```

Patrones descriptivos por fuente, canal, longitud y URLs; no constituyen revisión semántica de etiquetas.
CSV sin cuerpos, asuntos ni datos de contacto. Ver `subgroups.csv` y curvas PNG.

## 7. Comparación con B3

{table(comparison, ['metric', 'value', 'baseline', 'delta', 'historical_B3'])}

Baseline: reproducción de esta campaña; columna historical_B3: resultados publicados, no una nueva evaluación.

## 8. Interpretación

{interpretation}
Posible explicación: {row['hypothesis']} La hipótesis no prueba causalidad ni generalización externa.
La validación ya fue utilizada históricamente; una búsqueda adaptativa puede sobreajustarla.

## 9. Decisión

{row['decision']}. Motivos: {', '.join(row['assessment']['reasons']) or 'Cumple los pisos configurados y mejora FP y precision.'}
La menor cantidad de FP no basta si aumentan demasiado los FN.

## 10. Próximo experimento

{next_step}
Ningún artefacto se promueve a producción; continúa pendiente la validación externa.
'''
    (folder / 'report.md').write_text(text, encoding='utf-8')
