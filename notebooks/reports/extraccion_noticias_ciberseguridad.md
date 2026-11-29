# Extracción de noticias sobre phishing y suplantación

## Propósito

El módulo `information_extraction` mantiene informada a la aplicación PhisLens mediante publicaciones verificables sobre phishing, smishing, quishing, ingeniería social y suplantación de identidad. No redacta ni completa noticias con IA: consume feeds oficiales, conserva el enlace original y entrega sólo un resumen breve.

## Fuentes seleccionadas

| Fuente | Tipo | Motivo de confianza |
|---|---|---|
| CISA | Agencia gubernamental de EE. UU. | Alertas y avisos oficiales de ciberseguridad. |
| NCSC UK | Agencia gubernamental del Reino Unido | Alertas, investigaciones y recomendaciones oficiales. |
| FTC Consumer Advice | Agencia gubernamental de EE. UU. | Avisos para consumidores sobre fraude y suplantación. |
| Microsoft Security Blog | Inteligencia de amenazas del proveedor | Investigación técnica de campañas y metodologías observadas. |
| INCIBE | Agencia gubernamental de España | Avisos de campañas y recomendaciones en español. |
| WeLiveSecurity/ESET | Inteligencia de amenazas | Artículos técnicos y educativos publicados en español. |
| Kaspersky Latinoamérica | Inteligencia de amenazas | Blog general y canales temáticos en español. |

Referencias oficiales:

- [CISA Cybersecurity Advisories](https://www.cisa.gov/news-events/cybersecurity-advisories)
- [NCSC UK News](https://www.ncsc.gov.uk/section/keep-up-to-date/news)
- [FTC Consumer Alerts](https://consumer.ftc.gov/consumer-alerts)
- [Microsoft Security Blog: Phishing](https://www.microsoft.com/en-us/security/blog/tag/phishing/)
- [INCIBE Avisos](https://www.incibe.es/ciudadania/avisos)
- [WeLiveSecurity en Español](https://www.welivesecurity.com/es/)
- [Kaspersky Latinoamérica](https://latam.kaspersky.com/blog/)

## Resultado inicial

El caché actualizado el 29 de noviembre de 2026 prioriza español y permite filtrar por modalidad. La cobertura comprobada fue:

| Modalidad | Disponibles en español | Resultado solicitado de 6 |
|---|---:|---|
| Phishing por correo | 11 | Completo |
| Smishing, SMS y WhatsApp | 17 | Completo |
| Quishing o QR phishing | 5 | Parcial |
| Spear phishing y whaling | 12 | Completo |
| Vishing o phishing por voz | 6 | Completo |
| BEC y fraude del CEO | 10 | Completo |
| Phishing en redes sociales | 3 | Parcial |

Las cifras dependen de la ventana histórica de los RSS y cambiarán con nuevas publicaciones. Quishing y redes sociales se marcan como resultados parciales: no se incorporan artículos de otros temas sólo para completar seis.

## Funcionamiento

1. Se consultan en paralelo feeds generales y temáticos de organismos oficiales y equipos de investigación.
2. Se eliminan HTML, scripts y espacios anómalos de títulos y resúmenes.
3. Sólo se aceptan enlaces HTTPS cuyo dominio coincida con el editor configurado.
4. El contenido se clasifica mediante vocabulario explícito para `phishing`, `smishing`, `quishing`, `suplantacion` e `ingenieria_social`.
5. Se deduplican enlaces y se limita inicialmente a tres tarjetas por editor.
6. Se seleccionan seis tarjetas priorizando fecha y relevancia.
7. El resultado se guarda durante seis horas en `information_extraction/data/cyber_news_cache.json`.
8. Si internet o una fuente fallan, se devuelve el último caché con `stale=true`.

## Integración

Arranque:

```powershell
.\.venv\Scripts\python.exe -m uvicorn information_extraction.api:app --reload --port 8000
```

Consulta para la app:

```http
GET http://localhost:8000/api/v1/cyber-news?limit=6
```

Ejemplo filtrado:

```http
GET http://localhost:8000/api/v1/cyber-news?method=smishing_whatsapp&language=es&limit=6
```

El selector de la interfaz puede construirse con:

```http
GET http://localhost:8000/api/v1/cyber-news/methods?language=es
```

La interfaz debería mostrar `title`, `summary`, `published_at`, `source`, `categories` y un botón que abra `url` como “Leer en la fuente original”. Si `stale=true`, puede mostrarse una nota discreta indicando que se usa la última actualización disponible.

## Limitaciones

- El etiquetado se basa en palabras clave y puede omitir una publicación que describa una técnica con vocabulario nuevo.
- Algunas fuentes no incluyen fecha o imagen en todos sus elementos RSS.
- Una publicación confiable puede describir una campaña sin que esa campaña afecte directamente al usuario de la aplicación.
- Los resúmenes llegan en inglés porque se conserva el texto del editor; una traducción futura debe identificarse explícitamente como traducción.
- `refresh=true` debe reservarse para tareas internas o protegerse con autenticación en producción.
