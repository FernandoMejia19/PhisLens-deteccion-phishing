# PhisLens

PhisLens es una aplicación web académica que ayuda a revisar mensajes potencialmente sospechosos. Permite pegar texto o subir una captura, extrae el contenido con OCR, deja corregir la transcripción y utiliza el modelo congelado B3 (`b3_word_char`) para generar una evaluación acompañada de indicadores y recomendaciones.

> **Estado del proyecto:** prototipo funcional experimental. B3 cuenta con validación interna, pero la validación externa independiente sigue pendiente. La puntuación mostrada no es una probabilidad calibrada de fraude y no reemplaza la verificación humana.

## Qué incluye el repositorio

- `backend/app`: API modular con FastAPI, validaciones, OCR, inferencia y explicaciones.
- `frontend`: interfaz desarrollada con Astro y TypeScript.
- `ocr-phishing`: prototipos y utilidades de extracción OCR.
- `notebooks/modelado-experimental`: experimentos, artefactos congelados y validación externa.
- `notebooks/dataset-maestro`: construcción y auditoría del corpus.
- `tests`: pruebas del backend, OCR, datasets y modelo.
- `docs/DIAGNOSTICO_ARQUITECTURA.md`: diagnóstico técnico de la aplicación.

## Antes de empezar

En una computadora nueva instala:

1. **Git**, para clonar el repositorio.
2. **Python 3.13 de 64 bits**. Durante la instalación en Windows marca `Add Python to PATH`.
3. **Node.js 22 LTS** o una versión compatible con Astro: Node 20.19 o superior, o Node 22.12 o superior.

No hace falta instalar Astro de forma global. Astro, TypeScript y las demás dependencias del frontend se descargan desde `frontend/package.json`.

Puedes comprobar las herramientas con:

```powershell
git --version
python --version
node --version
```

## Instalación rápida en Windows

Clona el proyecto y entra en la carpeta:

```powershell
git clone https://github.com/FernandoMejia19/PhisLens-deteccion-phishing.git
cd PhisLens-deteccion-phishing
```

Después ejecuta el instalador general:

```powershell
.\instalar.ps1
```

El script crea `.venv`, actualiza `pip`, instala `requirements.txt` y prepara el frontend con pnpm. La primera instalación puede tardar porque EasyOCR, PyTorch y el entorno científico son paquetes grandes.

Si PowerShell bloquea los scripts sólo para esta terminal:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\instalar.ps1
```

También puedes usar `instalar.cmd` desde el Explorador de archivos o una consola CMD.

## Instalación manual

### 1. Backend y entorno Python

Desde la raíz del repositorio:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

El proyecto fija las versiones de NumPy, pandas, SciPy, scikit-learn y Joblib registradas al congelar B3. No las actualices individualmente sin repetir la comprobación de compatibilidad del modelo.

### 2. Frontend y Astro

Node incluye Corepack en la mayoría de instalaciones LTS. Actívalo y prepara la versión de pnpm usada por el proyecto:

```powershell
corepack enable
corepack prepare pnpm@11.25.0 --activate
cd frontend
pnpm install --frozen-lockfile
cd ..
```

Si tu instalación de Node no incluye Corepack, instala pnpm con npm:

```powershell
npm install --global pnpm@11.25.0
cd frontend
pnpm install --frozen-lockfile
cd ..
```

El comando `pnpm install` descarga Astro localmente. Después se ejecuta con `pnpm dev`; no necesitas el comando global `astro`.

## Cómo iniciar PhisLens

La aplicación usa dos procesos. Abre dos terminales en la carpeta del repositorio.

### Terminal 1: backend

```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Cuando aparezca `Uvicorn running on http://127.0.0.1:8000`, el backend estará listo:

- Estado: `http://127.0.0.1:8000/api/v1/health`
- OpenAPI: `http://127.0.0.1:8000/docs`

### Terminal 2: frontend

```powershell
cd frontend
.\iniciar.ps1
```

También puedes usar `pnpm dev` dentro de `frontend`. Abre `http://127.0.0.1:4321` en el navegador.

## Primera ejecución del OCR

EasyOCR necesita sus modelos de español e inglés. Si no están en la caché de la computadora, intentará descargarlos durante el primer análisis de una imagen. Por eso la primera ejecución puede tardar más y necesita conexión a Internet; las siguientes reutilizan la caché local.

El backend utiliza CPU de forma predeterminada. No es obligatorio disponer de GPU.

## Configuración opcional

Los valores predeterminados funcionan sin crear archivos adicionales. Los ejemplos están en `.env.example` y `frontend/.env.example`.

Para apuntar el frontend a otro backend, crea `frontend/.env`:

```env
PUBLIC_API_URL=http://127.0.0.1:8000
```

Las variables del backend pueden definirse en la terminal antes de iniciar Uvicorn:

```powershell
$env:PHISLENS_ALLOWED_ORIGINS="http://127.0.0.1:4321,http://localhost:4321"
$env:PHISLENS_MAX_IMAGE_BYTES="10485760"
```

## Endpoints principales

- `GET /api/v1/health`: estado del servicio.
- `GET /api/v1/model/status?load=true`: verifica y carga B3.
- `POST /api/v1/analyze/text`: analiza texto, correo, SMS o WhatsApp.
- `POST /api/v1/analyze/image`: valida la captura y extrae el texto.
- `POST /api/v1/analyze/image/confirm`: analiza la transcripción revisada.
- `GET /api/v1/cyber-news`: devuelve noticias de seguridad.

Las imágenes se procesan en archivos temporales y se eliminan. Las sesiones OCR pendientes se conservan únicamente en memoria durante 30 minutos. Esta versión no almacena permanentemente mensajes ni resultados.

## Comprobar que todo funciona

Desde la raíz:

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
```

Para revisar el frontend:

```powershell
cd frontend
pnpm check
pnpm build
```

## Problemas frecuentes

### `python` no se reconoce

Reinstala Python y activa `Add Python to PATH`. Cierra y vuelve a abrir la terminal.

### PowerShell no permite ejecutar scripts

```powershell
Set-ExecutionPolicy -Scope Process Bypass
```

### `pnpm` o `corepack` no se reconoce

Instala Node.js 22 LTS y abre una terminal nueva. Si Corepack no está incluido, utiliza `npm install --global pnpm@11.25.0`.

### El frontend abre, pero no analiza

Comprueba que Uvicorn siga activo en la primera terminal y visita `http://127.0.0.1:8000/api/v1/health`.

### El modelo aparece como no disponible

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/model/status?load=true
```

El endpoint indicará si falta el artefacto, si el hash cambió o si la versión de scikit-learn no coincide.

### El primer OCR tarda demasiado

Es normal durante la carga inicial de EasyOCR y PyTorch. Revisa que la conexión permita descargar los modelos si aún no existen en la caché.

## Limitaciones actuales

- La validación externa independiente de B3 continúa pendiente.
- Las métricas registradas son internas y no garantizan desempeño real.
- La salida de B3 no está calibrada como probabilidad de fraude.
- El OCR puede fallar con imágenes borrosas, recortadas o con texto muy pequeño.
- La aplicación es un prototipo académico, no un servicio de seguridad productivo.

## Documentación adicional

- [Backend](backend/README.md)
- [Frontend](frontend/README.md)
- [Diagnóstico de arquitectura](docs/DIAGNOSTICO_ARQUITECTURA.md)
- [Modelado experimental](notebooks/modelado-experimental/README.md)
- [Dataset maestro](notebooks/dataset-maestro/README.md)
