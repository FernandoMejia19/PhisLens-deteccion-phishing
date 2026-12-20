from dataclasses import asdict, dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HOME = ROOT / 'experiments' / 'random_forest'
HISTORICAL = ROOT / 'notebooks' / 'modelado-experimental'
ROBUSTNESS = HISTORICAL / 'robustez-generalizacion'
SPLITS = HISTORICAL / 'splits' / 'binary'
MASTER = ROOT / 'notebooks/dataset-maestro/processed/phishing_master_binary_es.csv'
B3 = ROBUSTNESS / 'modelos/candidate_for_external_validation.joblib'
LOCK = HISTORICAL / 'validacion-externa/candidate/candidate_lock.json'
PHASES = {1: 'Baseline', 2: 'Tree_Complexity', 3: 'Ensemble',
          4: 'Class_Weight', 5: 'Optimization', 6: 'Threshold_Analysis', 7: 'Final_Test'}


@dataclass(frozen=True)
class Config:
    max_runs: int = 32
    max_models: int = 12
    n_jobs: int = 2
    max_seconds: float = 1800
    recall_drop: float = 0.005
    f1_drop: float = 0.002
    max_gap: float = 0.05
    gap_increase: float = 0.01
    min_fp_reduction: int = 1
    thresholds: tuple = (0.30, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70)
    output: Path = field(default_factory=lambda: HOME / 'campaigns')
    tracking_uri: str = field(default_factory=lambda: 'sqlite:///' + (HOME / 'mlflow.db').as_posix())

    def validate(self):
        if self.max_runs < 1 or self.max_models < 1 or self.n_jobs < 1 or self.max_seconds <= 0:
            raise ValueError('Los límites de recursos deben ser positivos; n_jobs debe ser explícito.')
        if not self.thresholds or any(not 0 < t < 1 for t in self.thresholds):
            raise ValueError('Los umbrales deben estar entre 0 y 1.')
        if len(set(self.thresholds)) != len(self.thresholds):
            raise ValueError('Umbrales duplicados.')
        if any(not 0 <= x <= 1 for x in (self.recall_drop, self.f1_drop, self.max_gap, self.gap_increase)):
            raise ValueError('Tolerancias fuera de [0,1].')
        if self.min_fp_reduction < 1:
            raise ValueError('Se requiere una reducción positiva de FP.')

    def to_dict(self):
        return {**asdict(self), 'output': str(self.output.resolve())}
