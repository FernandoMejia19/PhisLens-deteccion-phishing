import json
import os
from contextlib import contextmanager

os.environ.setdefault('MLFLOW_ENABLE_TELEMETRY', 'false')
import mlflow
from mlflow.tracking import MlflowClient

from .config import HOME, PHASES


class Tracker:
    def __init__(self, uri):
        self.uri = uri
        mlflow.set_tracking_uri(uri)
        self.client = MlflowClient(tracking_uri=uri)

    @contextmanager
    def run(self, phase, name, campaign):
        experiment_name = 'PhisLens_RF_' + PHASES[phase]
        experiment = self.client.get_experiment_by_name(experiment_name)
        if experiment is None:
            experiment_id = self.client.create_experiment(
                experiment_name, artifact_location=(HOME / 'mlartifacts' / experiment_name).resolve().as_uri())
        else:
            experiment_id = experiment.experiment_id
        with mlflow.start_run(experiment_id=experiment_id, run_name=name,
                              tags={'campaign': campaign, 'algorithm': 'RandomForest',
                                    'test_used_for_selection': 'false'}) as active:
            yield active.info.run_id

    def parameters(self, params):
        mlflow.log_params({k: json.dumps(v, default=str, ensure_ascii=False) for k, v in params.items()})

    def metrics(self, row):
        for partition in ('train', 'validation', 'test'):
            if partition in row:
                mlflow.log_metrics({f'{partition}_{k}': float(v) for k, v in row[partition].items()})
        mlflow.log_metric('fit_seconds', row['fit_seconds'])

    def artifacts(self, folder):
        mlflow.log_artifacts(str(folder))
