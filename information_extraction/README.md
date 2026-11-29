# Extracción de noticias de phishing

API gratuita basada en RSS/Atom oficiales. Entrega publicaciones recientes en español sobre phishing y permite elegir la modalidad que se desea investigar.

## Fuentes

- CISA y NCSC UK: organismos gubernamentales de ciberseguridad.
- FTC Consumer Advice: organismo gubernamental de protección al consumidor.
- Microsoft Security Blog: investigación e inteligencia de amenazas del proveedor; se consultan su canal general y el canal temático de phishing.
- INCIBE: avisos ciudadanos y contenidos para empresas en español.
- WeLiveSecurity/ESET en español: análisis y educación sobre amenazas.
- Kaspersky Latinoamérica: canal general y canales temáticos de phishing, vishing, smishing, spear phishing, BEC, WhatsApp, QR y redes sociales.

Cada tarjeta conserva el enlace al artículo original, nombre y tipo de fuente. El sistema no genera noticias ni copia artículos completos: devuelve título, resumen breve y metadatos del feed.

## Ejecución

Desde la raíz:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn information_extraction.api:app --reload --port 8000
```

Documentación interactiva: `http://localhost:8000/docs`.

Endpoints:

- `GET /health`
- `GET /api/v1/cyber-news` — devuelve 6 elementos por defecto.
- `GET /api/v1/cyber-news?limit=6&language=es`
- `GET /api/v1/cyber-news?method=email_phishing&limit=6&language=es`
- `GET /api/v1/cyber-news?method=smishing_whatsapp&limit=6&language=es`
- `GET /api/v1/cyber-news/methods?language=es` — catálogo para construir el selector, con disponibilidad.
- `GET /api/v1/cyber-news?limit=6&refresh=true` — fuerza consulta de fuentes; no debe exponerse sin control en producción.

Modalidades aceptadas:

| Identificador | Etiqueta para la interfaz |
|---|---|
| `email_phishing` | Phishing por correo |
| `smishing_whatsapp` | Smishing, SMS y WhatsApp |
| `quishing` | Quishing o QR phishing |
| `spear_phishing` | Spear phishing y whaling |
| `vishing` | Vishing o phishing por voz |
| `bec` | BEC y fraude del CEO |
| `social_media` | Phishing en redes sociales |

`language=es` es el valor predeterminado. También se aceptan `en` y `all`.

Ejemplo para el frontend:

```javascript
const method = "smishing_whatsapp";
const response = await fetch(
  `http://localhost:8000/api/v1/cyber-news?limit=6&language=es&method=${method}`
);
if (!response.ok) throw new Error("No se pudieron cargar las noticias");
const data = await response.json();
const cards = data.items;
```

La respuesta incluye `available_count` y `partial`. Si una modalidad tiene menos de seis publicaciones verificables en los canales disponibles, `partial=true`; la API no rellena el resultado con artículos ajenos al tema. El endpoint `/methods` devuelve además `has_six` para que la interfaz pueda mostrar la disponibilidad antes de elegir.

## Funcionamiento y seguridad

1. Descarga los feeds con un tiempo máximo por fuente.
2. Limpia todo HTML remoto y limita la longitud del resumen.
3. Sólo acepta enlaces HTTPS pertenecientes al dominio oficial configurado.
4. Clasifica mediante términos explícitos y descarta contenido no relacionado.
5. Fusiona las etiquetas de elementos duplicados que aparecen en varios canales temáticos.
6. Elimina duplicados y limita inicialmente a tres publicaciones por editor para aportar diversidad.
7. Mantiene un caché local durante seis horas. Si una fuente falla, conserva sus elementos anteriores cuando están disponibles.

Las categorías son etiquetas orientativas, no una evaluación automática de veracidad. La confiabilidad proviene de la selección explícita de fuentes y del enlace directo al editor original.

## Respuesta resumida

```json
{
  "items": [
    {
      "id": "…",
      "title": "…",
      "summary": "…",
      "url": "https://fuente-oficial/…",
      "published_at": "2026-11-05T00:00:00Z",
      "source": "Microsoft Security Blog",
      "source_type": "inteligencia_de_amenazas",
      "language": "es",
      "categories": ["phishing"],
      "methods": ["email_phishing"]
    }
  ],
  "count": 6,
  "requested_count": 6,
  "available_count": 11,
  "partial": false,
  "selected_method": "email_phishing",
  "selected_language": "es",
  "cache_status": "fresh",
  "stale": false
}
```

## Producción

- Ejecutar la actualización con un trabajo interno cada 3–6 horas y servir principalmente desde caché.
- Proteger o eliminar el parámetro `refresh` de cara al público para evitar abuso contra las fuentes.
- Configurar los orígenes permitidos mediante `NEWS_ALLOWED_ORIGINS`.
- Mostrar siempre fuente, fecha y botón “Leer en la fuente original”.
