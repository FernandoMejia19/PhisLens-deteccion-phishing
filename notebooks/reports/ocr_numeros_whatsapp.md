# OCR de números de WhatsApp: uso y funcionamiento

## Objetivo

El notebook `ocr-phishing/analisis-ocr-numeros-whatsapp.ipynb` analiza capturas tipo lista de chats. Por cada fila separa el teléfono visible, el mensaje asociado, la hora, una posible etiqueta o nombre mostrado y las URL. Después normaliza el teléfono y estima su país o zona.

No determina quién es el propietario real del número ni verifica por sí solo que exista una cuenta de WhatsApp.

## Flujo

1. EasyOCR extrae texto, confianza y coordenadas de cada región.
2. Una expresión regular detecta teléfonos internacionales y nacionales.
3. La posición vertical asigna las regiones OCR a su teléfono más cercano.
4. Se separan teléfono, hora, mensaje y posible nombre visible.
5. `phonenumbers` normaliza a E.164 y aporta país, zona aproximada, operador cuando está disponible, zona horaria y validez estructural.
6. Abstract Phone Validation API puede enriquecer cada número con ubicación registrada, operador y tipo de línea.
7. Se calculan indicadores simples de URL, urgencia y solicitud de credenciales.
8. Se exportan `results/whatsapp_phone_analysis.csv` y `results/whatsapp_phone_analysis.json`.

## Resultado del caso de prueba

La ejecución local sobre `ejnumeros.png` detectó los 10 teléfonos visibles y normalizó los 10 a E.164. Nueve filas conservaron hora, mensaje y URL; la décima está cortada por el borde inferior de la captura y su texto quedó incompleto, por lo que debe tratarse como resultado de baja calidad. La API externa permaneció deshabilitada.

| Prefijo de área detectado | Zona local aproximada |
|---|---|
| 707 | California |
| 239 | Florida |
| 402 y 308 | Nebraska |
| 413 | Massachusetts |
| 334 y 938 | Alabama |
| 213 | Los Angeles, CA |
| 608 | Wisconsin |
| 636 | Missouri |

EasyOCR confundió `.io` con `.i0` en dos de nueve URL completas. Esto confirma que los enlaces no deben abrirse automáticamente y que conviene conservar tanto el texto OCR original como cualquier corrección posterior.

## Instalación y ejecución

Desde la raíz del proyecto:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m jupyter lab
```

Abrir `ocr-phishing/analisis-ocr-numeros-whatsapp.ipynb` y ejecutar todas las celdas. El caso de prueba usa `ocr-phishing/data/ejnumeros.png`.

## API gratuita opcional

Abstract Phone Validation API publica un nivel gratuito de 100 consultas mensuales y 3 consultas por segundo. La clave debe crearse en el sitio del proveedor y configurarse sólo como variable de entorno:

```powershell
$env:ABSTRACT_PHONE_API_KEY="TU_CLAVE"
```

Cuando la integración se activa, el notebook envía únicamente el teléfono normalizado. Con la integración apagada, el análisis local se completa y `api_estado` queda como `deshabilitada_privacidad`; si se activa sin clave queda como `omitida_sin_clave`. La clave no se imprime ni se guarda.

Por privacidad, definir la variable no basta: `ENABLE_ABSTRACT_API` permanece en `False` por defecto. Debe cambiarse conscientemente a `True` sólo con autorización para transferir esos números al proveedor.

Endpoint usado: `https://phonevalidation.abstractapi.com/v1/` con parámetros `api_key` y `phone`.

Fuentes oficiales consultadas el 29 de noviembre de 2026:

- [Abstract Phone Validation API](https://www.abstractapi.com/api/phone-validation-api)
- [Precios de Abstract API](https://www.abstractapi.com/pricing)

Los límites y campos del proveedor pueden cambiar; se deben confirmar antes de desplegar.

## Columnas principales

| Campo | Significado |
|---|---|
| `telefono_ocr` | Texto leído directamente de la captura. |
| `telefono_e164` | Número normalizado, por ejemplo `+17077445834`. |
| `nombre_visible` | Etiqueta junto al número, si la captura la muestra. |
| `mensaje` | Vista previa asociada por proximidad vertical. |
| `hora_visible` | Hora leída en la fila. |
| `pais_codigo` | Código ISO inferido del plan de numeración. |
| `pais_o_zona` | Región aproximada vinculada al prefijo. |
| `formato_valido` | Compatibilidad con las reglas del plan de numeración. |
| `api_region`, `api_ciudad` | Registro aproximado devuelto por la API. |
| `api_operador`, `api_tipo_linea` | Operador y clase de línea cuando están disponibles. |
| `contiene_url` | Indica si la vista previa contiene una URL. |
| `indicio_urgencia` | Regla léxica orientativa; no es una clasificación final. |
| `indicio_credenciales` | Regla léxica para solicitudes de claves/códigos/cuentas. |

## Limitaciones

- La geografía del prefijo no es la ubicación actual del dispositivo. Portabilidad, roaming y VoIP pueden invalidar esa interpretación.
- La validez estructural local no prueba que el número esté asignado o activo.
- OCR puede confundir `0/O`, `1/I`, omitir `+` o fragmentar texto; los resultados requieren revisión y un conjunto de evaluación anotado.
- La asociación por proximidad funciona para listas verticales regulares. Capturas de conversaciones, cuadrículas o múltiples columnas necesitan segmentación específica.
- Los indicadores de contenido son explicables y básicos; no sustituyen el clasificador de phishing del proyecto.
- Los resultados contienen datos personales potenciales. Deben aplicarse minimización, cifrado, control de acceso y una política de retención.

## Recomendación de evaluación

Crear al menos 30–50 capturas anotadas que combinen prefijos internacionales, números sin prefijo, formatos con espacios/guiones, modo oscuro, texto pequeño y ruido. Medir por separado: precisión/recall de detección de teléfonos, exactitud E.164, exactitud de asociación teléfono–mensaje y cobertura de país/zona. Las consultas externas deben ejecutarse sólo sobre números de prueba autorizados.
