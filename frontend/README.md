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
- Indicadores, recomendaciones y avisos sobre el estado experimental del modelo activo.
## Guía de uso

1. Para texto, pega el mensaje y, si existe, el asunto. Pulsa **Analizar texto**.
2. Para capturas, selecciona **Subir imagen**, carga PNG/JPEG/WEBP y pulsa **Extraer texto**.
3. Revisa el OCR, sus advertencias y el orden del mensaje. Corrige caracteres o elimina texto de interfaz que no forme parte del mensaje.
4. Pulsa **Confirmar y analizar**. La respuesta viene del modelo real en FastAPI.
5. Revisa el resultado, puntuación e indicadores. La puntuación no es una probabilidad calibrada y un resultado sin indicios no garantiza legitimidad.
6. Usa **Reiniciar análisis** para limpiar los campos y el resultado.

La cabecera consulta el modelo activo: RF-012 por defecto, o B3 cuando el backend se configura expresamente para comparación. RF-012 sigue siendo un candidato experimental sin validación externa completada.

## Modo con revisión y recuperación OCR

El selector **Modo de análisis** deja v1 como opción predeterminada. Selecciona **Con revisión y recuperación OCR** para usar `normalized-v1` en texto, carga de imagen y confirmación. Las noticias, el estado del modelo y la consulta de URLs con consentimiento usan sus rutas existentes. Una respuesta inesperada del servidor se informa como incompatibilidad. El modo elegido se conserva en la pestaña y nunca se cambia automáticamente de contrato.

En ese modo puedes revisar el borrador, seleccionar el canal, corregir el texto y confirmar. En email puedes escribir un asunto, aceptar la sugerencia o dejar el campo vacío para excluirla. Los otros canales omiten el asunto. El resultado separa el contenido confirmado del OCR original, muestra la procedencia y explica por qué falta un dato. Puedes corregir una confirmación publicada mientras siga vigente su sesión; se analiza desde la versión que estás revisando.

Para recuperar una respuesta tras recargar, la pestaña conserva en `sessionStorage` el envío original, incluido el texto confirmado y el identificador de sesión. Pulsa **Reintentar o recuperar confirmación** para reenviar esa misma operación. No hay reenvío automático al abrir la página. El envío se descarta al reiniciar o cambiar de modo, al pulsar **Descartar recuperación local** o al vencer el plazo. Si el servidor está procesando la solicitud o falla temporalmente, la interfaz conserva el envío y permite reintentar. Ante una sesión vencida, conserva el texto visible para que puedas copiarlo o cargar otra captura.

## Pruebas de navegador

```powershell
pnpm exec playwright install chromium
pnpm test:e2e
```

Las pruebas inician sus propios servidores (8001 y 4322) y utilizan Chromium, FastAPI, EasyOCR y SQLite temporal. El archivo `e2e/normalized.spec.ts` cubre ambos tipos de captura, confirmación, corrección, replay y respuestas de error de la API local. Las pruebas aíslan las noticias del análisis para evitar consultas RSS y desactivan DNS y Safe Browsing. En los casos de concurrencia y vencimiento usan únicamente la base temporal. Playwright guarda sus artefactos en `test-results/`.
