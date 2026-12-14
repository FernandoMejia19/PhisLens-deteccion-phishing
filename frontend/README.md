# Frontend de PhisLens

La interfaz utiliza Astro y TypeScript. Astro se instala de forma local desde `package.json`; no hace falta instalarlo globalmente.

## Requisitos

- Node.js 20.19 o superior, o Node.js 22.12 o superior.
- pnpm 11.25.0, administrado mediante Corepack cuando esté disponible.

## Instalar

En Windows puedes ejecutar:

```powershell
.\instalar.ps1
```

El script usa pnpm si ya existe. Si no, intenta utilizar Corepack. En una instalación manual:

```powershell
corepack enable
corepack prepare pnpm@11.25.0 --activate
pnpm install --frozen-lockfile
```

Si Node no incluye Corepack:

```powershell
npm install --global pnpm@11.25.0
pnpm install --frozen-lockfile
```

## Ejecutar

Primero inicia FastAPI desde la raíz del repositorio. Después, dentro de `frontend`:

```powershell
.\iniciar.ps1
```

O directamente:

```powershell
pnpm dev
```

La interfaz queda en `http://127.0.0.1:4321` y espera el backend en `http://localhost:8000`.

Para cambiar la URL, copia `.env.example` como `.env` y modifica:

```env
PUBLIC_API_URL=http://127.0.0.1:8000
```

## Comandos útiles

```powershell
pnpm check    # Revisa Astro y TypeScript
pnpm build    # Genera la compilación de producción
pnpm preview  # Previsualiza la compilación
```

## Funcionalidad

- Análisis de texto general, correo, SMS y WhatsApp.
- Carga de capturas con vista previa y arrastrar/soltar.
- Revisión y corrección del texto OCR antes de inferir.
- Resultados reales obtenidos desde FastAPI.
- Indicadores, recomendaciones y avisos sobre el estado experimental de B3.
