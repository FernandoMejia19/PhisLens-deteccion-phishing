from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from experiments.random_forest.config import Config
from experiments.random_forest.data import audit, validate_assignments, write_json
from experiments.random_forest.evaluator import metrics
from experiments.random_forest.final_test import evaluate_final
from experiments.random_forest.original import inputs, new_model
from experiments.random_forest.search import assess, combinations_from_evidence


def row(fp=10, fn=10):
    values = dict(precision=0.99, recall=0.99, f1=0.99, fp=fp, fn=fn)
    return {'id': 'RF-001', 'phase': 1, 'changes': {}, 'validation': values,
            'train': dict(f1=0.995)}


def test_metrics_confusion_and_tie_matches_sklearn():
    m = metrics([0, 0, 1, 1], np.array([0.5, 0.7, 0.2, 0.9]), 0.5)
    assert (m['tn'], m['fp'], m['fn'], m['tp']) == (1, 1, 1, 1)
    assert m['fpr'] == m['fnr'] == m['precision'] == m['recall'] == 0.5


def test_threshold_tradeoff_does_not_change_average_precision():
    y, p = [0, 0, 1, 1], np.array([0.1, 0.6, 0.55, 0.9])
    low, high = metrics(y, p, 0.5), metrics(y, p, 0.7)
    assert high['fp'] < low['fp']
    assert high['fn'] > low['fn']
    assert high['ap'] == low['ap']


def test_error_exports_exclude_message_and_identifiers(tmp_path):
    from experiments.random_forest.error_analysis import errors
    frame = pd.DataFrame({'id': ['private-address@example.com', 'secret'],
                          'source_dataset': ['fixture', 'fixture'], 'channel': ['email', 'sms'],
                          'message_length': [50, 60], 'url_count': [1, 0],
                          'urgency_term_count': [0, 1], 'credential_term_count': [0, 1],
                          'message': ['private body', 'private second'], 'is_phishing': [0, 1]})
    result = errors(frame, np.array([0.9, 0.1]), 0.5, tmp_path)
    assert result['false_positives']['count'] == result['false_negatives']['count'] == 1
    content = (tmp_path / 'false_positives.csv').read_text()
    assert 'private' not in content and '@example.com' not in content
    assert 'record_hash' in content


def test_fewer_false_positives_does_not_override_recall_floor():
    baseline, candidate = row(), row(fp=0, fn=100)
    candidate['validation']['recall'] = 0.85
    result = assess(candidate, baseline, Config())
    assert not result['eligible']
    assert 'recall por debajo del piso' in result['reasons']


def test_no_improvement_does_not_force_winner():
    assert not assess(row(), row(), Config())['eligible']
    assert list(combinations_from_evidence([row()], row(), Config())) == []


def test_overfit_is_rejected():
    candidate = row(fp=8)
    candidate['train']['f1'] = 1
    candidate['validation']['f1'] = 0.95
    assert not assess(candidate, row(), replace(Config(), f1_drop=0.1, max_gap=0.02))['eligible']


def test_combinations_only_use_eligible_observed_values():
    baseline = row()
    first, second, rejected = row(fp=8), row(fp=9), row(fp=20)
    for i, r in enumerate((first, second, rejected), 2):
        r.update(id=f'RF-{i:03}', phase=2)
    first['changes'] = {'max_depth': 20}
    second['changes'] = {'min_samples_leaf': 4}
    rejected['changes'] = {'min_samples_split': 8}
    specs = list(combinations_from_evidence([baseline, first, second, rejected], baseline, Config()))
    assert len(specs) == 1
    assert specs[0][1] == {'max_depth': 20, 'min_samples_leaf': 4}


@pytest.mark.parametrize('change', [dict(n_jobs=-1), dict(max_runs=0), dict(max_models=0),
                                    dict(thresholds=(0,)), dict(thresholds=(0.5, 0.5)),
                                    dict(recall_drop=-0.1)])
def test_invalid_limits_fail_before_training(change):
    with pytest.raises(ValueError):
        replace(Config(), **change).validate()


def test_group_overlap_is_rejected():
    assignments = pd.DataFrame({'id': ['a', 'b', 'c'], 'related_group_id': ['same', 'same', 'other'],
                                'split': ['train', 'validation', 'test']})
    with pytest.raises(ValueError, match='Fuga'):
        validate_assignments(assignments, {}, {'train': 1, 'validation': 1, 'test': 1})


def test_real_audit_never_reads_test_text_or_labels(monkeypatch):
    original = pd.read_csv
    calls = []
    def spy(path, *args, **kwargs):
        calls.append((Path(path).name, kwargs.get('usecols')))
        assert Path(path).name != 'test.csv'
        return original(path, *args, **kwargs)
    monkeypatch.setattr(pd, 'read_csv', spy)
    frames, metadata = audit()
    assert len(frames['train']) == 5631
    assert len(frames['validation']) == 1208
    assert metadata['test_loaded'] is False
    assert ('phishing_master_binary_es.csv', ['id', 'related_group_id']) in calls
    x = inputs(frames['train'])
    assert not {'is_phishing', 'id', 'related_group_id', 'source_dataset', 'split'} & set(x.columns)


def test_original_vectorization_and_seed_are_preserved():
    model = new_model({'max_depth': 20}, 2)
    assert model.named_steps['classifier'].random_state == 42
    assert model.named_steps['classifier'].n_estimators == 300
    assert model.named_steps['selector'].k == 2000
    word, char = model.named_steps['features'].transformers[:2]
    assert word[1].named_steps['tfidf'].ngram_range == (1, 2)
    assert char[1].named_steps['tfidf'].ngram_range == (3, 5)


def test_frozen_model_loads_with_legacy_namespace_without_polluting_imports():
    import sys
    from experiments.random_forest.original import frozen_model
    prior = sys.modules.get('src')
    model = frozen_model()
    assert model.named_steps['classifier'].random_state == 42
    assert sys.modules.get('src') is prior


def test_final_test_rejects_partial_campaign_before_loading_test(tmp_path, monkeypatch):
    write_json(tmp_path / 'status.json', {'status': 'partial', 'selected_id': 'RF-002'})
    monkeypatch.setattr(pd, 'read_csv', lambda *a, **k: pytest.fail('Se intentó leer datos'))
    with pytest.raises(ValueError, match='completa'):
        evaluate_final(tmp_path)


def test_final_test_cannot_repeat_or_reload_test(tmp_path, monkeypatch):
    from experiments.random_forest import final_test
    from experiments.random_forest.data import sha256
    report = tmp_path / 'reports/RF-001'
    report.mkdir(parents=True)
    model_path = report / 'pipeline.joblib'
    model_path.write_bytes(b'fixture: must never be deserialized')
    digest = sha256(model_path)
    write_json(tmp_path / 'status.json', {'status': 'completed', 'selected_id': 'RF-001'})
    write_json(tmp_path / 'candidate_lock.json', {'id': 'RF-001', 'threshold': 0.5,
               'pipeline': 'reports/RF-001/pipeline.joblib', 'model_sha256': digest, 'dataset_hashes': {}})
    write_json(report / 'experiment.json', {'threshold': 0.5, 'model_sha256': digest})
    (tmp_path / 'final_test').mkdir()
    monkeypatch.setattr(final_test, 'audit', lambda: ({}, {'hashes': {}}))
    monkeypatch.setattr(pd, 'read_csv', lambda *a, **k: pytest.fail('Se intentó releer test'))
    with pytest.raises(FileExistsError):
        evaluate_final(tmp_path)


def test_mlflow_persists_and_marks_failures(tmp_path, monkeypatch):
    from experiments.random_forest import mlflow_logger
    monkeypatch.setattr(mlflow_logger, 'HOME', tmp_path)
    tracker = mlflow_logger.Tracker('sqlite:///' + (tmp_path / 'tracking.db').as_posix())
    with tracker.run(1, 'test-success', 'unit') as run_id:
        tracker.parameters({'seed': 42, 'class_weight': None})
        tracker.metrics({'validation': {'fp': 2}, 'fit_seconds': 0.1})
        artifact = tmp_path / 'report'
        artifact.mkdir()
        (artifact / 'report.md').write_text('Prueba de persistencia', encoding='utf-8')
        tracker.artifacts(artifact)
    saved = tracker.client.get_run(run_id)
    assert saved.data.params['seed'] == '42'
    assert saved.data.metrics['validation_fp'] == 2
    assert tracker.client.list_artifacts(run_id)[0].path == 'report.md'
    with pytest.raises(RuntimeError):
        with tracker.run(2, 'test-failure', 'unit') as failed_id:
            raise RuntimeError('Fallo controlado de prueba')
    assert tracker.client.get_run(failed_id).info.status == 'FAILED'
