# Preparación de validación externa de PhisLens

Fecha: 9 de diciembre de 2026.

## Estado

**Validación externa pendiente.** El repositorio no contiene un corpus binario independiente con etiquetas verificadas.
Las imágenes de prueba OCR existentes sirven para probar extracción, pero no cumplen el esquema de validación externa
y no se usaron para producir métricas de B3.

No se entrenó ningún modelo, no se ajustó el umbral y no se modificaron B1, B3 ni los datasets existentes.

## Candidato congelado

- Candidato: `b3_word_char`.
- Artefacto: `candidate_for_external_validation.joblib`.
- SHA-256: registrado en `candidate/candidate_lock.json` y verificado antes de cada evaluación.
- Clases: 0 legítimo y 1 phishing.
- Umbral: 0,5.
- Variables antes de selección: 24.005.
- Variables seleccionadas: 2.000.
- Clasificador: Random Forest de 300 árboles, profundidad máxima 35 y semilla 42.

El Joblib permanece en la carpeta de robustez. Esta infraestructura lo carga en modo de solo lectura.

## Contrato de inferencia

El texto se construye exactamente como:

```text
ASUNTO {subject}
MENSAJE {message}
```

B3 aplica dos representaciones ya ajustadas:

- palabras: unigramas y bigramas, máximo 12.000 variables, `min_df=3`, `max_df=0.95`;
- caracteres: `char_wb` de 3 a 5 caracteres, máximo 12.000 variables, `min_df=3`, `max_df=0.98`.

También recibe longitud, URLs, caracteres especiales, términos de urgencia y términos de credenciales. El evaluador
reproduce las mismas expresiones regulares y vocabularios usados al construir el dataset maestro.

Fuente, canal, identificador, idioma, captura, OCR y etiqueta se excluyen de la entrada del modelo. Solo se usan para
auditoría y métricas por subgrupo.

El esquema de recopilación también conserva tipo de ataque, procedencia, evidencia y hasta dos revisiones
independientes. Estos campos siguen excluidos del contrato predictivo congelado.

## Controles previos

La evaluación exige:

1. Todas las columnas del esquema.
2. IDs únicos.
3. Estados coherentes: solo `verified` admite etiqueta 0/1; los demás conservan etiqueta nula.
4. Ambas clases.
5. Texto original no vacío.
6. Texto y versión del motor cuando `passed_ocr=true`, además de captura, SHA-256 y transcripción de referencia.
7. Procedencia, evidencia y revisores documentados.
8. Ausencia de duplicados internos.
9. Ausencia de coincidencias exactas o relacionadas con el corpus maestro.

Una coincidencia bloquea la evaluación en lugar de excluirse silenciosamente. La auditoría basada en hashes no detecta
todas las paráfrasis; la independencia también debe comprobarse documentalmente.

## Salidas cuando exista el corpus

- auditoría de esquema;
- auditoría de duplicados;
- auditoría del preprocesamiento;
- métricas globales y por canal, fuente, longitud y origen del texto;
- matriz de confusión CSV y PNG;
- predicciones y errores con vistas enmascaradas;
- comparación pareada original/OCR;
- estado de ejecución y manifiesto de hashes.

Average Precision solo se calcula cuando el grupo contiene ambas clases. Los subgrupos con una sola clase quedan
marcados como insuficientes en lugar de producir una métrica engañosa.

Los registros `pending`, `ambiguous` y `rejected` quedan fuera de inferencia y métricas. La recopilación piloto se
audita primero con `audit_external.py`, que termina sin importar el módulo del candidato ni cargar el Joblib.

## Evaluación OCR

Para registros con OCR, la inferencia principal usa el texto OCR, que es lo que recibiría PhisLens. En paralelo, el
evaluador ejecuta B3 sobre la transcripción humana de referencia y compara scores y predicciones. Registra diferencias de longitud,
URLs, caracteres especiales y saltos de línea.

El pipeline no agrega `<URL>`, `NAMED_ENTITY` ni otros marcadores de dataset. La salida OCR se evalúa tal como fue
producida y las transformaciones previas deben quedar declaradas.

## Criterios para declarar completada la validación

La validación seguirá pendiente hasta que:

1. exista un corpus externo real con ambas clases;
2. supere el esquema y la auditoría de independencia;
3. B3 se ejecute sin reajuste y con umbral 0,5;
4. se revisen falsos positivos y falsos negativos;
5. se documenten resultados por fuente, canal, longitud y OCR;
6. el manifiesto identifique el corpus, el candidato y todos los resultados.

No se establece un umbral mínimo de aceptación después de observar el corpus. Ese criterio debe aprobarse antes de
ejecutar la evaluación real.

