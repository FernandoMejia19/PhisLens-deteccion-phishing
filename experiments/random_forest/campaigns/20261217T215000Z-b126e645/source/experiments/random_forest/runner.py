"""Bounded, sequential experiments; test evaluation is a separate command."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import shutil
import time
import traceback
import uuid

import joblib
import numpy as np

from .comparison import compare
from .config import Config, HOME, ROBUSTNESS, ROOT
from .data import audit, historical_metrics, sha256, write_json
from .error_analysis import errors
from .evaluator import metrics, predict_scores
from .mlflow_logger import Tracker
from .original import feature_config, frozen_model, inputs, new_model
from .report_generator import figures, individual
from .search import assess, combinations_from_evidence, initial_specs, phase_evidence, rank


def run(config):
    config.validate()
    campaign_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid.uuid4().hex[:8]
    campaign = config.output.resolve() / campaign_id
    campaign.mkdir(parents=True, exist_ok=False)
    write_json(campaign / 'config.json', config.to_dict())
    rows, decisions, cache = [], [], {}
    started, fitted_count = time.perf_counter(), 0
    tracker = None
    complete = True
    try:
        frames, metadata = audit()
        metadata['config'] = config.to_dict()
        metadata['campaign'] = campaign_id
        write_json(campaign / 'provenance.json', metadata)
        snapshot = campaign / 'source'
        for relative in metadata['source_hashes']:
            target = snapshot / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / relative, target)
        tracker = Tracker(config.tracking_uri)
        features = {s: inputs(f) for s, f in frames.items()}
        labels = {s: f.is_phishing.to_numpy(dtype=int) for s, f in frames.items()}
        history = historical_metrics()
        base_params = new_model({}, config.n_jobs).named_steps['classifier'].get_params()
        original = frozen_model()
        frozen_params = original.named_steps['classifier'].get_params()
        if any(base_params[k] != v for k, v in frozen_params.items() if k != 'n_jobs'):
            raise ValueError('El constructor original difiere de B3 congelado.')
        frozen_scores, _ = predict_scores(original, features['validation'])

        def execute(phase, changes, hypothesis, threshold=0.5, parent=None):
            nonlocal fitted_count, complete
            if (len(rows) >= config.max_runs or (parent is None and fitted_count >= config.max_models)
                    or time.perf_counter() - started >= config.max_seconds):
                decisions.append({'phase': phase, 'action': 'skipped_resource_limit', 'changes': changes,
                                  'threshold': threshold})
                complete = False
                return None
            experiment_id = f'RF-{len(rows) + 1:03d}'
            folder = campaign / 'reports' / experiment_id
            folder.mkdir(parents=True, exist_ok=False)
            write_json(folder / 'prior_evidence.json', phase_evidence(rows))
            write_json(folder / 'provenance.json', metadata)
            print(f'{campaign_id} {experiment_id} fase={phase} cambios={changes} umbral={threshold}', flush=True)
            with tracker.run(phase, experiment_id, campaign_id) as run_id:
                try:
                    if parent is None:
                        model = new_model(changes, config.n_jobs)
                    else:
                        model = joblib.load(campaign / 'reports' / parent['id'] / 'pipeline.joblib')
                    rf_params = model.named_steps['classifier'].get_params()
                    params = {'rf_' + k: v for k, v in rf_params.items()}
                    for kind, value in feature_config(model).items():
                        if isinstance(value, dict):
                            params.update({f'tfidf_{kind}_{k}': v for k, v in value.items()})
                        else:
                            params['features_' + kind] = value
                    params.update(threshold=threshold, seed=42, hypothesis=hypothesis,
                                  dataset_sha256=metadata['hashes']['master'],
                                  train_sha256=metadata['hashes']['train'],
                                  validation_sha256=metadata['hashes']['validation'],
                                  parent_id=parent['id'] if parent else '',
                                  git_commit=metadata['git_commit'], selection_config=config.to_dict())
                    write_json(folder / 'parameters.json', params)
                    tracker.parameters(params)
                    if parent is None:
                        fit_start = time.perf_counter()
                        model.fit(features['train'], labels['train'])
                        fit_seconds = time.perf_counter() - fit_start
                        fitted_count += 1
                        prediction = {s: predict_scores(model, x) for s, x in features.items()}
                        cache[experiment_id] = prediction
                    else:
                        fit_seconds, prediction = 0.0, cache[parent['id']]
                    measured = {s: metrics(labels[s], p, threshold, seconds)
                                for s, (p, seconds) in prediction.items()}
                    if phase == 1:
                        if not np.allclose(prediction['validation'][0], frozen_scores, atol=1e-12, rtol=0):
                            raise ValueError('Baseline no reproduce probabilidades de B3 congelado.')
                        if any(abs(measured['validation'][k] - v) > 1e-12 for k, v in history.items()):
                            raise ValueError('Baseline no reproduce las métricas históricas de B3.')
                        write_json(folder / 'baseline_reproduction.json', {
                            'frozen_probabilities_match': True, 'historical_metrics_match': True,
                            'max_probability_difference': float(np.max(np.abs(prediction['validation'][0] - frozen_scores)))})
                    joblib.dump(model, folder / 'pipeline.joblib', compress=3)
                    joblib.dump(model.named_steps['classifier'], folder / 'classifier.joblib', compress=3)
                    np.savez_compressed(folder / 'probabilities.npz',
                                        train=prediction['train'][0], validation=prediction['validation'][0])
                    row = {'id': experiment_id, 'campaign': campaign_id, 'phase': phase,
                           'created_at': datetime.now(timezone.utc).isoformat(), 'run_id': run_id,
                           'changes': changes, 'rf_params': rf_params, 'threshold': threshold,
                           'hypothesis': hypothesis, 'parent_id': parent['id'] if parent else None,
                           'fit_seconds': fit_seconds, 'model_sha256': sha256(folder / 'pipeline.joblib'), **measured}
                    baseline = rows[0] if rows else row
                    row['assessment'] = assess(row, baseline, config)
                    row['decision'] = ('Referencia B3' if phase == 1 else
                                       'Prometedor' if row['assessment']['eligible'] else 'Descartado por criterios')
                    error_summary = errors(frames['validation'], prediction['validation'][0], threshold, folder)
                    figures(labels['validation'], prediction['validation'][0], threshold, folder)
                    individual(row, baseline, history, metadata, error_summary, folder)
                    tracker.parameters({'model_sha256': row['model_sha256']})
                    tracker.metrics(row)
                    tracker.artifacts(folder)
                    rows.append(row)
                    write_json(campaign / 'progress.json', rows)
                    return row
                except BaseException:
                    (folder / 'exception.txt').write_text(traceback.format_exc(), encoding='utf-8')
                    tracker.artifacts(folder)
                    raise

        for spec in initial_specs():
            execute(*spec)
        if not rows:
            raise RuntimeError('El límite impidió completar el baseline.')
        combination_specs = list(combinations_from_evidence(rows, rows[0], config))
        decisions.append({'phase': 5, 'action': 'combine_eligible_only', 'specs': combination_specs,
                          'explanation': 'Máximo dos pares; si no existen dos mejoras elegibles no se inventan rangos.'})
        for spec in combination_specs:
            execute(*spec)
        trained = [r for r in rows if r['parent_id'] is None and r['assessment']['eligible']]
        parents = [rows[0]]
        if trained:
            parents.append(sorted(trained, key=rank)[0])
        decisions.append({'phase': 6, 'action': 'reuse_probabilities', 'parents': [r['id'] for r in parents],
                          'thresholds': list(config.thresholds)})
        for parent in parents:
            for threshold in config.thresholds:
                if threshold == parent['threshold']:
                    continue  # Already logged; do not manufacture a duplicate experiment.
                execute(6, parent['changes'],
                        f"Reutilizar {parent['id']}; elevar umbral puede reducir FP a costa de FN; "
                        'reducirlo puede recuperar ataques. Selección solo en validation.', threshold, parent)
        # Confirm no protected inputs changed during the campaign.
        _, after = audit()
        if after['hashes'] != metadata['hashes']:
            raise ValueError('Entradas cambiaron durante la ejecución.')
        selected = compare(rows, campaign / 'comparisons', decisions, complete)
        result = {'campaign': campaign_id, 'status': 'completed' if complete else 'partial',
                  'runs': len(rows), 'trained_models': fitted_count, 'test_used_for_selection': False,
                  'tracking_uri': config.tracking_uri, 'selected_id': selected['id'] if selected and complete else None,
                  'elapsed_seconds': time.perf_counter() - started}
        if selected and complete:
            selection = {'id': selected['id'], 'run_id': selected['run_id'],
                         'pipeline': f"reports/{selected['id']}/pipeline.joblib",
                         'model_sha256': selected['model_sha256'], 'threshold': selected['threshold'],
                         'dataset_hashes': metadata['hashes'], 'config': config.to_dict(),
                         'selected_on': 'validation', 'validation': selected['validation'],
                         'production_ready': False}
            write_json(campaign / 'candidate_lock.json', selection)
        write_json(campaign / 'status.json', result)
        # Attach the final comparison to every completed run without overwriting run reports.
        for row in rows:
            tracker.client.log_artifacts(row['run_id'], str(campaign / 'comparisons'), artifact_path='comparisons')
            tracker.client.log_artifacts(row['run_id'], str(snapshot), artifact_path='source')
        print(campaign, flush=True)
        return campaign
    except BaseException:
        (campaign / 'exception.txt').write_text(traceback.format_exc(), encoding='utf-8')
        write_json(campaign / 'status.json', {'status': 'failed', 'runs': len(rows),
                                            'test_used_for_selection': False})
        if rows:
            compare(rows, campaign / 'comparisons', decisions, False)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name, typ, default in [('max-runs', int, 32), ('max-models', int, 12), ('n-jobs', int, 2),
                               ('max-seconds', float, 1800), ('recall-drop', float, 0.005),
                               ('f1-drop', float, 0.002), ('max-gap', float, 0.05),
                               ('gap-increase', float, 0.01), ('min-fp-reduction', int, 1)]:
        parser.add_argument('--' + name, type=typ, default=default)
    parser.add_argument('--thresholds', type=float, nargs='+', default=Config().thresholds)
    parser.add_argument('--tracking-uri', default=Config().tracking_uri)
    parser.add_argument('--output', type=Path, default=HOME / 'campaigns')
    args = vars(parser.parse_args())
    args['thresholds'] = tuple(args['thresholds'])
    run(Config(**args))


if __name__ == '__main__':
    main()
