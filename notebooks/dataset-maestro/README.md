# Dataset maestro de PhisLens

Esta carpeta integra las fuentes de correo y SMS sin modificar los archivos originales. La estructura se adapta
al repositorio existente: los datasets fuente siguen bajo `notebooks/data` y `notebooks/datasets-phishing-es`,
mientras que aquí sólo viven el pipeline y sus resultados derivados.

## Resultados principales

| Archivo | Propósito |
|---|---|
| `processed/phishing_master.csv` | Maestro completo, incluidos registros provisionales para trazabilidad |
| `processed/phishing_master_binary.csv` | Detección binaria con fuentes y etiquetas verificadas |
| `processed/phishing_master_types.csv` | Clasificación de modalidad, sólo phishing con tipo conocido y verificado |
| `processed/data_dictionary.csv` | Diccionario y uso recomendado de cada variable |
| `processed/label_mapping.csv` | Correspondencias entre etiquetas originales y normalizadas |
| `processed/manifest.json` | Métricas resumidas y control reproducible |

Los informes están en `reports/`. `dataset_inventory.md` documenta las diez fuentes candidatas con columnas,
tipos, nulos, duplicados, etiquetas, procedencia y licencia. `dataset_quality_report.md` resume distribuciones,
duplicados, similitud, conflictos y sesgos. Los registros que no se integraron se justifican en
`intermediate/excluded_records.csv`.

El cuaderno ejecutado `01_analisis_dataset_maestro.ipynb` presenta visualmente la composición, calidad, esquema,
riesgos de fuga y flujo recomendado antes del entrenamiento. Se regenera con `build_analysis_notebook.py`.

La actualización exclusiva en español se construye con `build_spanish_dataset.py`. Sus resultados usan el sufijo
`_es` y no sobrescriben el maestro multilingüe. `02_analisis_dataset_es.ipynb` explica el filtro de contenido,
las exclusiones y la suficiencia de datos para las dos tareas.

## Criterios metodológicos

- `unknown` no se transforma en `generic_phishing`.
- Spam comercial no se trata automáticamente como phishing.
- El canal (`email` o `sms`) no determina por sí solo la modalidad.
- La copia de 50 mil correos se excluye porque sólo cambia el formato de fin de línea.
- El corpus SpaPhish procesado sustituye al CSV original dentro del maestro para no duplicar observaciones.
- Los datos con licencia o procedencia pendiente permanecen como `provisional` y no pasan a los archivos de entrenamiento.
- Los duplicados se agrupan, pero no se eliminan automáticamente.
- No se realizaron particiones definitivas, balanceo, SMOTE ni entrenamiento.

## Reproducción

Desde la raíz del proyecto:

```powershell
& .\.venv\Scripts\python.exe notebooks\dataset-maestro\build_dataset.py
& .\.venv\Scripts\python.exe notebooks\dataset-maestro\build_analysis_notebook.py
& .\.venv\Scripts\python.exe notebooks\dataset-maestro\build_spanish_dataset.py
& .\.venv\Scripts\python.exe notebooks\dataset-maestro\build_spanish_analysis_notebook.py
```

El comando vuelve a crear inventarios, CSV procesados, métricas, tablas y gráficos. Los archivos fuente no se
sobrescriben.

## Uso posterior

Para el modelo binario, comenzar con `subject`, `message` y las variables estructurales. Para modalidad, usar
`phishing_master_types.csv`. Las futuras particiones deben mantener juntos `exact_group_id` y
`related_group_id`; además conviene reservar una fuente completa como evaluación externa.

No usar como predictores `source_dataset`, identificadores, rutas, licencia, etiqueta original, estado de
etiqueta, grupos ni advertencias de calidad.
