# Segunda entrega: URLs

Se reutilizan requests, extracción multicapa y componentes de tarjetas; sin dependencias nuevas.
Se inspecciona el texto confirmado para evitar consultar URLs antiguas del OCR.
Se conserva el fragmento URL sin quitar puntuación ni inventar caracteres faltantes.
URLs con espacios OCR requieren revisión humana; no se reparan para consultas externas.

Proveedor implementado: Google Safe Browsing Lookup v4, endpoint HTTPS fijo, POST,
timeout conexión/lectura 3/5 segundos, sin redirecciones. No se abren destinos.
Solo se envían URLs, no texto completo, imágenes, teléfono ni datos del remitente.
Las URLs pueden contener datos sensibles: la interfaz advierte y exige autorización.
No registra solicitudes ni excepciones con claves/URLs; revisar logging del proxy en despliegue.
Límite local: 20 URLs por petición, deduplicadas. No hay caché persistente ni reintentos.
Resultados son una observación puntual con fecha; deben consultarse nuevamente antes de reutilizarse.
HTTP 429 y fallos devuelven error; no alteran RF-012 ni decisiones generales.

## Configuración

Variables del proceso backend (el .env no se carga automáticamente):

```powershell
$env:PHISLENS_SAFE_BROWSING_ENABLED='true'
$env:GOOGLE_SAFE_BROWSING_API_KEY='<clave propia>'
# Opcional: dominios cuya legitimidad se verificó independientemente.
$env:PHISLENS_TRUSTED_DOMAINS='universidad.edu.ec'
```

No guardar claves en Git. Desactivado por defecto. Activar solo en uso no comercial.
Safe Browsing es gratuito para uso no comercial; la cuota real se consulta en Google
Cloud Console. Lookup admite 500 URLs; aquí se limita a 20. Requiere proyecto, API
habilitada y clave. La fuente recibe la URL completa. Ausencia de coincidencias no
prueba legitimidad. Atribución a Google y aviso de falsos positivos/negativos en interfaz.
https://developers.google.com/safe-browsing/v4/usage-limits
https://developers.google.com/safe-browsing/v4/lookup-api

VirusTotal evaluado, no integrado: clave propia, 4 solicitudes/minuto y 500/día;
prohíbe uso comercial y ciertos flujos empresariales sin contribución de archivos.
https://docs.virustotal.com/reference/public-vs-premium-api

## Alcance y límites

IP/acortadores/IDN son características, nunca dictámenes. Se bloquean protocolos
distintos de HTTP(S), credenciales, IP no globales y hosts locales conocidos.
No hay resolución DNS ni conexión al destino (incluidos hosts que resolvieran a IP privada).
Subdominio solo se identifica frente a PHISLENS_TRUSTED_DOMAINS. Sin PSL no se
adivina dominio registrable. Similitud textual contra esa lista solicita revisión;
no prueba suplantación y no detecta todos los homógrafos.
Reputación de una URL no representa reputación de todo su dominio.
No hay envío real durante las pruebas unitarias; respuestas maliciosas son fixtures.

## Pruebas

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_url_reputation_service.py tests/test_sender_checks.py tests/test_multilayer_analysis_service.py -q
```

Prueba real pendiente de clave/configuración y autorización para las URLs concretas.
Validación visual pendiente. No se reinició el backend en uso.
