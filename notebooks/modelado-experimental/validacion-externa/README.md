# Validación externa de B3

Estado: **pendiente de corpus externo independiente**.

La preparación pareada de B3 y RF-012 se describe en
`experiments/random_forest/consolidation/20261219/PREPARACION_VALIDACION_EXTERNA.md`.
`evaluate_external_pair.py` verifica primero esquema, evidencia, duplicados,
clases y mínimos predefinidos; con la plantilla vacía devuelve `pending` sin
cargar modelos. Su carpeta predeterminada `resultados-pareados/` está excluida
de Git. No declara validación externa mientras falten registros verificados.

Esta carpeta congela el candidato B3 y prepara una evaluación reproducible sin entrenamiento, ajuste de umbral ni
modificación de los modelos anteriores.

## Archivos principales

- `candidate/candidate_lock.json`: hash, versiones, columnas y transformaciones congeladas.
- `candidate/compatibility_checks.csv`: compatibilidad entre preparación de entrenamiento e inferencia.
- `esquema/corpus_external_template.csv`: plantilla vacía, sin registros inventados.
- `esquema/external_corpus.schema.json`: esquema formal.
- `audit_external.py`: auditoría de esquema, evidencia e independencia sin cargar B3.
- `evaluate_external.py`: validación, duplicados, inferencia y métricas.
- `PROTOCOLO_OCR.md`: comparación de texto original y OCR.
- `reportes/INFORME_TECNICO.md`: estado, procedimiento y criterios de aceptación.

## Preparación del corpus

1. Copiar la plantilla a una ubicación de trabajo fuera de `esquema/`.
2. Incorporar solo registros reales con etiqueta verificada.
3. Conservar ambas clases y fuentes que no formen parte del corpus maestro.
4. Para OCR, registrar texto original y salida OCR sin corrección manual.
5. No incluir nombres de fuente, canal, ID o etiqueta dentro del texto para ayudar al modelo.

Los registros `pending`, `ambiguous` y `rejected` conservan `verified_label` vacío. Solo `verified` con etiqueta 0/1
puede ser elegible para una evaluación futura.

## Auditar sin modelo

```powershell
.\.venv\Scripts\python.exe notebooks\modelado-experimental\validacion-externa\audit_external.py `
  --input C:\ruta\corpus_piloto.csv `
  --output C:\ruta\salida_auditoria `
  --evidence-root C:\ruta\evidencias_privadas
```

Este comando no importa el cargador del candidato, no abre el Joblib y no genera predicciones ni métricas. Las
referencias de captura deben ser rutas relativas dentro de `--evidence-root`.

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

El procedimiento de evaluación usa exclusivamente los registros elegibles y se detiene si faltan ambas clases o si
detecta duplicados internos o coincidencias exactas/relacionadas con el corpus maestro. El umbral permanece en 0,5.

## Limitación de la auditoría de duplicados

La auditoría identifica coincidencias exactas y coincidencias normalizadas por URLs, correos, teléfonos y números. No
garantiza detectar paráfrasis o reescrituras semánticas. La procedencia debe revisarse además de forma documental.

