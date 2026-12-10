# PhisLens

Aplicación web para extraer texto y datos estructurados de capturas. El frontend usa Astro y el backend FastAPI; el OCR existente clasifica texto general, correo o WhatsApp. La portada también consume las seis noticias seleccionadas por el agregador del proyecto.

## Preparación

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

cd frontend
.\instalar.cmd
```

## Ejecución

En una terminal, desde la raíz:

```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn backend.main:app --reload --port 8000
```

En otra terminal:

```powershell
cd frontend
.\iniciar.cmd
```

Abre `http://localhost:4321`. La documentación interactiva del backend queda en `http://localhost:8000/docs`.

> En el primer uso, EasyOCR puede descargar sus modelos de español e inglés. Después se reutilizan desde la caché local.

## Endpoints principales

- `POST /api/v1/analyze-image`: recibe `image` como PNG, JPG o WEBP (máximo 10 MB).
- `GET /api/v1/cyber-news?limit=6`: devuelve las noticias; usa la caché local cuando corresponde.
- `GET /health`: estado básico del servicio.

## Datos para Machine Learning

El pipeline reproducible, el dataset maestro y los informes de calidad están en
[`notebooks/dataset-maestro`](notebooks/dataset-maestro/README.md). Esta etapa prepara los datos para detección
binaria y clasificación de modalidad; todavía no entrena modelos.

Los primeros modelos, particiones agrupadas, artefactos Joblib y reportes experimentales están en
[`notebooks/modelado-experimental`](notebooks/modelado-experimental/README.md).

