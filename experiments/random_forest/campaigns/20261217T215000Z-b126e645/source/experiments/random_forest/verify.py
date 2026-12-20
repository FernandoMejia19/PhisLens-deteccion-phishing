"""Recover every pipeline through MLflow and reproduce saved validation results."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import uuid

import joblib
import numpy as np

from .config import HOME
from .data import audit, read_json, sha256, write_json
from .evaluator import metrics, predict_scores
from .mlflow_logger import Tracker
from .original import inputs, new_model


def resolve_campaign(value):
    if value != 'latest':
        return Path(value).resolve()
    candidates = sorted((HOME / 'campaigns').glob('*/status.json'),
                        key=lambda p: p.parent.name, reverse=True)
    if not candidates:
        raise ValueError('No hay campañas.')
    return candidates[0].parent


def verify(campaign, refit=False):
    frames, current = audit()
    provenance = read_json(campaign / 'provenance.json')
    if current['hashes'] != provenance['hashes']:
        raise ValueError('Las entradas difieren de la campaña.')
    rows = read_json(campaign / 'comparisons/experiments_summary.json')
    tracker = Tracker(read_json(campaign / 'config.json')['tracking_uri'])
    x = inputs(frames['validation'])
    recovered = []
    with tempfile.TemporaryDirectory() as tmp:
        for row in rows:
            recorded = tracker.client.get_run(row['run_id'])
            if recorded.info.status != 'FINISHED':
                raise ValueError(f"Run incompleto: {row['id']}")
            dest = Path(tmp) / row['id']
            dest.mkdir()
            downloaded = Path(tracker.client.download_artifacts(row['run_id'], 'pipeline.joblib', str(dest)))
            if sha256(downloaded) != row['model_sha256']:
                raise ValueError('Hash incorrecto al recuperar modelo de MLflow.')
            model = joblib.load(downloaded)
            scores, seconds = predict_scores(model, x)
            with np.load(campaign / 'reports' / row['id'] / 'probabilities.npz') as stored:
                np.testing.assert_allclose(scores, stored['validation'], atol=1e-12, rtol=0)
            actual = metrics(frames['validation'].is_phishing, scores, row['threshold'], seconds)
            for key, value in actual.items():
                if key != 'prediction_seconds':
                    np.testing.assert_allclose(value, row['validation'][key], atol=1e-12, rtol=0)
                    np.testing.assert_allclose(value, recorded.data.metrics['validation_' + key], atol=1e-12, rtol=0)
            if float(recorded.data.params['threshold']) != row['threshold']:
                raise ValueError('Umbral de MLflow inconsistente.')
            names = {a.path for a in tracker.client.list_artifacts(row['run_id'])}
            required = {'pipeline.joblib', 'classifier.joblib', 'report.md', 'metrics.json',
                        'parameters.json', 'confusion_matrix.png', 'precision_recall_curve.png',
                        'roc_curve.png', 'false_positives.csv', 'false_negatives.csv', 'comparisons'}
            if not required <= names:
                raise ValueError(f'Artefactos faltantes: {required - names}')
            recovered.append(row['id'])
    if refit:
        baseline = rows[0]
        model = new_model({}, baseline['rf_params']['n_jobs'])
        model.fit(inputs(frames['train']), frames['train'].is_phishing)
        scores, _ = predict_scores(model, x)
        with np.load(campaign / 'reports' / baseline['id'] / 'probabilities.npz') as stored:
            np.testing.assert_allclose(scores, stored['validation'], atol=1e-12, rtol=0)
    result = {'verified_runs': recovered, 'refit_baseline_reproduced': refit,
              'test_loaded': False, 'protected_hashes_match': True,
              'created_at': datetime.now(timezone.utc).isoformat()}
    destination = campaign / f'verification-{uuid.uuid4().hex[:8]}.json'
    write_json(destination, result)
    print(destination)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--campaign', default='latest')
    parser.add_argument('--refit-baseline', action='store_true')
    args = parser.parse_args()
    verify(resolve_campaign(args.campaign), args.refit_baseline)
