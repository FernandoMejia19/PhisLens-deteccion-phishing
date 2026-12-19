"""Load original builders under a unique namespace, without running old experiments."""
import importlib.util
import sys
import types
from contextlib import contextmanager

import joblib

from .config import B3, ROBUSTNESS

PACKAGE = 'phislens_b3_original'
if PACKAGE not in sys.modules:
    spec = importlib.util.spec_from_file_location(
        PACKAGE, ROBUSTNESS / 'src/__init__.py',
        submodule_search_locations=[str(ROBUSTNESS / 'src')])
    module = importlib.util.module_from_spec(spec)
    sys.modules[PACKAGE] = module
    spec.loader.exec_module(module)

from phislens_b3_original.experiments import make_pipeline, prepare_frame, STRUCTURAL_COLUMNS
from phislens_b3_original import transformers

INPUT_COLUMNS = ['subject', 'message', 'model_text', *STRUCTURAL_COLUMNS]


def inputs(frame):
    # Explicit allowlist: even the estimator's fit never receives labels or group metadata.
    return prepare_frame(frame)[INPUT_COLUMNS]


@contextmanager
def legacy_namespace():
    previous_package = sys.modules.get('src')
    previous = sys.modules.get('src.transformers')
    if previous_package is None:
        package = types.ModuleType('src')
        package.__path__ = [str(ROBUSTNESS / 'src')]
        package.transformers = transformers
        sys.modules['src'] = package
    sys.modules['src.transformers'] = transformers
    try:
        yield
    finally:
        if previous is None:
            sys.modules.pop('src.transformers', None)
        else:
            sys.modules['src.transformers'] = previous
        if previous_package is None:
            sys.modules.pop('src', None)


def frozen_model():
    with legacy_namespace():
        return joblib.load(B3)


def new_model(changes, n_jobs):
    pipeline = make_pipeline('word_char', 'raw')
    pipeline.set_params(classifier__n_jobs=n_jobs,
                        **{'classifier__' + k: v for k, v in changes.items()})
    return pipeline


def feature_config(pipeline):
    features = pipeline.named_steps['features']
    return {
        name: transformer.named_steps['tfidf'].get_params()
        for name, transformer, _ in features.transformers if name in ('word', 'char')
    } | {'structural': STRUCTURAL_COLUMNS, 'scaler': 'MaxAbsScaler',
         'selector': 'SelectKBest(chi2,k=2000)', 'marker_mode': 'raw',
         'text': 'ASUNTO {subject}\nMENSAJE {message}', 'sparse_threshold': 0.2}
