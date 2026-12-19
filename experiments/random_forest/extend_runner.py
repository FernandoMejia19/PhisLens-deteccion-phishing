"""Second bounded RF campaign. All tuning and cross-validation use train/validation only."""
from __future__ import annotations

import argparse
import json
import shutil
import time
import traceback
import uuid
from datetime import datetime, timezone
from pathlib import Path

import joblib
import mlflow
import numpy as np
import pandas as pd
from mlflow.tracking import MlflowClient
from sklearn.model_selection import StratifiedGroupKFold

from .config import HOME, ROOT
from .data import audit, read_json, sha256, write_json
from .evaluator import metrics, predict_scores
from .extended_analysis import error_artifacts, paired, threshold_curve
from .original import feature_config, inputs, new_model
from .report_generator import figures, table

PREVIOUS = HOME / 'campaigns/20261217T215104Z-f6ded687'
PHASES = {'RF-011': 'tree_complexity', 'RF-012': 'forest_diversity',
          'RF-013': 'class_weight_criterion', 'RF-014': 'thresholds',
          'RF-015': 'combinations', 'RF-016': 'grouped_cv'}


def mlflow_history(client, previous, folder):
    """Recover source parameters, confusion and probabilities from MLflow, not copied JSON."""
    rows = read_json(previous / 'comparisons/experiments_summary.json')
    selected = {r['id']: r for r in rows if r['id'] in ('RF-001', 'RF-010')}
    if set(selected) != {'RF-001', 'RF-010'}:
        raise ValueError('Faltan B3 o RF-010 en la campaña anterior')
    records, scores = {}, {}
    for label, row in selected.items():
        run = client.get_run(row['run_id'])
        if run.info.status != 'FINISHED':
            raise ValueError('Run previo incompleto')
        params = {k: json.loads(v) for k, v in run.data.params.items() if k.startswith('rf_') or k == 'threshold'}
        expected = {'rf_' + k: v for k, v in row['rf_params'].items()}
        expected['threshold'] = row['threshold']
        if params != expected:
            raise ValueError('Parámetros MLflow difieren del reporte previo')
        previous_npz = previous / 'reports' / label / 'probabilities.npz'
        with np.load(previous_npz) as data:
            scores[label] = {s: data[s].copy() for s in ('train', 'validation')}
        for key in ('tn', 'fp', 'fn', 'tp', 'precision', 'recall', 'f1'):
            if abs(run.data.metrics['validation_' + key] - row['validation'][key]) > 1e-12:
                raise ValueError(f'Métrica MLflow inconsistente: {label} {key}')
        records[label] = {'run_id': row['run_id'], 'parameters': params,
                          'hypothesis': row['hypothesis'],
                          'validation_confusion': [[int(row['validation']['tn']), int(row['validation']['fp'])],
                                                   [int(row['validation']['fn']), int(row['validation']['tp'])]],
                          'validation': row['validation'], 'train': row['train']}
    changed = {k: [records['RF-001']['parameters'][k], records['RF-010']['parameters'][k]]
               for k in records['RF-001']['parameters']
               if records['RF-001']['parameters'][k] != records['RF-010']['parameters'][k]}
    records['changed_parameters'] = changed
    write_json(folder / 'historical_mlflow_audit.json', records)
    return records, scores


def eligible(candidate, baseline, old_candidate):
    m, b = candidate['validation'], baseline['validation']
    reasons = []
    if m['fp'] >= b['fp']: reasons.append('FP no disminuyen frente a B3')
    if m['fn'] > b['fn']: reasons.append('FN aumentan frente a B3')
    if m['precision'] < b['precision']: reasons.append('precision cae frente a B3')
    if m['recall'] < b['recall'] - .005: reasons.append('recall cae más de 0.005')
    if m['f1'] < b['f1']: reasons.append('F1 cae frente a B3')
    gap = candidate['train']['f1'] - m['f1']
    if gap > .05 or gap > (baseline['train']['f1'] - b['f1']) + .01:
        reasons.append('brecha train-validation excesiva')
    # A new candidate should actually improve one error count beyond old RF-010,
    # or eliminate its extra FN, to motivate another selection.
    if m['fp'] >= old_candidate['validation']['fp'] and m['fn'] >= old_candidate['validation']['fn']:
        reasons.append('sin mejora de errores frente a RF-010')
    return not reasons, reasons


def start_campaign(previous=PREVIOUS, max_models=10, n_jobs=2, cv_folds=3, max_seconds=1800):
    if max_models < 1 or n_jobs < 1 or cv_folds < 2 or max_seconds <= 0:
        raise ValueError('Límites inválidos')
    campaign_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid.uuid4().hex[:8]
    folder = HOME / 'extended_campaigns' / campaign_id
    folder.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    tracker_uri = read_json(previous / 'status.json')['tracking_uri']
    mlflow.set_tracking_uri(tracker_uri)
    client = MlflowClient(tracking_uri=tracker_uri)
    completed = []
    write_json(folder / 'config.json', {'max_models': max_models, 'n_jobs': n_jobs,
                                       'cv_folds': cv_folds, 'max_seconds': max_seconds,
                                       'previous_campaign': previous.name, 'tracking_uri': tracker_uri})
    try:
        frames, provenance = audit()
        write_json(folder / 'provenance.json', provenance | {'campaign': campaign_id})
        history, old_scores = mlflow_history(client, previous, folder)
        y = {s: f.is_phishing.to_numpy(dtype=int) for s, f in frames.items()}
        x = {s: inputs(f) for s, f in frames.items()}
        baseline = {'train': metrics(y['train'], old_scores['RF-001']['train'], .5),
                    'validation': metrics(y['validation'], old_scores['RF-001']['validation'], .5)}
        rf010 = {'train': metrics(y['train'], old_scores['RF-010']['train'], .5),
                 'validation': metrics(y['validation'], old_scores['RF-010']['validation'], .5)}
        for name, value in [('RF-001', baseline), ('RF-010', rf010)]:
            for key in ('tn', 'fp', 'fn', 'tp'):
                if value['validation'][key] != history[name]['validation'][key]:
                    raise ValueError('La matriz recuperada no coincide con las probabilidades')
        old_pair = paired(y['validation'], frames['validation'].related_group_id,
                          old_scores['RF-001']['validation'], old_scores['RF-010']['validation'])
        write_json(folder / 'historical_paired_statistics.json', old_pair)
        rows = []
        all_scores = {'RF-001': old_scores['RF-001'], 'RF-010': old_scores['RF-010']}
        specs = [
            ('RF-011', 'depth_25', {'max_depth': 25, 'min_samples_split': 8, 'bootstrap': False},
             'Partir de RF-010 y limitar profundidad a 25; comprobar si reduce ajuste sin elevar FN.'),
            ('RF-011', 'leaf_1', {'min_samples_leaf': 1, 'min_samples_split': 8, 'bootstrap': False},
             'Partir de RF-010 y permitir hojas de uno; podría recuperar FN, con riesgo de FP.'),
            ('RF-011', 'split_4', {'min_samples_split': 4, 'bootstrap': False},
             'Valor intermedio entre 2 y 8 con bootstrap desactivado para explorar el compromiso.'),
            ('RF-012', 'features_005', {'max_features': .05, 'min_samples_split': 8, 'bootstrap': False},
             'Menos variables por división puede diversificar árboles; comprobar FP y FN.'),
            ('RF-012', 'trees_200', {'n_estimators': 200, 'min_samples_split': 8, 'bootstrap': False},
             'Menos árboles puede mostrar si 300 estabilizan el comportamiento.'),
            ('RF-012', 'sample_080', {'max_samples': .8, 'min_samples_split': 8},
             'Con bootstrap activo y split=8, muestrear 80% por árbol mide estabilidad de remuestreo.'),
            ('RF-013', 'weight_none', {'class_weight': None, 'min_samples_split': 8, 'bootstrap': False},
             'Sin pesos con bootstrap desactivado; medir si se reducen FP sin elevar FN.'),
            ('RF-013', 'criterion_entropy', {'criterion': 'entropy', 'min_samples_split': 8, 'bootstrap': False},
             'Cambiar impureza Gini por entropía manteniendo RF-010; comprobar errores.'),
        ]
        # Logs every fit separately; previous run names are preserved under another campaign tag.
        for group, variant, changes, hypothesis in specs:
            if len(rows) >= max_models or time.perf_counter() - started > max_seconds:
                break
            run_name = f'{group}_{variant}'
            destination = folder / group / variant
            destination.mkdir(parents=True, exist_ok=False)
            write_json(destination / 'prior_evidence.json', rows)
            experiment_name = 'PhisLens_RF_Extended_' + PHASES[group]
            experiment = client.get_experiment_by_name(experiment_name)
            if experiment is None:
                experiment_id = client.create_experiment(experiment_name,
                    artifact_location=(HOME / 'mlartifacts' / experiment_name).resolve().as_uri())
            else:
                experiment_id = experiment.experiment_id
            print(run_name, changes, flush=True)
            with mlflow.start_run(experiment_id=experiment_id, run_name=run_name,
                                  tags={'campaign': campaign_id, 'group': group,
                                        'test_used_for_selection': 'false'}) as active:
                model = new_model(changes, n_jobs)
                classifier_params = model.named_steps['classifier'].get_params()
                mlflow.log_params({'rf_' + k: json.dumps(v, default=str) for k, v in classifier_params.items()})
                mlflow.log_params({'hypothesis': hypothesis, 'dataset_sha256': provenance['hashes']['master'],
                                   'train_sha256': provenance['hashes']['train'],
                                   'validation_sha256': provenance['hashes']['validation'],
                                   'seed': '42', 'threshold': '.5', 'previous_candidate': 'RF-010'})
                begin = time.perf_counter(); model.fit(x['train'], y['train']); fit_seconds = time.perf_counter()-begin
                predictions = {s: predict_scores(model, x[s]) for s in ('train', 'validation')}
                scores = {s: predictions[s][0] for s in predictions}
                evaluation = {s: metrics(y[s], scores[s], .5, predictions[s][1]) for s in scores}
                row = {'group': group, 'variant': variant, 'run_id': active.info.run_id,
                       'hypothesis': hypothesis, 'changes_from_B3': changes,
                       'rf_params': classifier_params, 'feature_config': feature_config(model),
                       'train': evaluation['train'], 'validation': evaluation['validation'],
                       'fit_seconds': fit_seconds, 'model_sha256': None}
                accepted, reasons = eligible(row, baseline, rf010)
                row.update(eligible=accepted, reasons=reasons)
                joblib.dump(model, destination / 'pipeline.joblib', compress=3)
                row['model_sha256'] = sha256(destination / 'pipeline.joblib')
                np.savez_compressed(destination / 'probabilities.npz', **scores)
                error_folder = destination / 'errors'
                pair_result = error_artifacts(frames['validation'], old_scores['RF-001']['validation'],
                                              scores['validation'], .5, error_folder,
                                              private_folder=folder / 'private_messages' / group / variant)
                figures(y['validation'], scores['validation'], .5, destination)
                write_json(destination / 'experiment.json', row)
                write_json(destination / 'provenance.json', provenance)
                report = (f'# {run_name}\n\nHipótesis: {hypothesis}\n\nCambios: `{json.dumps(changes)}`. '
                          f'Fit: {fit_seconds:.3f} s. Modelo SHA-256: `{row["model_sha256"]}`.\n\n'
                          + table([{'partition': s, **evaluation[s]} for s in ('train', 'validation')],
                                  ['partition','precision','recall','f1','ap','tn','fp','fn','tp','fpr','fnr'])
                          + '\n\nComparación pareada con B3 en `errors/paired_statistics.json`. '
                            'Los CSV de mensajes completos están solo en `private_messages/` local, '
                            'excluido de Git y MLflow.\n\n'
                          + f'Decisión: {"prometedor" if accepted else "descartado"}; '
                            f'motivos: {", ".join(reasons) or "cumple criterios"}. '
                            'Siguiente paso: comparar resultados de otras fases y estabilidad agrupada.\n')
                (destination / 'report.md').write_text(report, encoding='utf-8')
                for split, values in evaluation.items():
                    mlflow.log_metrics({f'{split}_{k}': float(v) for k,v in values.items()})
                mlflow.log_metric('fit_seconds', fit_seconds)
                mlflow.log_params({'model_sha256': row['model_sha256'], 'eligible': str(accepted).lower()})
                mlflow.log_artifacts(str(destination))
                rows.append(row); all_scores[run_name] = scores
                write_json(folder / 'progress.json', rows)
        # RF-014: threshold analysis uses the existing probabilities, no fit.
        threshold_folder = folder / 'RF-014'; threshold_folder.mkdir()
        thresholds = [round(v, 2) for v in np.arange(.35, .66, .05)]
        threshold_rows = threshold_curve(y['validation'], old_scores['RF-010']['validation'], thresholds, threshold_folder)
        for item in threshold_rows:
            item['eligible'] = (item['fp'] < baseline['validation']['fp'] and
                                item['fn'] <= baseline['validation']['fn'] and
                                item['f1'] >= baseline['validation']['f1'])
        write_json(threshold_folder / 'threshold_decisions.json', threshold_rows)
        (threshold_folder / 'report.md').write_text(
            '# RF-014 — umbral de RF-010\n\nNo hay nuevo entrenamiento. '
            'Los umbrales se deciden solo en validation; el test no interviene.\n\n' +
            table(threshold_rows, ['threshold','fp','fn','precision','recall','f1','fpr','fnr','eligible']) +
            '\n\nVer `threshold_fp_fn.png` y las curvas Precision-Recall existentes del modelo.\n', encoding='utf-8')
        experiment_name = 'PhisLens_RF_Extended_thresholds'; exp = client.get_experiment_by_name(experiment_name)
        exp_id = exp.experiment_id if exp else client.create_experiment(experiment_name,
            artifact_location=(HOME / 'mlartifacts' / experiment_name).resolve().as_uri())
        with mlflow.start_run(experiment_id=exp_id, run_name='RF-014',
                              tags={'campaign': campaign_id, 'group': 'RF-014', 'test_used_for_selection':'false'}):
            mlflow.log_params({'source_run_id': history['RF-010']['run_id'], 'thresholds': json.dumps(thresholds),
                               'dataset_sha256': provenance['hashes']['master'], 'fit_seconds': '0'})
            for item in threshold_rows:
                mlflow.log_metrics({f"threshold_{str(item['threshold']).replace('.', '_')}_{k}": float(item[k])
                                    for k in ('fp','fn','precision','recall','f1','fpr','fnr')})
            mlflow.log_artifacts(str(threshold_folder))
        # RF-015: combine interventions relative to RF-010. Shared parent settings
        # are not contradictory when each intervention changes a different parameter.
        winners = sorted([r for r in rows if r['eligible']],
                         key=lambda r: (r['validation']['fp'], r['validation']['fn'], -r['validation']['f1']))
        combined = None
        parent_settings = {'bootstrap': False, 'min_samples_split': 8}
        for i, left in enumerate(winners):
            for right in winners[i+1:]:
                left_effect = {k: v for k, v in left['changes_from_B3'].items()
                               if k not in parent_settings or parent_settings[k] != v}
                right_effect = {k: v for k, v in right['changes_from_B3'].items()
                                if k not in parent_settings or parent_settings[k] != v}
                overlap = set(left_effect) & set(right_effect)
                if any(left_effect[k] != right_effect[k] for k in overlap):
                    continue
                proposed = parent_settings | left_effect | right_effect
                if proposed not in [r['changes_from_B3'] for r in rows]:
                    combined = (left, right, proposed); break
            if combined: break
        combination_folder = folder / 'RF-015'; combination_folder.mkdir()
        if combined and len(rows) < max_models and time.perf_counter()-started < max_seconds:
            left, right, changes = combined
            write_json(combination_folder / 'proposal.json', {'parents': [left['run_id'], right['run_id']],
                                                              'changes': changes, 'status': 'executed'})
            experiment_name = 'PhisLens_RF_Extended_combinations'
            exp = client.get_experiment_by_name(experiment_name)
            exp_id = exp.experiment_id if exp else client.create_experiment(experiment_name,
                artifact_location=(HOME/'mlartifacts'/experiment_name).resolve().as_uri())
            with mlflow.start_run(experiment_id=exp_id, run_name='RF-015',
                                  tags={'campaign':campaign_id,'group':'RF-015','test_used_for_selection':'false'}) as active:
                model = new_model(changes,n_jobs)
                rf_params = model.named_steps['classifier'].get_params()
                mlflow.log_params({'rf_'+k:json.dumps(v,default=str) for k,v in rf_params.items()})
                mlflow.log_params({'hypothesis':'Combinar dos intervenciones elegibles sin parámetros contradictorios',
                    'parents':json.dumps([left['run_id'],right['run_id']]), 'threshold':'0.5',
                    'dataset_sha256':provenance['hashes']['master'],'seed':'42'})
                begin=time.perf_counter(); model.fit(x['train'],y['train']); fit_seconds=time.perf_counter()-begin
                predictions={s:predict_scores(model,x[s]) for s in ('train','validation')}
                scores={s:predictions[s][0] for s in predictions}
                evaluation={s:metrics(y[s],scores[s],.5,predictions[s][1]) for s in scores}
                row={'group':'RF-015','variant':'combined','run_id':active.info.run_id,
                     'hypothesis':'Combinar dos intervenciones elegibles; medir la interacción.',
                     'changes_from_B3':changes,'rf_params':rf_params,'feature_config':feature_config(model),
                     'train':evaluation['train'],'validation':evaluation['validation'],
                     'fit_seconds':fit_seconds,'model_sha256':None}
                row['eligible'],row['reasons']=eligible(row,baseline,rf010)
                joblib.dump(model,combination_folder/'pipeline.joblib',compress=3)
                row['model_sha256']=sha256(combination_folder/'pipeline.joblib')
                np.savez_compressed(combination_folder/'probabilities.npz',**scores)
                pair_result=error_artifacts(frames['validation'],old_scores['RF-001']['validation'],
                    scores['validation'],.5,combination_folder/'errors',
                    private_folder=folder/'private_messages'/'RF-015'/'combined')
                figures(y['validation'],scores['validation'],.5,combination_folder)
                write_json(combination_folder/'experiment.json',row)
                write_json(combination_folder/'provenance.json',provenance)
                for split,values in evaluation.items():
                    mlflow.log_metrics({f'{split}_{k}':float(v) for k,v in values.items()})
                mlflow.log_metric('fit_seconds',fit_seconds)
                mlflow.log_params({'model_sha256':row['model_sha256'],'eligible':str(row['eligible']).lower()})
                rows.append(row); all_scores['RF-015']=scores; write_json(folder/'progress.json',rows)
        else:
            write_json(combination_folder / 'proposal.json', {'status': 'skipped',
                'reason': 'No two compatible eligible interventions or resource limit'})
        (combination_folder / 'report.md').write_text('# RF-015 — combinaciones\n\n' +
            json.dumps(read_json(combination_folder / 'proposal.json'), ensure_ascii=False, indent=2) +
            ('\n\n'+table([{'partition':s,**evaluation[s]} for s in ('train','validation')],
                ['partition','precision','recall','f1','fp','fn','fpr','fnr']) if combined and 'RF-015' in all_scores else
             '\n\nNo se atribuyen métricas a combinaciones no entrenadas.')+
            '\n\nDecisión: '+ ('prometedor' if combined and 'RF-015' in all_scores and row['eligible'] else 'sin mejora satisfactoria o no ejecutado')+
            '. Siguiente paso: contrastar estabilidad mediante CV agrupada.\n', encoding='utf-8')
        if 'RF-015' in all_scores:
            client.log_artifacts(row['run_id'],str(combination_folder))
            winners=sorted([r for r in rows if r['eligible']],
                           key=lambda r:(r['validation']['fp'],r['validation']['fn'],-r['validation']['f1']))
        # RF-016: predefined grouped CV on train only for B3, RF-010, and best new candidate.
        cv_folder = folder / 'RF-016'; cv_folder.mkdir()
        names = [('B3', {}), ('RF-010', {'bootstrap':False,'min_samples_split':8})]
        if winners:
            names.append(('new_best', winners[0]['changes_from_B3']))
        splitter = StratifiedGroupKFold(n_splits=cv_folds, shuffle=True, random_state=42)
        cv_rows = []
        for fold, (fit_idx, held_idx) in enumerate(splitter.split(x['train'], y['train'],
                                                               frames['train'].related_group_id)):
            fit_groups = set(frames['train'].iloc[fit_idx].related_group_id)
            held_groups = set(frames['train'].iloc[held_idx].related_group_id)
            if fit_groups & held_groups: raise ValueError('Fuga de grupos en CV')
            for name, changes in names:
                if time.perf_counter()-started > max_seconds: break
                model = new_model(changes, n_jobs)
                begin = time.perf_counter(); model.fit(x['train'].iloc[fit_idx], y['train'][fit_idx])
                scores, predict_time = predict_scores(model, x['train'].iloc[held_idx])
                result = metrics(y['train'][held_idx], scores, .5, predict_time)
                cv_rows.append({'fold': fold, 'model': name, 'fit_records': len(fit_idx),
                                'held_records': len(held_idx), 'fit_seconds': time.perf_counter()-begin, **result})
        pd.DataFrame(cv_rows).to_csv(cv_folder / 'fold_metrics.csv', index=False)
        summary = (pd.DataFrame(cv_rows).groupby('model')[['precision','recall','f1','fp','fn','fpr','fnr']]
                   .agg(['mean','std']).round(6)) if cv_rows else pd.DataFrame()
        summary.to_csv(cv_folder / 'summary.csv')
        write_json(cv_folder / 'protocol.json', {'source':'original train only','group':'related_group_id',
            'folds':cv_folds,'seed':42,'test_loaded':False,'models':names,
            'complete':len(cv_rows)==cv_folds*len(names)})
        (cv_folder / 'report.md').write_text('# RF-016 — CV agrupada\n\n'
            'StratifiedGroupKFold exclusivamente en train original. Todos los modelos usan los mismos folds. '
            'Media y desviación están en `summary.csv`; observaciones por fold en `fold_metrics.csv`. '
            'No se declara superioridad estadística con tres folds ni validation reutilizada.\n', encoding='utf-8')
        exp_name='PhisLens_RF_Extended_grouped_cv'; exp=client.get_experiment_by_name(exp_name)
        exp_id=exp.experiment_id if exp else client.create_experiment(exp_name,
            artifact_location=(HOME/'mlartifacts'/exp_name).resolve().as_uri())
        with mlflow.start_run(experiment_id=exp_id,run_name='RF-016',
                              tags={'campaign':campaign_id,'group':'RF-016','test_used_for_selection':'false'}):
            mlflow.log_params({'folds':cv_folds,'group':'related_group_id','seed':42,
                               'source':'train_only','dataset_sha256':provenance['hashes']['master']})
            for name in summary.index:
                for metric in ('precision','recall','f1','fp','fn','fpr','fnr'):
                    mlflow.log_metric(f'{name}_{metric}_mean',float(summary.loc[name,(metric,'mean')]))
                    value=summary.loc[name,(metric,'std')]
                    if pd.notna(value): mlflow.log_metric(f'{name}_{metric}_std',float(value))
            mlflow.log_artifacts(str(cv_folder))
        comparison = folder / 'comparisons'; comparison.mkdir()
        combined_rows = [{'id':r['group']+'_'+r['variant'], **r['validation'],
                          'eligible':r['eligible'], 'changes':json.dumps(r['changes_from_B3'])} for r in rows]
        pd.DataFrame(combined_rows).to_csv(comparison/'new_runs.csv',index=False)
        shutil.copy2(previous/'comparisons/experiments_summary.csv',comparison/'previous_runs.csv')
        best = winners[0] if winners else None
        report = '# Comparación extendida\n\n' + table(
            [{'id':name,**value['validation']} for name,value in [('B3',baseline),('RF-010',rf010)]]+combined_rows,
            ['id','precision','recall','f1','fp','fn','fpr','fnr'])
        report += '\n\nLa campaña anterior se conserva en `previous_runs.csv`; la nueva en `new_runs.csv`. '
        report += ('\n\nMejor intervención nueva bajo criterios: '+ best['group']+'_'+best['variant']
                   if best else '\n\nNinguna intervención nueva cumple los criterios; B3 sigue como referencia.')
        report += '\n\nCV agrupada: `RF-016/summary.csv`; diferencias pareadas: `errors/paired_statistics.json`. '
        report += 'Los intervalos sobre validation reutilizada son descriptivos y no prueban superioridad estadística.\n'
        (comparison/'comparison_report.md').write_text(report,encoding='utf-8')
        _, after = audit()
        if after['hashes'] != provenance['hashes']: raise ValueError('Entradas cambiaron durante la campaña')
        status={'status':'completed','campaign':campaign_id,'new_models':len(rows),
                'test_loaded':False,'best_new':best['group']+'_'+best['variant'] if best else None,
                'cv_complete':len(cv_rows)==cv_folds*len(names)}
        write_json(folder/'status.json',status)
        print(folder,flush=True)
        return folder
    except BaseException:
        (folder/'exception.txt').write_text(traceback.format_exc(),encoding='utf-8')
        write_json(folder/'status.json',{'status':'failed','test_loaded':False})
        raise


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--previous',type=Path,default=PREVIOUS)
    p.add_argument('--max-models',type=int,default=10)
    p.add_argument('--n-jobs',type=int,default=2)
    p.add_argument('--cv-folds',type=int,default=3)
    p.add_argument('--max-seconds',type=float,default=1800)
    a=p.parse_args()
    start_campaign(a.previous,a.max_models,a.n_jobs,a.cv_folds,a.max_seconds)


if __name__=='__main__': main()
