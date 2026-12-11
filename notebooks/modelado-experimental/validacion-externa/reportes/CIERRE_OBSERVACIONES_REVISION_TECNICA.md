# Cierre de observaciones D2, D3 y D4

Fecha: 10 de diciembre de 2026.

## 1. Cambios realizados

### D2: obligatoriedad de `attack_type`

El diccionario ahora declara expresamente que `attack_type` es obligatorio y que debe utilizarse `unknown` cuando no
se conozca el tipo de ataque. No se cambiaron los valores permitidos, la cabecera CSV ni el contrato de 33 campos.

### D3: fecha y hora con zona horaria

`valid_datetime` ahora exige el formato:

```text
YYYY-MM-DDTHH:MM:SS[.fracción](Z|±HH:MM)
```

La validación requiere separador `T`, hora completa con segundos y zona horaria. Después de comprobar la forma, se
utiliza `datetime.fromisoformat` para rechazar fechas, horas y offsets inválidos. Una fecha sola, una fecha-hora sin
zona, una separación mediante espacio, una hora fuera de rango o una hora sin segundos se rechazan.

### D4: cobertura de regresión

Se añadieron casos versionados con contenido exclusivamente sintético para:

- captura inexistente;
- hash SHA-256 incorrecto;
- escape mediante `..`;
- duplicado normalizado interno;
- coincidencia exacta contra un maestro temporal sintético;
- dos revisores coincidentes;
- dos revisores discrepantes;
- rechazo de `prediction B3` como método de etiquetado.

Las pruebas de auditoría sustituyen `MASTER_PATH` temporalmente mediante `monkeypatch` y construyen un CSV maestro
sintético dentro de `tmp_path`. No leen mensajes históricos para formar los casos.

## 2. Archivos modificados

- `esquema/DICCIONARIO_DATOS.md`: corrección de D2.
- `validation_lib/schema.py`: corrección estrictamente limitada a `valid_datetime` y su expresión regular.
- `tests/test_external_validation_infrastructure.py`: pruebas de D3 y D4, más auxiliares sintéticos.
- `reportes/manifest_sha256.csv`: actualización mecánica de trazabilidad después de los cambios aprobados y de este
  informe; no altera funcionalidad.

Archivo creado:

- `reportes/CIERRE_OBSERVACIONES_REVISION_TECNICA.md`.

No se modificaron el CSV, JSON Schema, vocabularios, campos, auditor, evaluador, preprocesamiento, modelo, datasets ni
particiones.

## 3. Pruebas añadidas

| Prueba | Evidencia esperada |
| --- | --- |
| Fecha válida con offset | `valid_datetime=true`. |
| Fecha válida con `Z` | `valid_datetime=true`. |
| Fecha sin hora o sin zona | `valid_datetime=false`. |
| Hora inválida, espacio o segundos ausentes | `valid_datetime=false`. |
| Captura inexistente | Estado `blocked` y `capture_not_found`. |
| Hash incorrecto | Estado `blocked` y `capture_hash_mismatch`. |
| Ruta con `..` | Estado `blocked` y `unsafe_capture_reference`. |
| Duplicado normalizado | Duplicado relacionado verdadero y duplicado exacto falso. |
| Match contra maestro sintético | Un match exacto, un match relacionado y estado `blocked`. |
| Revisores coincidentes | Registro válido y elegible. |
| Revisores discrepantes | `ambiguous` válido; `verified` rechazado con `unresolved_disagreement`. |
| Método `prediction B3` | Registro inválido con `model_used_as_label_evidence`. |

## 4. Resultado de las pruebas

Comando ejecutado:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\test_external_validation_infrastructure.py -q
```

Resultado final: **21 pruebas aprobadas**.

La primera ejecución confirmó 20 pruebas funcionales aprobadas y detectó correctamente que el manifiesto de hashes
estaba desactualizado por los cambios de esta tarea. Se regeneró solo el manifiesto y la ejecución final quedó limpia.

No se ejecutó la suite completa porque contiene pruebas que deserializan B3 con `joblib.load`, acción prohibida en esta
tarea.

## 5. Confirmación de protección de B3

- B3 no fue cargado ni deserializado.
- No se llamó `joblib.load`.
- No se ejecutaron `predict` ni `predict_proba`.
- No se ejecutaron métricas ni evaluación externa.
- No se entrenó ningún modelo.
- No se modificaron datasets históricos ni particiones.
- No se incorporaron ejemplos reales.

## 6. Integridad del candidato

SHA-256 calculado directamente sobre el Joblib:

```text
7a78487a2ee1e495096001bd8f810e900815b45c6df32defd991f99377545a99
```

SHA-256 congelado:

```text
7a78487a2ee1e495096001bd8f810e900815b45c6df32defd991f99377545a99
```

Comparación: **coinciden**.

El umbral permanece en `0.5` y la clase positiva permanece en `1`.

## 7. Estado de las observaciones

- D2: **RESUELTA** mediante corrección documental verificable.
- D3: **RESUELTA** mediante validación estricta y pruebas válidas/ inválidas.
- D4: **RESUELTA** mediante pruebas unitarias sintéticas y temporales para todos los comportamientos solicitados.
