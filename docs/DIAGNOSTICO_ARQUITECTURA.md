# Diagnóstico y arquitectura de PhisLens

Fecha de auditoría: 13 de diciembre de 2026.

## Estado encontrado

El repositorio ya contenía cuatro áreas reutilizables y coherentes:

- **Investigación y datos:** dataset maestro, particiones agrupadas, experimentos reproducibles, auditoría de generalización y protocolo de validación externa.
- **Modelo:** candidato congelado `b3_word_char`, artefacto Joblib, metadatos y `candidate_lock.json` con SHA-256, versiones y umbral 0,5.
- **OCR:** EasyOCR en español e inglés, lectura estructurada de correo/WhatsApp, entidades y enriquecimiento de teléfonos.
- **Aplicación inicial:** FastAPI con OCR/noticias y una portada Astro centrada sólo en extracción visual.

No existe `AGENTS.md` en la raíz. Se conservaron las decisiones documentadas en los informes de modelado y validación externa. Los cambios locales previos en `.gitignore` y `notebooks/data/datos-recolectados/` se dejaron intactos.

## Tecnologías y dependencias

- Python 3.13, FastAPI, Pydantic, pandas, scikit-learn y Joblib.
- EasyOCR, OpenCV, Pillow y `phonenumbers`.
- Astro 5 y TypeScript sin framework cliente adicional.
- Pytest y TestClient para pruebas.

## Estado verificado de B3

- Identificador: `b3_word_char`.
- Artefacto: `notebooks/modelado-experimental/robustez-generalizacion/modelos/candidate_for_external_validation.joblib`.
- SHA-256 congelado: `7a78487a2ee1e495096001bd8f810e900815b45c6df32defd991f99377545a99`.
- Clase positiva: 1; umbral fijo: 0,5.
- Entrada: asunto, mensaje, `ASUNTO {subject}\nMENSAJE {message}` y cinco variables estructurales.
- Representación: TF-IDF de palabras y caracteres, selección chi-cuadrado y Random Forest.
- Estado científico: sólo validación interna; la validación externa independiente sigue pendiente.

El backend reutiliza `validation_lib.preprocessing.prepare_model_frame` para evitar una segunda implementación divergente. Antes de cargar B3 verifica artefacto, hash, versión de scikit-learn, identificador y umbral. El modelo se carga de forma perezosa y se reutiliza en memoria.

## Problemas encontrados

1. El backend original era monolítico y no integraba el clasificador.
2. La interfaz sólo ofrecía OCR y mostraba confianza de lectura, no riesgo de phishing.
3. No había flujo de revisión/corrección antes de inferir desde una imagen.
4. Las rutas no estaban organizadas completamente bajo `/api/v1`.
5. Las dependencias críticas del artefacto no estaban fijadas a las versiones del lock.
6. No existía documentación de privacidad ni separación explícita entre puntuación, reglas y explicación.
7. El entorno de ejecución del repositorio usa un Python de Microsoft Store que requiere ejecución fuera del sandbox de Codex; esto no afecta la instalación local normal.

## Arquitectura final

```text
frontend (Astro + TypeScript)
  ├─ entrada de texto ───────────────┐
  └─ imagen → OCR → corrección ─────┤
                                     ▼
backend/app/api/v1
  ├─ validación Pydantic y archivos
  ├─ services/preprocessing_service ─→ preprocesamiento auditado
  ├─ ml/model_loader ────────────────→ B3 congelado (singleton)
  ├─ services/explanation_service ───→ indicadores por reglas
  └─ respuesta consistente ──────────→ interfaz de resultados
```

Las reglas explicativas nunca cambian la predicción de B3. Las imágenes se guardan sólo en un temporal durante OCR y se eliminan; la sesión de confirmación queda en memoria un máximo de 30 minutos y se consume al confirmar. Los análisis no tienen persistencia, por lo que deliberadamente no se implementó `GET /analyze/{id}`.

## Componentes creados

- `backend/app/core`: configuración y excepciones.
- `backend/app/api/v1`: rutas versionadas.
- `backend/app/schemas`: contratos de texto, OCR, confirmación y resultado.
- `backend/app/ml/model_loader.py`: integridad y carga única de B3.
- `backend/app/services`: preprocesamiento, predicción, OCR y explicaciones.
- Interfaz Astro con pestañas, guía, revisión OCR, resultado, indicadores y recomendaciones.

Se mantuvieron `backend/ocr_service.py`, `ocr-phishing/structured_ocr_extraction.py`, el agregador de noticias y los artefactos de investigación sin modificarlos.
