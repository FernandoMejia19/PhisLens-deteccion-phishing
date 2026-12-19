import hashlib
import importlib.metadata
import json
import platform
import subprocess

import pandas as pd

from .config import B3, HISTORICAL, LOCK, MASTER, ROBUSTNESS, ROOT, SPLITS


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, default=str,
                               allow_nan=False), encoding='utf-8')


def validate_assignments(assignments, frames, counts):
    if assignments[['id', 'related_group_id', 'split']].isna().any().any():
        raise ValueError('Asignaciones con nulos.')
    if assignments.id.duplicated().any() or set(assignments.split) != set(counts):
        raise ValueError('IDs duplicados o particiones desconocidas.')
    if assignments.groupby('related_group_id').split.nunique().max() != 1:
        raise ValueError('Fuga de grupos entre particiones.')
    for split, count in counts.items():
        expected = assignments.loc[assignments.split.eq(split), ['id', 'related_group_id']]
        if len(expected) != count:
            raise ValueError(f'Cantidad incorrecta: {split}')
        if split in frames:
            frame = frames[split]
            if len(frame) != count or frame.id.duplicated().any():
                raise ValueError(f'IDs/cantidad incorrectos: {split}')
            actual = frame[['id', 'related_group_id']].sort_values('id').reset_index(drop=True)
            if not actual.equals(expected.sort_values('id').reset_index(drop=True)):
                raise ValueError(f'Asignación alterada: {split}')
            if set(frame.is_phishing.unique()) != {0, 1}:
                raise ValueError(f'Etiquetas inválidas: {split}')
            if not frame['split'].eq(split).all():
                raise ValueError(f'Columna split inconsistente: {split}')
    joined = pd.concat(frames.values())
    if joined.groupby('related_group_id').is_phishing.nunique().max() != 1:
        raise ValueError('Etiquetas contradictorias por grupo.')


def audit():
    history = read_json(ROBUSTNESS / 'reportes/experiment_summary.json')
    lock = read_json(LOCK)
    paths = {'master': MASTER, 'train': SPLITS / 'train.csv',
             'validation': SPLITS / 'validation.csv', 'test': SPLITS / 'test.csv', 'b3': B3}
    expected = {'master': history['master_sha256'], 'train': history['original_train_sha256'],
                'validation': history['original_validation_sha256'],
                'test': history['original_test_sha256_only'], 'b3': lock['artifact_sha256']}
    hashes = {key: sha256(path) for key, path in paths.items()}
    if hashes != expected:
        raise ValueError('Dataset, particiones o B3 cambiaron respecto a los hashes históricos.')
    versions = {p: importlib.metadata.version(p) for p in (
        'numpy', 'pandas', 'scipy', 'scikit-learn', 'joblib', 'matplotlib', 'mlflow')}
    for package in ('numpy', 'pandas', 'scipy', 'scikit-learn', 'joblib'):
        if versions[package] != lock['runtime_versions'][package.replace('-', '_')]:
            raise ValueError(f'Versión incompatible con B3: {package}={versions[package]}')
    frames = {s: pd.read_csv(SPLITS / f'{s}.csv', low_memory=False) for s in ('train', 'validation')}
    assignments = pd.read_csv(SPLITS / 'split_assignments.csv')
    manifest = read_json(SPLITS / 'manifest.json')
    validate_assignments(assignments, frames, manifest['split_records'])
    # Only IDs/groups of the master are read. Test text and labels are never loaded.
    ids = pd.read_csv(MASTER, usecols=['id', 'related_group_id'])
    if not ids.sort_values('id').reset_index(drop=True).equals(
        assignments[['id', 'related_group_id']].sort_values('id').reset_index(drop=True)):
        raise ValueError('Las asignaciones no cubren exactamente el maestro.')
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=ROOT, text=True).strip()
    source_files = list((ROOT / 'experiments/random_forest').glob('*.py')) + list((ROBUSTNESS / 'src').glob('*.py'))
    metadata = {'hashes': hashes, 'versions': versions, 'python': platform.python_version(),
                'git_commit': git('rev-parse', 'HEAD'), 'git_status': git('status', '--short'),
                'source_hashes': {str(p.relative_to(ROOT)): sha256(p) for p in source_files},
                'assignments_sha256': sha256(SPLITS / 'split_assignments.csv'),
                'dataset_version': read_json(MASTER.parent / 'manifest_es.json')['version'],
                'split_counts': manifest['split_records'], 'group_column': 'related_group_id',
                'seed': 42, 'test_loaded': False, 'test_used_for_selection': False,
                'strategy': manifest['strategy']}
    return frames, metadata


def historical_metrics():
    table = pd.read_csv(ROBUSTNESS / 'metricas/experiment_b_metrics.csv')
    row = table.loc[table.model.eq('b3_word_char')].iloc[0]
    return {key: float(row[source]) for key, source in {
        'accuracy': 'accuracy', 'precision': 'precision_phishing', 'recall': 'recall_phishing',
        'f1': 'f1_phishing', 'ap': 'average_precision', 'tn': 'true_negatives',
        'fp': 'false_positives', 'fn': 'false_negatives', 'tp': 'true_positives'}.items()}
