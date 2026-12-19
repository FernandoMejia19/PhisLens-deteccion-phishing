"""Evaluate frozen B3 and RF-012 on the same independently verified external corpus."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix

from validation_lib.audit import audit_external_corpus
from validation_lib.evaluator import calculate_metrics, evaluate_external
from validation_lib.preprocessing import MODEL_INPUT_COLUMNS, prepare_model_frame
from validation_lib.schema import validate_external_corpus

PROJECT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT))
from experiments.random_forest.data import read_json, sha256  # noqa: E402
from experiments.random_forest.original import legacy_namespace  # noqa: E402

CAMPAIGN = PROJECT / 'experiments/random_forest/extended_campaigns/20261219T134600Z-0df05465'
MODEL = CAMPAIGN / 'RF-012/features_005/pipeline.joblib'
DEFAULT_OUTPUT = Path(__file__).resolve().parent / 'resultados-pareados'


def evaluate_pair(frame: pd.DataFrame, output: Path, evidence_root: Path,
                  min_per_class: int = 50, min_sources: int = 2) -> dict:
    output = output.resolve()
    permitted = DEFAULT_OUTPUT.resolve()
    if output.is_relative_to(PROJECT) and not output.is_relative_to(permitted):
        raise ValueError('Dentro del repositorio, use resultados-pareados/ (excluido de Git)')
    if evidence_root is None:
        raise ValueError('Se requiere --evidence-root para comprobar capturas')
    if min_per_class < 1 or min_sources < 1:
        raise ValueError('Mínimos inválidos')
    output.mkdir(parents=True, exist_ok=True)
    audit = audit_external_corpus(frame, output/'auditoria', evidence_root=evidence_root)
    result = {'status': 'pending', 'external_validation_completed': False,
              'audit_status': audit['status'], 'models_loaded': False}
    if audit['status'] != 'passed':
        result['reason'] = ('No hay corpus externo verificado' if audit['status'] == 'pending'
                            else 'La auditoría de esquema, integridad o independencia no pasó')
        (output/'STATUS.json').write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding='utf-8')
        return result
    validation = validate_external_corpus(frame, require_both_classes=True)
    if not validation.valid:
        result.update(status='blocked', reason='Faltan clases verificadas o hay errores de esquema')
        (output/'STATUS.json').write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding='utf-8')
        return result
    eligible = validation.normalized.loc[validation.normalized.evaluation_eligible].copy()
    labels = eligible.verified_label.astype(int)
    counts = labels.value_counts()
    source_count = eligible.source_name.nunique()
    if any(int(counts.get(cls, 0)) < min_per_class for cls in (0, 1)) or source_count < min_sources:
        result.update(status='insufficient', reason='No se alcanza el mínimo predefinido de clases y fuentes',
                      verified_class_0=int(counts.get(0, 0)), verified_class_1=int(counts.get(1, 0)),
                      sources=int(source_count), min_per_class=min_per_class, min_sources=min_sources)
        (output/'STATUS.json').write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding='utf-8')
        return result

    experiment = read_json(CAMPAIGN/'RF-012/features_005/experiment.json')
    if sha256(MODEL) != experiment['model_sha256']:
        raise ValueError('Hash RF-012 no coincide con la campaña')
    b3_status = evaluate_external(frame, output/'b3')
    if not b3_status.get('external_validation_completed'):
        raise ValueError('La evaluación B3 no terminó; revisar b3/STATUS.json')
    b3 = pd.read_csv(output/'b3/predicciones.csv')
    if list(b3.record_id.astype(str)) != list(eligible.record_id.astype(str)):
        raise ValueError('El orden de B3 difiere del corpus elegible')
    model_frame = prepare_model_frame(eligible)
    if list(model_frame.columns) != MODEL_INPUT_COLUMNS:
        raise ValueError('Contrato de características distinto')
    with legacy_namespace():
        model = joblib.load(MODEL)
    scores = model.predict_proba(model_frame)[:, 1]
    predictions = (scores >= .5).astype(int)
    if list(model.classes_) != [0, 1]:
        raise ValueError('Clases del modelo distintas de [0,1]')
    true = labels.to_numpy(dtype=int)
    if not np.array_equal(true, b3.y_true.to_numpy(dtype=int)):
        raise ValueError('Etiquetas de B3 y RF-012 no alineadas')
    pair = eligible[['record_id','channel','source_name','capture_type','provenance_type']].copy()
    pair['y_true'] = true
    pair['b3_score'] = b3.positive_score.to_numpy(dtype=float)
    pair['rf012_score'] = scores
    pair['b3_pred'] = b3.y_pred.to_numpy(dtype=int)
    pair['rf012_pred'] = predictions
    pair['b3_error'] = pair.b3_pred.ne(pair.y_true)
    pair['rf012_error'] = pair.rf012_pred.ne(pair.y_true)
    pair['change'] = np.select([pair.b3_error & ~pair.rf012_error,
                                ~pair.b3_error & pair.rf012_error,
                                pair.b3_error & pair.rf012_error],
                               ['corrected','introduced','persistent'], default='correct')
    pair.to_csv(output/'predicciones_pareadas.csv', index=False)
    values = {}
    for name, predicted, score in [('B3', pair.b3_pred.to_numpy(dtype=int), pair.b3_score.to_numpy(dtype=float)),
                                    ('RF-012', predictions, scores)]:
        values[name] = calculate_metrics(true, predicted, score)
        matrix = confusion_matrix(true, predicted, labels=[0,1])
        pd.DataFrame(matrix, index=['true_0','true_1'], columns=['pred_0','pred_1']).to_csv(
            output/f'matriz_{name.lower().replace("-", "")}.csv')
    (output/'metricas_pareadas.json').write_text(json.dumps(values, indent=2, ensure_ascii=False), encoding='utf-8')
    corrected = int(pair.change.eq('corrected').sum())
    introduced = int(pair.change.eq('introduced').sum())
    report = ('# Comparación externa pareada\n\n'
              f'Registros verificados: {len(pair)}; fuentes: {source_count}. '
              'Mismos registros y umbral 0,5 para ambos modelos.\n\n'
              '| Modelo | FP | FN | Precision | Recall | F1 |\n| --- | ---: | ---: | ---: | ---: | ---: |\n')
    for name, metric in values.items():
        report += (f'| {name} | {metric["false_positives"]} | {metric["false_negatives"]} | '
                   f'{metric["precision_phishing"]:.4f} | {metric["recall_phishing"]:.4f} | '
                   f'{metric["f1_phishing"]:.4f} |\n')
    report += f'\nRF-012 corrigió {corrected} errores de B3 e introdujo {introduced}. Revisar los CSV por registro.\n'
    (output/'reporte_comparativo.md').write_text(report, encoding='utf-8')
    result.update(status='complete', external_validation_completed=True, models_loaded=True,
                  records=len(pair), corrected=corrected, introduced=introduced,
                  threshold=.5, models_refit=False)
    (output/'STATUS.json').write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding='utf-8')
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument('--evidence-root', type=Path, required=True)
    parser.add_argument('--min-per-class', type=int, default=50)
    parser.add_argument('--min-sources', type=int, default=2)
    args = parser.parse_args()
    frame = pd.read_csv(args.input, dtype=str, keep_default_na=False)
    print(json.dumps(evaluate_pair(frame, args.output, args.evidence_root,
                                   args.min_per_class, args.min_sources), indent=2, ensure_ascii=False))


if __name__ == '__main__': main()
