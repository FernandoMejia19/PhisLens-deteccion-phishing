import hashlib

import numpy as np
import pandas as pd


def errors(frame, scores, threshold, folder):
    """Export structural diagnostics without subjects, messages, URLs or contacts."""
    y = frame.is_phishing.to_numpy(dtype=int)
    pred = (scores > threshold).astype(int)
    safe = frame[['source_dataset', 'channel', 'message_length', 'url_count',
                  'urgency_term_count', 'credential_term_count']].reset_index(drop=True).copy()
    safe.insert(0, 'record_hash', [hashlib.sha256(str(v).encode()).hexdigest() for v in frame.id])
    safe['label'], safe['prediction'], safe['probability'] = y, pred, scores
    summary = {}
    for name, mask in [('false_positives', (y == 0) & (pred == 1)),
                       ('false_negatives', (y == 1) & (pred == 0))]:
        subset = safe.loc[mask]
        subset.to_csv(folder / f'{name}.csv', index=False)
        summary[name] = {'count': len(subset),
                         'by_source': subset.source_dataset.value_counts().to_dict(),
                         'by_channel': subset.channel.value_counts().to_dict(),
                         'median_length': float(subset.message_length.median()) if len(subset) else None,
                         'with_url': int(subset.url_count.gt(0).sum())}
    groups = []
    for dimension in ('source_dataset', 'channel'):
        for value in safe[dimension].unique():
            mask = safe[dimension].eq(value).to_numpy()
            yt, yp = y[mask], pred[mask]
            groups.append({'dimension': dimension, 'value': value, 'records': int(mask.sum()),
                           'fp': int(np.sum((yt == 0) & (yp == 1))),
                           'fn': int(np.sum((yt == 1) & (yp == 0))),
                           'tp': int(np.sum((yt == 1) & (yp == 1))),
                           'tn': int(np.sum((yt == 0) & (yp == 0)))})
    pd.DataFrame(groups).to_csv(folder / 'subgroups.csv', index=False)
    return summary
