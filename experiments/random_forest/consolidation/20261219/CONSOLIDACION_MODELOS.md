# Congelamiento verificado: B3 y RF-012

Se verificaron los archivos existentes contra SHA-256, los runs de MLflow y los hashes de las particiones. Esta operación solo leyó los modelos. El [manifiesto JSON](freeze_manifest.json) guarda los parámetros completos, rutas, hashes, versiones y métricas.

| Elemento | B3 | RF-012 `features_005` |
| --- | --- | --- |
| Artefacto | `notebooks/modelado-experimental/robustez-generalizacion/modelos/candidate_for_external_validation.joblib` | `experiments/random_forest/extended_campaigns/20261219T134600Z-0df05465/RF-012/features_005/pipeline.joblib` |
| SHA-256 | `7a78487a2ee1e495096001bd8f810e900815b45c6df32defd991f99377545a99` | `f28b2be17ae2dcb3f162dddcc99e4d1bbabe41a19cfa2e2f05606e7029bf2ba3` |
| MLflow experiment / run | `1` / `6a1a636e51ea4f369b953b0d39b18ae6` | `9` / `0f52d07413b144bab8ccb1765f832ce9` |
| Umbral | 0.50 | 0.50 |
| Matriz validation `[[TN,FP],[FN,TP]]` | `[[243,19],[20,926]]` | `[[246,16],[17,929]]` |
| Precision / recall / F1 | 0.979894 / 0.978858 / 0.979376 | 0.983069 / 0.982030 / 0.982549 |

## Parámetros del bosque

Ambos tienen 300 árboles, profundidad máxima 35, hoja mínima 2, criterio Gini, semilla 42 y `class_weight=balanced_subsample`. B3 usa `min_samples_split=2`, `bootstrap=True`, `max_features=sqrt`; RF-012 usa `min_samples_split=8`, `bootstrap=False`, `max_features=0.05`. Por tanto, RF-012 difiere de B3 en **tres** hiperparámetros. Frente a RF-010 difiere solo en `max_features`. El efecto aislado de este último cambio se observó en el contexto de RF-010; no debe extrapolarse sin nueva evaluación.

## Representación y contrato de entrada

Se mantiene texto `ASUNTO {subject}\nMENSAJE {message}`; TF-IDF de palabras `(1,2)` con `min_df=3`, `max_df=0.95`, hasta 12000 rasgos y TF sublineal; TF-IDF `char_wb` `(3,5)` con `min_df=3`, `max_df=0.98`, hasta 12000 rasgos; cinco contadores estructurales, `MaxAbsScaler` y `SelectKBest(chi2,k=2000)`. Las ocho columnas de entrada son `subject`, `message`, `model_text`, `message_length`, `url_count`, `special_char_count`, `urgency_term_count` y `credential_term_count`. Metadatos, etiquetas, fuente e ID no se usan como rasgos. Los valores completos del vectorizador están en el manifiesto.

## Dataset, particiones y entorno

Versión de dataset: `spanish_content_filter_v1`. Particiones originales: train 5631, validation 1208 y test 1203. Se verificó SHA-256 de cada CSV, incluido test **sin cargar sus mensajes ni etiquetas**. Hashes: master `41655cc8ce75c46f10f526c5e089a742b7fe652d98858bae705fd0cba4fdeaeb`; train `3e81c4dafa105b5a50b6527953b5e6f5c10b0faa7f8a89429c4982abfb9a8568`; validation `beed8c6f5138de10bf56e96c4b9d405fa75f4ce704bb53f3ce8feba6120fb48c`; test `b96a9d3ff65d0c179447283ac9050e8f9ce3b33a027d54fbfa2de4ac4f5f0555`. Grupos: `related_group_id`.

Entorno registrado: Python 3.13.14, NumPy 2.5.4, pandas 3.1.1, SciPy 1.18.1, scikit-learn 1.9.1, joblib 1.6.0, Matplotlib 3.11.2 y MLflow 3.18.2. No se copiaron ni sobrescribieron los modelos. B3 sigue siendo la referencia operativa; RF-012 es un candidato de investigación.

## Repetir la verificación sin entrenar

Desde la raíz del proyecto:

```powershell
.\.venv\Scripts\python.exe -m experiments.random_forest.consolidate
Get-Content .\experiments\random_forest\consolidation\20261219\freeze_manifest.json
```

El comando falla si cambia cualquier hash protegido o el F1 de RF-012 no coincide con MLflow.
