# Datasets de entrenamiento de PhisLens: correo y SMS

El alcance queda limitado a phishing por correo y SMS. No se incluyen QR ni voz. Cada conjunto entrenable contiene `train.csv`, `validation.csv`, `test.csv`, `all.csv`, `manifest.json` y un cuaderno Jupyter ejecutado con el análisis de procedencia, fechas, recolectores, licencia, distribución y utilidad.

| Modalidad y carpeta | Modelo previsto | Estado |
|---|---|---|
| `email/deteccion_binaria` | correo legítimo frente a phishing | Listo, con revisión de similitud pendiente antes del experimento definitivo |
| `email/spear_phishing` | correo legítimo frente a spear phishing | Listo |
| `sms/clasificacion_tema` | tema del smishing detectado | Listo para subtipo; no sirve aún para detección binaria |

## Arquitectura recomendada

1. Un enrutador selecciona el canal `email` o `sms`.
2. En correo, el modelo binario decide `legítimo/phishing`.
3. Como análisis adicional de correo, el modelo spear estima si el ataque es dirigido.
4. En SMS, primero hará falta un detector binario entrenado con SMS legítimos y maliciosos. Después, únicamente para mensajes detectados como ataque, el modelo temático clasifica `banking`, `delivery`, `government`, `telecom`, `family_emergency` u `other`.

No se deben unir correo y SMS en un solo modelo base: tienen longitud, contexto y patrones distintos. El esquema común facilita inferencia y trazabilidad, pero cada modalidad conserva su propio entrenamiento.

## Esquema común

Los CSV entrenables usan las mismas columnas de trazabilidad y objetivos:

`record_id`, `source_dataset`, `source_version`, `channel`, `language`, `subject`, `text`, `is_phishing`, `attack_type`, `targeting`, `scam_theme`, `label_original`, `label_status`, `group_id`, `split`, `collection_date`, `license`, `is_synthetic`, `is_translated`, `quality_flags`.

Para modelos de texto, los predictores iniciales son `subject` y `text`. No usar `record_id`, `source_dataset`, `group_id`, `split`, fechas, licencia o etiqueta original como predictores.

## Particiones

- Entrenamiento: aproximadamente 70 %.
- Validación: aproximadamente 15 %.
- Prueba: aproximadamente 15 %.
- Semilla: 42.
- Los duplicados exactos normalizados comparten `group_id` y no cruzan particiones.

La proporción exacta puede variar para mantener grupos completos. El conjunto de prueba no debe intervenir en selección de características, umbral o hiperparámetros.

## Reproducción

```powershell
& .\.venv\Scripts\python.exe notebooks\datasets-entrenamiento\build_training_datasets.py
```

Después se pueden ejecutar los cuadernos con Jupyter. Regenerar sobrescribe únicamente los datos derivados de esta carpeta, no los datasets fuente.

Validación previa al entrenamiento:

```powershell
& .\.venv\Scripts\python.exe notebooks\datasets-entrenamiento\validate_training_package.py
```

## Bloqueo conocido para SMS binario

IMC25 contiene 4.639 mensajes de smishing y ningún SMS legítimo. Por ello no se debe entrenar con él un modelo `legítimo/smishing`: aprendería una sola clase. Para completar ese modelo se necesita un corpus legítimo en español con licencia compatible, deduplicarlo junto con IMC25 y volver a dividir por grupos antes de entrenar.
