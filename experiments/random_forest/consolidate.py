"""Read-only consolidation of the frozen B3/RF-012 campaign; no model fit or test load."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from mlflow.tracking import MlflowClient

from .config import B3, HOME, SPLITS
from .data import read_json, sha256, write_json

CAMPAIGN = HOME / 'extended_campaigns/20261219T134600Z-0df05465'
OUT = HOME / 'consolidation/20261219'


def describe_errors(error_dir: Path, validation: pd.DataFrame) -> dict:
    result = {}
    for kind, label in [('false_positives', 0), ('false_negatives', 1)]:
        errors = pd.read_csv(error_dir / f'{kind}.csv')
        lengths = errors.message_length
        result[kind] = {
            'count': len(errors),
            'length_median': float(lengths.median()),
            'length_q25': float(lengths.quantile(.25)),
            'length_q75': float(lengths.quantile(.75)),
            'long_over_312': int(lengths.gt(312).sum()),
            'probability_median': float(errors.candidate_probability.median()),
            'probability_q25': float(errors.candidate_probability.quantile(.25)),
            'probability_q75': float(errors.candidate_probability.quantile(.75)),
            'near_threshold_040_060': int(errors.candidate_probability.between(.4, .6).sum()),
            'by_source_channel': {f'{source}/{channel}': int(count)
                                  for (source, channel), count in
                                  errors.groupby(['source_dataset', 'channel']).size().items()},
            'lexical_top_10': pd.read_csv(error_dir / f'{kind}_lexical.csv').head(10).to_dict('records'),
        }
        label_frame = validation.loc[validation.is_phishing.eq(label)]
        bins = [0, 100, 312, 600, 1200, np.inf]
        names = ['≤100', '101–312', '313–600', '601–1200', '>1200']
        numerator = pd.cut(lengths, bins=bins, labels=names, include_lowest=True).value_counts().reindex(names, fill_value=0)
        denominator = pd.cut(label_frame.message_length, bins=bins, labels=names, include_lowest=True).value_counts().reindex(names, fill_value=0)
        result[kind]['length_bins'] = [
            {'bin': name, 'errors': int(numerator[name]), 'class_records': int(denominator[name]),
             'rate': float(numerator[name] / denominator[name]) if denominator[name] else None}
            for name in names]
    return result


def charts(out: Path, diagnosis: dict, folds: pd.DataFrame, campaign_rows: list[dict]) -> None:
    out.mkdir(parents=True, exist_ok=True)
    chosen = {'B3': (19, 20), 'RF-010': (16, 21), 'RF-012': (16, 17), 'RF-015': (19, 15)}
    fig, ax = plt.subplots(figsize=(8, 4.4))
    x = np.arange(len(chosen)); width = .35
    ax.bar(x-width/2, [v[0] for v in chosen.values()], width, label='Falsos positivos')
    ax.bar(x+width/2, [v[1] for v in chosen.values()], width, label='Falsos negativos')
    ax.set(xticks=x, xticklabels=list(chosen), ylabel='Mensajes', title='Errores en validation original')
    ax.legend(); fig.tight_layout(); fig.savefig(out/'comparacion_fp_fn.png', dpi=160); plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.4))
    for name, label in [('B3','B3'), ('RF-010','RF-010'), ('new_best','RF-012')]:
        subset = folds.loc[folds.model.eq(name)].sort_values('fold')
        ax.plot(subset.fold, subset.f1, marker='o', label=label)
    ax.set(xticks=[0,1,2], xlabel='Fold agrupado', ylabel='F1', title='Mismas particiones en train')
    ax.legend(); fig.tight_layout(); fig.savefig(out/'f1_por_fold.png', dpi=160); plt.close(fig)

    fig, axes = plt.subplots(2, 1, figsize=(8.5, 7), sharex=True)
    for ax, kind, title, color in [
        (axes[0], 'false_positives', 'FP entre mensajes legítimos', 'steelblue'),
        (axes[1], 'false_negatives', 'FN entre mensajes phishing', 'darkorange'),
    ]:
        bins = diagnosis[kind]['length_bins']
        values = [100*v['rate'] if v['rate'] is not None else 0 for v in bins]
        bars = ax.bar(range(len(bins)), values, color=color)
        for bar, item in zip(bars, bins):
            ax.text(bar.get_x()+bar.get_width()/2, bar.get_height()+1,
                    f"{item['errors']}/{item['class_records']}", ha='center', fontsize=9)
        ax.set(ylabel='Tasa de error (%)', title=title, ylim=(0, max(20, max(values)*1.18)))
    axes[1].set(xticks=range(len(bins)), xticklabels=[v['bin'] for v in bins],
                xlabel='Longitud del mensaje (caracteres)')
    fig.suptitle('RF-012 en validation; etiquetas = errores / registros de la clase')
    fig.tight_layout(); fig.savefig(out/'errores_por_longitud.png', dpi=160); plt.close(fig)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    provenance = read_json(CAMPAIGN/'provenance.json')
    lock = read_json(HOME.parent.parent/'notebooks/modelado-experimental/validacion-externa/candidate/candidate_lock.json')
    experiment = read_json(CAMPAIGN/'RF-012/features_005/experiment.json')
    history = read_json(CAMPAIGN/'historical_mlflow_audit.json')
    models = {'B3': B3, 'RF-012': CAMPAIGN/'RF-012/features_005/pipeline.joblib'}
    expected = {'B3': lock['artifact_sha256'], 'RF-012': experiment['model_sha256']}
    for name, path in models.items():
        if sha256(path) != expected[name]: raise ValueError(f'Hash de {name} distinto al congelado')
    for split in ('train','validation','test'):
        if sha256(SPLITS/f'{split}.csv') != provenance['hashes'][split]:
            raise ValueError(f'Hash de {split} distinto al de la campaña')
    client = MlflowClient(tracking_uri='sqlite:///' + (HOME/'mlflow.db').as_posix())
    ids = {'B3': history['RF-001']['run_id'], 'RF-012': experiment['run_id']}
    runs = {name: client.get_run(run_id) for name, run_id in ids.items()}
    if any(run.info.status != 'FINISHED' for run in runs.values()):
        raise ValueError('Run de MLflow sin terminar')
    if abs(runs['RF-012'].data.metrics['validation_f1'] - experiment['validation']['f1']) > 1e-12:
        raise ValueError('F1 del candidato difiere de MLflow')
    manifest = {'status':'frozen_verified', 'campaign':CAMPAIGN.name,
                'threshold':0.5, 'artifacts':{name:{'path':str(path.resolve()),'sha256':expected[name],
                                                 'mlflow_run_id':ids[name],
                                                 'mlflow_experiment_id':runs[name].info.experiment_id}
                                          for name,path in models.items()},
                'b3_rf_parameters': history['RF-001']['parameters'],
                'rf012_rf_parameters': experiment['rf_params'],
                'b3_feature_config':{'word_tfidf':lock['word_tfidf'],
                                     'char_tfidf':lock['char_tfidf'],
                                     'selector':lock['selector'],
                                     'model_input_columns':lock['model_input_columns']},
                'rf012_feature_config':experiment['feature_config'],
                'b3_validation':history['RF-001']['validation'],
                'rf012_validation':experiment['validation'],
                'dataset_hashes':provenance['hashes'],
                'split_counts':provenance['split_counts'],
                'versions':provenance['versions'] | {'python':provenance['python']},
                'test_loaded':False}
    write_json(OUT/'freeze_manifest.json', manifest)
    validation = pd.read_csv(SPLITS/'validation.csv', low_memory=False)
    error_dir = CAMPAIGN/'RF-012/features_005/errors'
    diagnosis = describe_errors(error_dir, validation)
    diagnosis['paired_vs_b3'] = read_json(error_dir/'paired_statistics.json')
    diagnosis['validation_records'] = len(validation)
    diagnosis['source_channel_counts'] = {f'{s}/{c}':int(n) for (s,c),n in
        validation.groupby(['source_dataset','channel']).size().items()}
    write_json(OUT/'error_diagnostics.json', diagnosis)
    folds = pd.read_csv(CAMPAIGN/'RF-016/fold_metrics.csv')
    rows = read_json(CAMPAIGN/'progress.json')
    charts(OUT, diagnosis, folds, rows)
    print(OUT.resolve())


if __name__ == '__main__': main()
