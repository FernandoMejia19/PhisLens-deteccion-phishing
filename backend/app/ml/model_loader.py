from __future__ import annotations

import hashlib
import importlib.metadata
import json
import logging
import os
import threading
from pathlib import Path
from typing import Any

import joblib
from backend.app.core.exceptions import PhisLensError

PROJECT_ROOT = Path(__file__).resolve().parents[3]
ROBUSTNESS_ROOT = PROJECT_ROOT / 'notebooks/modelado-experimental/robustez-generalizacion'
ARTIFACT_PATH = ROBUSTNESS_ROOT / 'modelos/candidate_for_external_validation.joblib'
LOCK_PATH = PROJECT_ROOT / 'notebooks/modelado-experimental/validacion-externa/candidate/candidate_lock.json'
RF_ROOT = PROJECT_ROOT / 'experiments/random_forest/extended_campaigns/20261219T134600Z-0df05465/RF-012/features_005'
FREEZE_PATH = PROJECT_ROOT / 'experiments/random_forest/consolidation/20261219/freeze_manifest.json'
logger = logging.getLogger('uvicorn.error')


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


class ModelLoader:
    """Carga pipelines congelados sin ajustar modelos ni vectorizadores."""

    def __init__(self, model_id: str | None = None) -> None:
        self.model_id = model_id or os.getenv('PHISLENS_MODEL_ID', 'RF-012')
        self._model: Any | None = None
        self._metadata: dict[str, Any] | None = None
        self._lock = threading.Lock()

    def verify(self) -> dict[str, Any]:
        try:
            if self.model_id == 'RF-012':
                frozen = json.loads(FREEZE_PATH.read_text(encoding='utf-8'))
                experiment = json.loads((RF_ROOT / 'experiment.json').read_text(encoding='utf-8'))
                artifact = RF_ROOT / 'pipeline.joblib'
                expected_hash = frozen['artifacts']['RF-012']['sha256']
                if experiment['model_sha256'] != expected_hash or experiment['run_id'] != frozen['artifacts']['RF-012']['mlflow_run_id']:
                    raise ValueError('Los registros de RF-012 no coinciden.')
                versions = frozen['versions']
                threshold = frozen['threshold']
                version = frozen['campaign'] + '/features_005'
                run_id = experiment['run_id']
            elif self.model_id == 'B3':
                frozen = json.loads(LOCK_PATH.read_text(encoding='utf-8'))
                artifact = ARTIFACT_PATH
                expected_hash = frozen['artifact_sha256']
                versions = {key.replace('_', '-'): value for key, value in frozen['runtime_versions'].items()}
                threshold = frozen['decision_threshold']
                version = frozen['candidate_name']
                run_id = None
            else:
                raise PhisLensError('PHISLENS_MODEL_ID debe ser RF-012 o B3.', status_code=503, code='model_configuration_error')
            if threshold != 0.5:
                raise ValueError('El umbral congelado debe ser 0.5.')
            if file_sha256(artifact) != expected_hash:
                raise PhisLensError('La integridad del modelo no pudo verificarse.', status_code=503, code='model_integrity_error')
            for package in ('numpy', 'pandas', 'scipy', 'scikit-learn', 'joblib'):
                if importlib.metadata.version(package) != versions[package]:
                    raise PhisLensError(f'El modelo requiere {package} {versions[package]}.', status_code=503, code='model_runtime_incompatible')
            return {'model_id': self.model_id, 'version': version, 'sha256': expected_hash,
                    'artifact': artifact, 'threshold': 0.5, 'positive_class': 1,
                    'mlflow_run_id': run_id, 'externally_validated': False,
                    'validation_status': 'internal_validation_only', 'artifact_frozen': True}
        except PhisLensError:
            raise
        except (OSError, ValueError, KeyError, importlib.metadata.PackageNotFoundError) as exc:
            raise PhisLensError('No se pudo verificar el artefacto y sus metadatos.', status_code=503, code='model_unavailable') from exc

    def get(self) -> Any:
        if self._model is None:
            with self._lock:
                if self._model is None:
                    metadata = self.verify()
                    try:
                        # Registra las clases originales serializadas sin ejecutar experimentos.
                        from experiments.random_forest.original import legacy_namespace
                        with legacy_namespace():
                            model = joblib.load(metadata['artifact'])
                        classes = list(model.named_steps['classifier'].classes_)
                        if len(classes) != 2 or set(classes) != {0, 1}:
                            raise ValueError('Se requieren las clases numéricas 0 y 1.')
                    except Exception as exc:
                        raise PhisLensError('No se pudo cargar el pipeline congelado.', status_code=503, code='model_load_error') from exc
                    self._metadata = {key: value for key, value in metadata.items() if key != 'artifact'}
                    self._model = model
                    logger.info('Modelo cargado: id=%s version=%s sha256=%s', self.model_id, metadata['version'], metadata['sha256'])
        return self._model

    def metadata(self) -> dict[str, Any]:
        self.get()
        return dict(self._metadata or {})

    def status(self, *, load: bool = False) -> dict[str, Any]:
        try:
            if load:
                self.get()
            metadata = self._metadata or self.verify()
            return {**{k: v for k, v in metadata.items() if k != 'artifact'},
                    'available': True, 'loaded': self._model is not None, 'integrity_verified': True}
        except PhisLensError as exc:
            return {'available': False, 'loaded': False, 'model_id': self.model_id,
                    'validation_status': 'internal_validation_only', 'externally_validated': False,
                    'error': str(exc)}


model_loader = ModelLoader()
