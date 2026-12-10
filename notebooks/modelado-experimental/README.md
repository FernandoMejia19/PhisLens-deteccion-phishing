# Modelado experimental de PhisLens

Esta carpeta contiene la primera preparación experimental y los modelos iniciales en español. Los datasets
maestros permanecen sin cambios en `notebooks/dataset-maestro/processed`.

## Ejecución reproducible

```powershell
& .\.venv\Scripts\python.exe notebooks\modelado-experimental\prepare_experiments.py
& .\.venv\Scripts\python.exe notebooks\modelado-experimental\run_experiments.py
& .\.venv\Scripts\python.exe notebooks\modelado-experimental\build_report_notebook.py
```

## Organización

- `splits/`: particiones completas y asignaciones por `related_group_id`.
- `artifacts/`: pipelines Joblib seleccionados y metadatos con hashes.
- `reports/metrics/`: métricas por candidato, clase y matrices de confusión.
- `reports/error_analysis/`: predicciones, errores y resultados por fuente/canal.
- `reports/figures/`: comparaciones y matrices visuales.
- `reports/README.md`: resumen metodológico y decisiones.
- `reports/03_resultados_modelos.ipynb`: cuaderno ejecutado con el análisis completo.

La semilla es 42. Ningún identificador, fuente, etiqueta original, fecha o grupo entra como predictor. El test
se reserva hasta seleccionar el candidato mediante validación.
