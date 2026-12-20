# Reporte del estado actual de PhisLens

**Fecha:** 17 de diciembre de 2026  
**Estado:** Prototipo funcional experimental  
**Repositorio:** [PhisLens-deteccion-phishing](https://github.com/FernandoMejia19/PhisLens-deteccion-phishing)

## 1. Resumen ejecutivo

PhisLens es una aplicación web académica para analizar mensajes potencialmente sospechosos. Permite pegar texto, subir capturas, extraer texto mediante OCR, revisar la transcripción y ejecutar el modelo congelado B3. También muestra indicadores explicativos, recomendaciones de seguridad y noticias de ciberseguridad.

La aplicación es funcional y cuenta con pruebas automatizadas, pero debe presentarse como un prototipo experimental. La validación externa independiente de B3 todavía está pendiente.

## 2. Estructura general

```text
PhisLens/
├── backend/                    API FastAPI, OCR e inferencia
├── frontend/                   Interfaz Astro y TypeScript
├── notebooks/data/             Fuentes y datos preparados
├── notebooks/dataset-maestro/  Integración y auditoría del corpus
├── notebooks/datasets-entrenamiento/
├── notebooks/modelado-experimental/
├── ocr-phishing/               Prototipos y evaluación OCR
├── information_extraction/    Noticias de ciberseguridad
├── tests/                      Pruebas automatizadas
├── requirements.txt
└── instalar.ps1
```

## 3. Datasets

### 3.1 Dataset maestro

Ubicación:

```text
notebooks/dataset-maestro/processed/
```

Archivos principales:

- `phishing_master.csv`: maestro completo.
- `phishing_master_binary.csv`: detección binaria.
- `phishing_master_types.csv`: clasificación de modalidad.
- `phishing_master_es.csv`: maestro filtrado a español.
- `phishing_master_binary_es.csv` y `phishing_master_types_es.csv`.
- `manifest.json` y `manifest_es.json`: métricas y trazabilidad.
- `data_dictionary.csv` y `label_mapping.csv`.

Resumen documentado en los manifiestos:

| Conjunto | Registros |
|---|---:|
| Maestro completo | 93.764 |
| Maestro binario | 38.282 |
| Maestro de tipos | 35.760 |
| Maestro filtrado a español | 8.042 |
| Binario en español | 8.042 |
| Tipos en español | 5.598 |

El maestro integra seis fuentes de las diez inventariadas y conserva procedencia, canal, idioma, etiquetas, grupos de duplicados y alertas de calidad.

### 3.2 SpaPhish V5

```text
notebooks/data/processed/spaphish_v5/spaphish_v5_corpus.csv
notebooks/data/spanish-dataset/SpanishDataset.csv
```

Uso: detección binaria de phishing en correo.

- 1.395 registros preparados.
- 977 para entrenamiento.
- 208 para validación.
- 210 para prueba.

La fuente está documentada como CC BY 4.0. Existen candidatos de similitud que deben resolverse antes de considerar definitiva la partición.

### 3.3 SpearPhishMX

```text
notebooks/data/spear-pish/SpearPhishMX_dataset_publico.csv
```

Uso: detección de spear-phishing y evaluación de generalización.

- 3.006 registros preparados.
- 2.106 para entrenamiento.
- 450 para validación.
- 450 para prueba.

Se mantiene separado de SpaPhish para medir transferencia a mensajes dirigidos.

### 3.4 IMC25 / Smishing

```text
notebooks/datasets-phishing-es/data/imc25_smishing.csv
```

Uso: clasificación temática de smishing.

- 4.639 registros.
- 3.249 para entrenamiento.
- 696 para validación.
- 694 para prueba.

Incluye temas como banking, delivery, government, telecom, family emergency y other. No permite todavía entrenar un detector binario legítimo frente a smishing porque no contiene una clase legítima equivalente.

### 3.5 Otras fuentes

También existen fuentes auxiliares en `notebooks/data/email-detection-dataset/`, `notebooks/data/spam/`, `notebooks/exploracion-datasets/` y `notebooks/datasets-phishing-es/`. Se utilizan para exploración, auditoría y comparación; no todas alimentan el modelo de la API.

## 4. Paquetes de entrenamiento

Ubicación:

```text
notebooks/datasets-entrenamiento/
├── email/deteccion_binaria/
├── email/spear_phishing/
└── sms/clasificacion_tema/
```

Cada paquete contiene `train.csv`, `validation.csv`, `test.csv`, `all.csv`, manifiesto y documentación de procedencia. La división recomendada es aproximadamente 70/15/15 con semilla 42. Los duplicados deben permanecer en una sola partición.

## 5. Modelos

### 5.1 Modelos experimentales

Ubicación:

```text
notebooks/modelado-experimental/artifacts/
```

`binary_best_pipeline.joblib` utiliza Random Forest, TF-IDF y variables estructurales. Su reporte interno registra aproximadamente 95,4 % de accuracy, 95,4 % de recall positivo, 97,0 % de F1 positivo y 99,7 % de PR-AUC. Es un artefacto experimental y no el modelo principal de la API.

`types_best_pipeline.joblib` clasifica principalmente entre `smishing` y `spear_phishing`. El resultado de prueba registrado es perfecto, por lo que conviene revisar la independencia de sus particiones antes de presentarlo como definitivo.

### 5.2 Modelo utilizado actualmente: B3

Artefacto:

```text
notebooks/modelado-experimental/robustez-generalizacion/modelos/candidate_for_external_validation.joblib
```

Bloqueo:

```text
notebooks/modelado-experimental/validacion-externa/candidate/candidate_lock.json
```

Identificador: `b3_word_char`.

Características principales:

- TF-IDF de palabras y caracteres.
- Variables de longitud, URLs, caracteres especiales, urgencia y credenciales.
- Selección de 2.000 características.
- Random Forest de 300 árboles.
- `class_weight="balanced_subsample"`.
- Umbral de decisión 0,5.
- Semilla 42.

El backend verifica el archivo, el hash SHA-256, la versión de scikit-learn, el nombre del candidato y el umbral antes de cargarlo. B3 tiene validación interna y análisis de robustez, pero la validación externa independiente aún no está terminada.

## 6. OCR

Archivos principales:

```text
backend/ocr_service.py
backend/app/services/ocr_workflow_service.py
ocr-phishing/structured_ocr_extraction.py
```

Se utiliza EasyOCR 1.7.2 con español e inglés, CPU por defecto y formatos PNG, JPG y WEBP de hasta 10 MB.

Flujo:

```text
Imagen → validación → archivo temporal → EasyOCR
       → clasificación de captura → extracción de texto
       → revisión humana → análisis con B3
```

El OCR puede identificar correo, conversación de WhatsApp, lista de chats o texto general. En WhatsApp también puede extraer teléfonos y normalizarlos mediante `phonenumbers`.

La imagen temporal se elimina. La transcripción pendiente se conserva en memoria durante 30 minutos. El usuario debe corregir la salida antes de clasificarla porque puede haber errores en URLs, teléfonos, códigos, texto pequeño y orden de lectura.

La evaluación offline se encuentra en `ocr-phishing/results/` y `ocr-phishing/OCR_EVALUATION.md`; incluye CER, WER y confianza para diferentes variantes de preprocesamiento.

## 7. Piloto de capturas

Ubicación:

```text
notebooks/data/datos-recolectados/
```

El piloto contiene cinco capturas privadas de correo y WhatsApp. La documentación incluye `INVENTARIO_PILOTO.md`, `INFORME_INVENTARIO_PILOTO.md`, `manifest_piloto.csv` e `INFORME_OCR_PILOTO.md`.

Las cinco imágenes fueron procesadas con OCR y quedaron en estado exitoso, aunque algunas regiones tienen confianza baja. Todavía no existe transcripción humana independiente ni etiqueta final de phishing para estas evidencias.

Las imágenes y el CSV con texto OCR están excluidos de GitHub por privacidad.

## 8. Backend

El backend está construido con FastAPI, Uvicorn, Pydantic, Joblib, EasyOCR y scikit-learn.

| Endpoint | Función |
|---|---|
| `GET /api/v1/health` | Estado general |
| `GET /api/v1/model/status?load=true` | Verificación y carga de B3 |
| `POST /api/v1/analyze/text` | Análisis de texto |
| `POST /api/v1/analyze/image` | Extracción OCR |
| `POST /api/v1/analyze/image/confirm` | Análisis de texto OCR revisado |
| `GET /api/v1/cyber-news` | Noticias de ciberseguridad |

La predicción combina B3 con reglas explicativas para detectar urgencia, amenazas de cuenta, credenciales, códigos, enlaces, premios, suplantación y solicitudes de pago. No existe una base de datos permanente; los resultados se procesan en memoria.

## 9. Frontend

Ubicación:

```text
frontend/
```

Utiliza Astro, TypeScript, CSS y pnpm. Permite pegar mensajes, subir capturas, visualizar la imagen, ejecutar OCR, corregir la transcripción, analizarla y mostrar puntuación, indicadores, recomendaciones y noticias.

El frontend consume la API FastAPI mediante HTTP y utiliza `PUBLIC_API_URL` para configurar su dirección. El modelo no se ejecuta directamente en el navegador.

## 10. Pruebas

Ubicación:

```text
tests/
```

Existen pruebas de API, backend, OCR estructurado, datasets, modelos, robustez, validación externa e integración de noticias. La última verificación registrada fue de 62 pruebas superadas. También se comprobó `pip check`, Astro check, compilación del frontend e integridad del artefacto B3.

## 11. Pendientes principales

### Prioridad alta

1. Completar validación externa independiente con mensajes legítimos y phishing etiquetados.
2. Resolver los 325 grupos candidatos de similitud, especialmente los 142 que cruzan particiones.
3. Completar la transcripción humana del piloto OCR y calcular CER/WER reales.
4. Conseguir un dataset legítimo en español para completar el detector binario de SMS.

### Prioridad media

5. Integrar al backend el modelo de tipos y el clasificador temático de SMS.
6. Reportar métricas por fuente, canal, idioma, longitud, URLs y uso de OCR.
7. Revisar el resultado perfecto del modelo de tipos para descartar una separación artificial.
8. Aumentar la evaluación OCR a 30–50 capturas variadas.
9. Calibrar la puntuación de B3 si se desea interpretarla como probabilidad.

### Para una versión de producción

10. Incorporar persistencia opcional y trazabilidad.
11. Añadir autenticación, limitación de solicitudes y protección contra abuso de archivos.
12. Configurar HTTPS, gestión de secretos y logs sin contenido sensible.
13. Revisar eliminación de temporales, CORS y controles de privacidad.

## 12. Conclusión

PhisLens ya cuenta con aplicación funcional, backend y frontend separados, OCR integrado, datasets organizados, modelos experimentales, un modelo B3 congelado y pruebas automatizadas.

El trabajo pendiente más importante es cerrar la validación científica: resolver similitudes entre datasets, completar la validación externa, terminar la revisión humana del OCR y ampliar el sistema para SMS y clasificación de tipos. La presentación debe describirlo como un prototipo de apoyo experimental, no como un detector definitivo de fraude.
