# Comprobaciones de remitentes

Se reutilizan phonenumbers y requests. No se instalaron dependencias.
La capa existente llama sender_checks: valida correo/dominio y teléfonos internacionales.
Sin prefijo internacional no se presupone Ecuador. País y tipo son metadatos,
no prueba de propietario, operador actual, ubicación ni reputación.

DNS está desactivado por defecto. Activación explícita en PowerShell antes de iniciar
una instancia nueva: `$env:PHISLENS_DNS_ENABLED='true'`.
Se envía solo el dominio a Google Public DNS (endpoint HTTPS fijo), con timeout de
2 segundos por consulta, sin seguir redirecciones. Se consultan A, MX y TXT SPF/DMARC.
Un error o falta de registros no cambia la puntuación RF-012. A vacío no demuestra
dominio inexistente (puede tener solo AAAA). NXDOMAIN se distingue de NOERROR vacío.
No se valida semánticamente la política SPF/DMARC ni la entrega del mensaje.

Fuentes: https://developers.google.com/speed/public-dns/docs/doh/json
y https://developers.google.com/speed/public-dns/docs/doh/ .

Reputación no implementada: Safe Browsing consulta URLs, requiere clave y uso no comercial;
no demuestra reputación integral del dominio. Fuente:
https://developers.google.com/safe-browsing/v4/usage-limits .
Twilio Lookup ofrece validación básica, pero información avanzada es de pago y no
equivale a un registro universal de fraude. No se envían números a terceros.
https://www.twilio.com/docs/lookup/v2-api

.eml no está admitido por los endpoints actuales. Python email.parser permitiría
leer From, Reply-To, Return-Path y Authentication-Results como evidencia declarada;
no deben considerarse resultados autenticados sin identificar el receptor confiable.
Las capturas no permiten verificar SPF/DKIM del mensaje.

Validación ejecutada: 14 tests de sender_checks y multicapa aprobados con .venv.
DNS usa mocks: no constituye prueba de conectividad real ni de dominios externos.
No se realizó validación gráfica. No se reinició el backend activo.
Pruebas: `.\.venv\Scripts\python.exe -m pytest tests/test_sender_checks.py tests/test_multilayer_analysis_service.py -q`.

Pendientes: consultas DNS reales autorizadas/configuradas, AAAA, caché, comprobación
de políticas completas, receptor confiable para .eml y reputación. Solo se analiza
un teléfono atribuido por la extracción específica al encabezado; números mencionados
en el cuerpo o chats múltiples no se convierten automáticamente en remitente.
