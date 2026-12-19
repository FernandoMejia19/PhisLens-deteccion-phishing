"""Paired validation diagnostics. Test is never loaded by this module."""
from __future__ import annotations

import json
import hashlib
import re
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import binomtest

from .data import read_json, write_json
from .evaluator import metrics

TOKEN = re.compile(r"(?u)\b[a-záéíóúüñ][a-záéíóúüñ]{3,}\b", re.I)
STOP = {'para', 'este', 'esta', 'como', 'tiene', 'usted', 'desde', 'mensaje',
        'asunto', 'with', 'your', 'that', 'have', 'será', 'puede', 'sobre'}


def paired(y, groups, base_scores, scores, threshold=.5, draws=300, seed=42):
    y = np.asarray(y, dtype=int)
    groups = np.asarray(groups)
    old, new = np.asarray(base_scores) > .5, np.asarray(scores) > threshold
    if len(y) != len(groups) or len(y) != len(old) or len(y) != len(new):
        raise ValueError('Longitudes diferentes en comparación pareada')
    corrected = (old != y) & (new == y)
    introduced = (old == y) & (new != y)
    unique = np.unique(groups)
    positions = {g: np.flatnonzero(groups == g) for g in unique}
    rng = np.random.default_rng(seed)
    deltas = {k: [] for k in ('fp', 'fn', 'precision', 'recall', 'f1')}
    for _ in range(draws):
        sample = rng.choice(unique, len(unique), replace=True)
        idx = np.concatenate([positions[g] for g in sample])
        if set(np.unique(y[idx])) != {0, 1}:
            continue
        a, b = metrics(y[idx], np.asarray(base_scores)[idx], .5), metrics(y[idx], np.asarray(scores)[idx], threshold)
        for k in deltas:
            deltas[k].append(b[k] - a[k])
    ci = {k: [float(v) for v in np.quantile(values, [.025, .975])]
          for k, values in deltas.items()}
    discordant = int(corrected.sum() + introduced.sum())
    return {
        'corrected_total': int(corrected.sum()), 'introduced_total': int(introduced.sum()),
        'corrected_fp': int(((y == 0) & corrected).sum()),
        'introduced_fp': int(((y == 0) & introduced).sum()),
        'corrected_fn': int(((y == 1) & corrected).sum()),
        'introduced_fn': int(((y == 1) & introduced).sum()),
        'unchanged_errors': int(((old != y) & (new != y)).sum()),
        'exact_mcnemar_p_two_sided': float(binomtest(int(corrected.sum()), discordant, .5).pvalue) if discordant else 1.,
        'group_bootstrap_ci_95_delta': ci, 'bootstrap_draws': draws,
        'note': 'Intervalos descriptivos sobre validation reutilizada; no prueban superioridad fuera del corpus.'}


def lexical(frame, mask, top=20):
    counts = Counter()
    for text in (frame.loc[mask, 'subject'].fillna('') + ' ' + frame.loc[mask, 'message'].fillna('')):
        counts.update(set(t for t in TOKEN.findall(text.lower()) if t not in STOP))
    return [{'token': t, 'documents': int(n)} for t, n in counts.most_common(top)]


def error_artifacts(frame, base_scores, scores, threshold, folder, *, private_folder=None):
    folder.mkdir(parents=True, exist_ok=False)
    y = frame.is_phishing.to_numpy(dtype=int)
    old, new = np.asarray(base_scores) > .5, np.asarray(scores) > threshold
    status = np.select([(old != y) & (new == y), (old == y) & (new != y),
                        (old != y) & (new != y)], ['corrected', 'introduced', 'persistent'], default='correct')
    safe_cols = [c for c in ('source_dataset', 'channel', 'phishing_type', 'message_length',
                             'url_count', 'special_char_count') if c in frame]
    safe = frame[safe_cols].reset_index(drop=True).copy()
    safe.insert(0, 'record_hash', [hashlib.sha256(str(v).encode()).hexdigest() for v in frame.id])
    safe['label'] = y
    safe['b3_probability'] = base_scores
    safe['candidate_probability'] = scores
    safe['b3_prediction'] = old.astype(int)
    safe['candidate_prediction'] = new.astype(int)
    safe['change'] = status
    for kind, mask in [('false_positives', (y == 0) & new), ('false_negatives', (y == 1) & ~new)]:
        safe.loc[mask].to_csv(folder / f'{kind}.csv', index=False)
        pd.DataFrame(lexical(frame, mask), columns=['token', 'documents']).to_csv(
            folder / f'{kind}_lexical.csv', index=False)
    safe.loc[status != 'correct'].to_csv(folder / 'error_transitions.csv', index=False)
    if private_folder is not None:
        private_folder.mkdir(parents=True, exist_ok=False)
        raw = frame[['id', 'subject', 'message']].reset_index(drop=True).copy()
        raw = pd.concat([raw, safe.drop(columns='record_hash')], axis=1)
        raw.loc[(y == 0) & new].to_csv(private_folder / 'false_positives_messages.csv', index=False)
        raw.loc[(y == 1) & ~new].to_csv(private_folder / 'false_negatives_messages.csv', index=False)
    distributions = []
    for name, values in [('B3', base_scores), ('candidate', scores)]:
        for label in (0, 1):
            subset = np.asarray(values)[y == label]
            distributions.append({'model': name, 'label': label, 'count': len(subset),
                                  'median': float(np.median(subset)), 'q05': float(np.quantile(subset, .05)),
                                  'q95': float(np.quantile(subset, .95))})
    pd.DataFrame(distributions).to_csv(folder / 'probability_distribution.csv', index=False)
    fig, ax = plt.subplots(figsize=(7, 4))
    for label, color in [(0, 'steelblue'), (1, 'darkorange')]:
        ax.hist(np.asarray(scores)[y == label], bins=np.linspace(0, 1, 31), alpha=.55,
                label=f'Clase real {label}', color=color)
    ax.axvline(threshold, color='black', linestyle='--', label='Umbral')
    ax.set(xlabel='Probabilidad de phishing', ylabel='Registros', title='Distribución en validación')
    ax.legend(); fig.tight_layout(); fig.savefig(folder / 'probability_distribution.png', dpi=130); plt.close(fig)
    by = safe.groupby(safe_cols[:2] + ['change'], dropna=False).size().rename('records').reset_index()
    by.to_csv(folder / 'error_changes_by_source_channel.csv', index=False)
    write_json(folder / 'paired_statistics.json', paired(y, frame.related_group_id, base_scores, scores, threshold))
    return read_json(folder / 'paired_statistics.json')


def threshold_curve(y, scores, thresholds, folder):
    rows = [{'threshold': float(t), **metrics(y, scores, t)} for t in thresholds]
    pd.DataFrame(rows).to_csv(folder / 'thresholds.csv', index=False)
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(thresholds, [r['fp'] for r in rows], marker='o', label='FP')
    ax.plot(thresholds, [r['fn'] for r in rows], marker='o', label='FN')
    ax.set(xlabel='Umbral', ylabel='Mensajes', title='Compromiso FP/FN en validación')
    ax.legend(); fig.tight_layout(); fig.savefig(folder / 'threshold_fp_fn.png', dpi=130); plt.close(fig)
    from sklearn.metrics import precision_recall_curve
    precision, recall, _ = precision_recall_curve(y, scores)
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(recall, precision)
    ax.set(xlabel='Recall', ylabel='Precision', title='Precision-Recall en validación',
           xlim=(0, 1), ylim=(0, 1))
    fig.tight_layout(); fig.savefig(folder / 'precision_recall.png', dpi=130); plt.close(fig)
    return rows
