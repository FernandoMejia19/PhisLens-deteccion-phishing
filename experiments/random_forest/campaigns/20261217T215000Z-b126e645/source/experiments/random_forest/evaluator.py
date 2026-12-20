import time

import numpy as np
from sklearn.metrics import (accuracy_score, average_precision_score, confusion_matrix,
                             precision_score, recall_score, f1_score)


def predict_scores(model, features):
    started = time.perf_counter()
    scores = model.predict_proba(features)[:, list(model.classes_).index(1)]
    return scores, time.perf_counter() - started


def metrics(y, scores, threshold, prediction_seconds=0):
    y, scores = np.asarray(y), np.asarray(scores)
    if set(np.unique(y)) != {0, 1} or not np.isfinite(scores).all():
        raise ValueError('Se requieren ambas clases y probabilidades finitas.')
    # sklearn's binary argmax breaks a 0.5 tie in favor of class 0.
    pred = (scores > threshold).astype(int)
    tn, fp, fn, tp = (int(v) for v in confusion_matrix(y, pred, labels=[0, 1]).ravel())
    return dict(accuracy=float(accuracy_score(y, pred)), precision=float(precision_score(y, pred, zero_division=0)),
                recall=float(recall_score(y, pred, zero_division=0)), f1=float(f1_score(y, pred, zero_division=0)),
                ap=float(average_precision_score(y, scores)), tn=tn, fp=fp, fn=fn, tp=tp,
                fpr=fp / (fp + tn), fnr=fn / (fn + tp), records=len(y),
                prediction_seconds=prediction_seconds)
