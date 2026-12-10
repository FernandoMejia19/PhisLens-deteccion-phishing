# Generalización y robustez del detector binario

Esta fase evalúa transferencia entre fuentes, representaciones para mensajes extensos y dependencia de marcadores de
dataset. No modifica el dataset maestro, los splits originales, los modelos anteriores ni la integración FastAPI.

## Protocolo

- Experimento A: SpaPhish y SpearPhishMX se usan por turno como fuentes completamente externas al ajuste.
- Experimentos B y C: se ajustan con el train binario original y se evalúan con validation original.
- B y C no cargan el test original para ajustar ni seleccionar candidatos; solo registran su hash.
- A usa cada fuente completa desde el maestro. Sus holdouts pueden contener registros de los splits históricos, pero
  emplean configuración fija y no intervienen en la selección del candidato.
- La clase positiva es `is_phishing=1` y PR se resume con Average Precision.
- Todos los TF-IDF, normalizadores y selectores viven dentro del pipeline y se ajustan con el conjunto de entrenamiento.

## Ejecución

Desde la raíz del proyecto:

```powershell
.\.venv\Scripts\python.exe notebooks\modelado-experimental\robustez-generalizacion\run_experiments.py
.\.venv\Scripts\python.exe notebooks\modelado-experimental\robustez-generalizacion\build_report_notebook.py
```

Los resultados se guardan únicamente dentro de esta carpeta. El informe técnico y el notebook ejecutado están en
`reportes/`.

