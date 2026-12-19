"""One final evaluation of the frozen validation-selected candidate, without tuning."""
import argparse
from datetime import datetime, timezone
import shutil
import traceback

import joblib
import pandas as pd

from .data import audit, read_json, sha256, write_json
from .config import SPLITS
from .error_analysis import errors
from .evaluator import metrics, predict_scores
from .mlflow_logger import Tracker
from .original import inputs
from .report_generator import figures, table
from .verify import resolve_campaign


def evaluate_final(campaign):
    status = read_json(campaign / 'status.json')
    if status['status'] != 'completed' or not status.get('selected_id'):
        raise ValueError('Se requiere una campaña completa con mejora satisfactoria congelada.')
    lock = read_json(campaign / 'candidate_lock.json')
    _, provenance = audit()
    model_path = (campaign / lock['pipeline']).resolve()
    if not model_path.is_relative_to(campaign.resolve()):
        raise ValueError('Ruta del candidato fuera de la campaña.')
    if sha256(model_path) != lock['model_sha256'] or provenance['hashes'] != lock['dataset_hashes']:
        raise ValueError('El modelo o dataset congelado cambió.')
    selected = read_json(campaign / 'reports' / status['selected_id'] / 'experiment.json')
    if (lock['id'] != status['selected_id'] or lock['threshold'] != selected['threshold']
            or lock['model_sha256'] != selected['model_sha256']):
        raise ValueError('El lock no coincide con la selección registrada.')
    # Atomic directory creation prevents repeated evaluation, even after a failed attempt.
    folder = campaign / 'final_test'
    folder.mkdir(exist_ok=False)
    write_json(folder / 'status.json', {'status': 'started', 'candidate': lock['id']})
    tracker = Tracker(lock['config']['tracking_uri'])
    with tracker.run(7, lock['id'] + '_Final_Test', campaign.name) as run_id:
        try:
            parameters = read_json(campaign / 'reports' / lock['id'] / 'parameters.json')
            tracker.parameters(parameters)
            tracker.parameters({'candidate': lock['id'], 'threshold': lock['threshold'],
                                'model_sha256': lock['model_sha256'], 'selection_partition': 'validation'})
            frame = pd.read_csv(SPLITS / 'test.csv', low_memory=False)
            model = joblib.load(model_path)
            scores, seconds = predict_scores(model, inputs(frame))
            result = metrics(frame.is_phishing, scores, lock['threshold'], seconds)
            write_json(folder / 'metrics.json', result)
            write_json(folder / 'candidate_lock.json', lock)
            write_json(folder / 'parameters.json', parameters)
            shutil.copy2(model_path, folder / 'pipeline.joblib')
            shutil.copy2(model_path.parent / 'classifier.joblib', folder / 'classifier.joblib')
            write_json(folder / 'provenance.json', provenance | {'test_loaded': True, 'test_used_for_selection': False})
            error_summary = errors(frame, scores, lock['threshold'], folder)
            write_json(folder / 'error_summary.json', error_summary)
            figures(frame.is_phishing, scores, lock['threshold'], folder)
            text = ('# Evaluación final del candidato congelado\n\n'
                    f"Candidato {lock['id']}, umbral {lock['threshold']}; MLflow {run_id}.\n"
                    f"Fecha UTC: {datetime.now(timezone.utc).isoformat()}.\n\n"
                    + table([{'partition': 'validation', **lock['validation']}, {'partition': 'test', **result}],
                            ['partition', 'accuracy', 'precision', 'recall', 'f1', 'ap', 'tn', 'fp', 'fn', 'tp', 'fpr', 'fnr'])
                    + '\n\nSin reajuste ni selección sobre test. No comparar estas cifras con el baseline de validation '
                      'como si fueran la misma partición. Test histórico no es universalmente inédito; '
                      'continúa pendiente la validación externa. No se promueve ningún modelo.\n')
            (folder / 'report.md').write_text(text, encoding='utf-8')
            tracker.metrics({'test': result, 'fit_seconds': 0})
            write_json(folder / 'status.json', {'status': 'completed', 'run_id': run_id,
                                               'test_used_for_selection': False})
            tracker.artifacts(folder)
            print(folder)
            return result
        except BaseException:
            (folder / 'exception.txt').write_text(traceback.format_exc(), encoding='utf-8')
            write_json(folder / 'status.json', {'status': 'failed', 'run_id': run_id})
            tracker.artifacts(folder)
            raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--campaign', required=True)
    args = parser.parse_args()
    evaluate_final(resolve_campaign(args.campaign))
