"""Checks for paired error accounting and protection of message text."""
import numpy as np
import pandas as pd

from experiments.random_forest.extended_analysis import error_artifacts, paired


def test_paired_reports_corrected_and_introduced_errors():
    labels = np.array([0, 0, 1, 1, 0, 1])
    old = np.array([.8, .2, .2, .8, .2, .8])
    new = np.array([.2, .2, .8, .8, .8, .8])
    result = paired(labels, np.arange(len(labels)), old, new, draws=30)
    assert result['corrected_total'] == 2
    assert result['introduced_total'] == 1
    assert result['corrected_fp'] == 1
    assert result['corrected_fn'] == 1
    assert result['introduced_fp'] == 1
    assert result['introduced_fn'] == 0


def test_public_artifacts_omit_raw_message_text(tmp_path):
    frame = pd.DataFrame({
        'id': ['a', 'b', 'c', 'd'], 'related_group_id': ['a', 'b', 'c', 'd'],
        'is_phishing': [0, 1, 0, 1], 'subject': ['subject secret'] * 4,
        'message': ['private message'] * 4, 'source_dataset': ['example'] * 4,
        'channel': ['email'] * 4,
    })
    base = np.array([.8, .2, .2, .8])
    new = np.array([.8, .2, .8, .2])
    public = tmp_path / 'public'
    private = tmp_path / 'private'
    error_artifacts(frame, base, new, .5, public, private_folder=private)
    assert 'private message' in (private / 'false_positives_messages.csv').read_text()
    assert all('private message' not in path.read_text(errors='ignore')
               for path in public.glob('*.csv'))
    assert len(pd.read_csv(public / 'false_positives.csv')) == 2
    assert len(pd.read_csv(public / 'false_negatives.csv')) == 2
