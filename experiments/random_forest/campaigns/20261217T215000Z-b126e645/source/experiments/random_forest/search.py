from itertools import combinations


def initial_specs():
    return [
        (1, {}, 'Reproducir B3 con representación y semilla originales.'),
        (2, {'max_depth': 20}, 'Limitar profundidad de 35 a 20 puede reducir ajuste a peculiaridades del corpus.'),
        (2, {'min_samples_split': 8}, 'Exigir 8 registros para dividir puede eliminar ramas poco sustentadas.'),
        (2, {'min_samples_leaf': 4}, 'Duplicar el mínimo de hoja de 2 a 4 puede suavizar probabilidades espurias.'),
        (3, {'n_estimators': 450}, 'Aumentar árboles de 300 a 450 puede reducir variabilidad del ensemble.'),
        (3, {'max_features': 0.1}, 'Evaluar 10% de variables por división cambia diversidad frente a sqrt.'),
        (3, {'bootstrap': False}, 'Quitar remuestreo permite medir el aporte de diversidad de bootstrap.'),
        (4, {'class_weight': None}, 'Quitar pesos mide si el equilibrio por árbol favorece falsos positivos.'),
        (4, {'class_weight': 'balanced'}, 'Pesos globales frente a balanced_subsample pueden estabilizar divisiones.'),
    ]


def assess(row, baseline, config):
    value, reference = row['validation'], baseline['validation']
    gap = row['train']['f1'] - value['f1']
    base_gap = baseline['train']['f1'] - reference['f1']
    reasons = []
    for failed, reason in [
        (value['recall'] < reference['recall'] - config.recall_drop, 'recall por debajo del piso'),
        (value['f1'] < reference['f1'] - config.f1_drop, 'F1 por debajo del piso'),
        (value['precision'] < reference['precision'], 'precision inferior a B3'),
        (gap > config.max_gap or gap > base_gap + config.gap_increase, 'brecha train-validation excesiva'),
        (reference['fp'] - value['fp'] < config.min_fp_reduction, 'reducción de FP insuficiente'),
    ]:
        if failed:
            reasons.append(reason)
    return {'eligible': not reasons, 'reasons': reasons, 'f1_gap': gap,
            'delta': {key: value[key] - reference[key] for key in value}}


def rank(row):
    m = row['validation']
    return (m['fp'], -m['precision'], -m['recall'], -m['f1'], row['id'])


def combinations_from_evidence(rows, baseline, config):
    winners = sorted([r for r in rows if r['phase'] in (2, 3, 4)
                      and assess(r, baseline, config)['eligible']], key=rank)
    seen = set()
    for left, right in combinations(winners, 2):
        if set(left['changes']) & set(right['changes']):
            continue
        changes = left['changes'] | right['changes']
        signature = repr(sorted(changes.items()))
        if signature in seen:
            continue
        seen.add(signature)
        yield (5, changes, f"Combinar únicamente mejoras elegibles de {left['id']} y {right['id']}; "
               'la interacción puede ayudar o revertir las mejoras individuales.')
        if len(seen) == 2:
            break


def phase_evidence(rows):
    return [{'id': r['id'], 'changes': r['changes'], 'decision': r['decision'],
             'delta': {k: r['assessment']['delta'][k] for k in ('fp', 'fn', 'precision', 'recall', 'f1')}}
            for r in rows]
