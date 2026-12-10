from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
AUDIT_ROOT = ROOT / "notebooks" / "modelado-experimental" / "auditoria-post-experimental"


def test_audit_is_separate_and_contains_no_training_call() -> None:
    script = (AUDIT_ROOT / "run_audit.py").read_text(encoding="utf-8")
    assert ".fit(" not in script
    assert "EXPERIMENT_ROOT / \"artifacts\"" in script
    assert "RESULTS_ROOT" in script


def test_audit_reproduces_binary_metrics_and_confusion() -> None:
    summary = json.loads(
        (AUDIT_ROOT / "resultados" / "resumen_auditoria.json").read_text(encoding="utf-8")
    )
    assert summary["binary_confusion"] == {"tn": 249, "fp": 12, "fn": 43, "tp": 899}
    metrics = summary["binary_metrics_recomputed"]
    assert abs(metrics["accuracy"] - 0.9542809642560266) < 1e-12
    assert abs(metrics["pr_auc"] - 0.9966948472371417) < 1e-12


def test_audit_checks_have_no_failures() -> None:
    checks = pd.read_csv(AUDIT_ROOT / "resultados" / "verificaciones.csv")
    assert "FAIL" not in set(checks["estado"])
    assert "WARN" in set(checks["estado"])
    assert (checks["estado"] == "PASS").sum() >= 10


def test_audit_report_separates_decision_and_limitations() -> None:
    report = (AUDIT_ROOT / "INFORME_AUDITORIA.md").read_text(encoding="utf-8")
    for heading in (
        "## Resumen ejecutivo",
        "## Hallazgos confirmados",
        "## Análisis de falsos negativos",
        "## Generalización y sesgos",
        "## Limitaciones",
        "## Recomendaciones priorizadas",
        "## Decisión técnica",
    ):
        assert heading in report
    assert "Requiere nueva experimentación" in report

