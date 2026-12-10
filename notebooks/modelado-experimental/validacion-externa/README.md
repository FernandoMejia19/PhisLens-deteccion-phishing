# Validación externa de B3

Estado: **pendiente de corpus externo independiente**.

Esta carpeta congela el candidato B3 y prepara una evaluación reproducible sin entrenamiento, ajuste de umbral ni
modificación de los modelos anteriores.

## Archivos principales

- `candidate/candidate_lock.json`: hash, versiones, columnas y transformaciones congeladas.
- `candidate/compatibility_checks.csv`: compatibilidad entre preparación de entrenamiento e inferencia.
- `esquema/corpus_external_template.csv`: plantilla vacía, sin registros inventados.
- `esquema/external_corpus.schema.json`: esquema formal.
- `evaluate_external.py`: validación, duplicados, inferencia y métricas.
- `PROTOCOLO_OCR.md`: comparación de texto original y OCR.
- `reportes/INFORME_TECNICO.md`: estado, procedimiento y criterios de aceptación.

## Preparación del corpus

1. Copiar la plantilla a una ubicación de trabajo fuera de `esquema/`.
2. Incorporar solo registros reales con etiqueta verificada.
3. Conservar ambas clases y fuentes que no formen parte del corpus maestro.
4. Para OCR, registrar texto original y salida OCR sin corrección manual.
5. No incluir nombres de fuente, canal, ID o etiqueta dentro del texto para ayudar al modelo.

## Congelar y comprobar B3

```powershell
.\.venv\Scripts\python.exe notebooks\modelado-experimental\validacion-externa\freeze_candidate.py
```

## Evaluar

```powershell
.\.venv\Scripts\python.exe notebooks\modelado-experimental\validacion-externa\evaluate_external.py `
  --input C:\ruta\corpus_externo.csv `
  --output notebooks\modelado-experimental\validacion-externa\resultados
```

El procedimiento se detiene si faltan columnas, etiquetas verificadas, alguna clase, o si detecta duplicados internos
o coincidencias exactas/relacionadas con el corpus de entrenamiento. El umbral permanece en 0,5.

## Limitación de la auditoría de duplicados

La auditoría identifica coincidencias exactas y coincidencias normalizadas por URLs, correos, teléfonos y números. No
garantiza detectar paráfrasis o reescrituras semánticas. La procedencia debe revisarse además de forma documental.

