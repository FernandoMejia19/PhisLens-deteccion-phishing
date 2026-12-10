# Auditoría posterior a la fase experimental

Esta carpeta contiene una auditoría de solo lectura sobre los splits, modelos y resultados de
`notebooks/modelado-experimental`. No modifica los datasets, las etiquetas, las particiones ni los Joblib, y no
entrena modelos.

## Documentos principales

- `INFORME_AUDITORIA.md`: hallazgos, limitaciones, riesgos y decisión técnica.
- `TRAZABILIDAD.md`: entradas revisadas, método y relación de salidas.
- `run_audit.py`: reproducción de métricas y análisis descriptivo.
- `resultados/`: verificaciones y tablas calculadas.
- `figuras/`: gráficos derivados de los resultados de test existentes.

## Reproducción

Desde la raíz del proyecto:

```powershell
.\.venv\Scripts\python.exe notebooks\modelado-experimental\auditoria-post-experimental\run_audit.py
```

El script carga los pipelines guardados y ejecuta `predict` sobre los tests existentes. No contiene llamadas a
`fit`, no vuelve a dividir datos y solo escribe dentro de esta carpeta.

