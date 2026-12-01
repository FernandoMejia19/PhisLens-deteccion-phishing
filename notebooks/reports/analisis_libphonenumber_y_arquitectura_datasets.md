# Análisis de Google libphonenumber e integración con los datasets de PhisLens

**Fecha:** 1 de diciembre de 2026  
**Implementación evaluada:** `phonenumbers 9.0.44`, port en Python de Google libphonenumber  
**Cuaderno ejecutado:** `ocr-phishing/analisis-google-libphonenumber.ipynb`

## 1. Objetivo

Evaluar si Google libphonenumber puede enriquecer los teléfonos extraídos desde capturas, SMS o mensajes para obtener:

- país o región del plan de numeración;
- ciudad, estado o zona cuando los metadatos lo permitan;
- formato nacional, internacional y E.164;
- posibilidad y validez estructural;
- tipo de línea;
- operador original cuando esté disponible;
- zonas horarias aproximadas;
- características útiles para el detector de phishing.

La segunda parte decide si PhisLens debe construir un único dataset general o un dataset separado para cada modalidad de phishing.

## 2. Qué es libphonenumber

Libphonenumber es la librería de Google para interpretar, normalizar y validar números internacionales. El proyecto utiliza `phonenumbers`, su port Python, que incorpora los metadatos de planes de numeración, geocodificación, tipos de línea, operadores y zonas horarias.

Funciona localmente y no requiere una API, cuenta, clave ni pago. Esto evita transmitir teléfonos a un tercero y lo hace adecuado para la primera versión de PhisLens.

La documentación oficial diferencia dos controles:

- `is_possible_number`: comprueba principalmente que la longitud sea posible para el plan;
- `is_valid_number`: comprueba longitud y prefijos/rangos documentados para la región.

“Válido” significa que el rango puede asignarse según la documentación disponible. No significa que el número esté actualmente asignado, activo o accesible. Google indica que verificar esto requiere una interacción, como enviar un código SMS o realizar una llamada, lo cual no debe hacerse automáticamente en este proyecto. Fuente: [FAQ oficial de libphonenumber](https://github.com/google/libphonenumber/blob/master/FAQ.md).

## 3. Campos implementados

El script `ocr-phishing/analyze_libphonenumber.py` genera:

| Campo | Interpretación |
|---|---|
| `telefono_e164` | Representación canónica internacional, por ejemplo `+17077445834` |
| `telefono_internacional` | Formato internacional legible |
| `telefono_nacional` | Formato habitual dentro del país |
| `codigo_llamada_pais` | Código numérico internacional, por ejemplo `1` o `593` |
| `numero_nacional_significativo` | Parte nacional sin el código de país |
| `region_iso` | Código territorial del plan, por ejemplo `US` o `EC` |
| `pais` | Nombre del país asociado al plan |
| `ciudad_o_zona` | Ciudad, estado o región asociada al prefijo cuando existe |
| `granularidad_ubicacion` | `city_or_area`, `country_or_region` o `not_available` |
| `tipo_numero` | Fijo, móvil, fijo/móvil, VoIP, gratuito, premium, etc. |
| `operador_original` | Operador al que se asignó originalmente el rango |
| `zonas_horarias` | Zonas horarias posibles del rango |
| `numero_posible` | Longitud compatible con el plan |
| `motivo_posibilidad` | Posible, demasiado corto, largo, código inválido, etc. |
| `numero_valido_metadatos` | Coincide con rangos documentados |
| `valido_para_region_inferida` | Es válido para la región identificada |
| `region_asumida` | Indica que faltaba `+código` y se usó una región por defecto |
| `version_phonenumbers` | Versión de metadatos usada para reproducibilidad |

La ciudad no está garantizada. Para un fijo geográfico puede existir una ciudad o área; para móviles, VoIP y países sin prefijos geográficos normalmente sólo se obtiene el país. Incluso cuando aparece “Los Angeles, CA”, describe la asignación del prefijo, no la ubicación actual del dispositivo.

El operador también es histórico/original. La portabilidad permite que el abonado use actualmente otro operador. Fuente: [documentación de libphonenumber](https://github.com/google/libphonenumber) y [port Python](https://github.com/daviddrysdale/python-phonenumbers).

## 4. Resultado sobre los números actuales

Se analizaron los 10 números extraídos de `ejnumeros.png`.

| Métrica | Resultado |
|---|---:|
| Números parseados | 10/10 |
| Normalizados a E.164 | 10/10 |
| Posibles por longitud | 10/10 |
| Válidos según metadatos | 10/10 |
| País identificado | 10/10, Estados Unidos |
| Zona asociada al prefijo | 10/10 |
| Operador original disponible | 0/10 |
| Tipo distinguido con precisión | 0/10; todos `fixed_line_or_mobile` |

Zonas devueltas:

| Prefijo | Zona del plan |
|---|---|
| 707 | California |
| 239 | Florida |
| 402 y 308 | Nebraska |
| 413 | Massachusetts |
| 334 y 938 | Alabama |
| 213 | Los Angeles, CA |
| 608 | Wisconsin |
| 636 | Missouri |

Los resultados no demuestran que los números existan. La captura puede contener datos de prueba, números no asignados dentro de rangos válidos o lecturas OCR incorrectas. El dato defendible es: “el texto tiene estructura compatible con un número asignable del plan de Estados Unidos y el prefijo se asocia a determinada zona”.

## 5. ¿Sirve para detectar phishing?

Sí, como enriquecimiento, control de calidad y fuente de características. No sirve como clasificador independiente.

Señales potencialmente útiles:

- número imposible, demasiado corto o largo;
- ausencia de prefijo internacional cuando el contexto lo requiere;
- país telefónico diferente del país que afirma la entidad;
- número internacional usado para suplantar una entidad local;
- tipo VoIP, premium o personal, sólo como señal débil;
- múltiples números de países distintos dentro de una campaña;
- número repetido en mensajes, URLs o plantillas relacionadas;
- discrepancia entre número, idioma, moneda, zona horaria y marca suplantada.

Ejemplo: un mensaje que afirma ser de una institución ecuatoriana, usa un número `+1`, dirige a un dominio recién observado y solicita credenciales presenta varias inconsistencias combinadas. El `+1` por sí solo no es phishing: puede pertenecer a un centro de atención legítimo o a una persona en roaming.

### Variables recomendadas para el modelo

| Variable derivada | Uso |
|---|---|
| `phone_is_possible` | Calidad estructural |
| `phone_is_valid_metadata` | Coincidencia con el plan |
| `phone_validation_reason` | Diferenciar corto/largo/código inválido |
| `phone_region_iso` | Coherencia geográfica |
| `phone_type` | Contexto de línea |
| `phone_region_assumed` | Riesgo de inferencia por falta de prefijo |
| `phone_country_mismatch` | Comparación con país de la marca o mensaje |
| `phone_timezone_mismatch` | Comparación contextual, con cautela |
| `phone_count` | Cantidad de teléfonos en el mensaje |
| `phone_reused_campaign_count` | Reutilización dentro del corpus de entrenamiento |

No conviene utilizar el número completo, su E.164 ni el área exacta directamente como característica de entrenamiento. El modelo memorizaría números conocidos y fallaría ante campañas nuevas. El número puede conservarse cifrado para análisis, y para agrupación puede usarse un hash con sal administrada por el proyecto.

## 6. Limitaciones y riesgos

- La validez es estructural, no operacional.
- La ciudad o zona corresponde al prefijo, no al GPS del dispositivo.
- La portabilidad rompe la relación con el operador actual.
- Un número nacional sin `+` necesita una región asumida; una suposición incorrecta cambia el resultado.
- OCR puede confundir `0/O`, `1/I`, perder el `+` o unir la hora con el teléfono.
- Los metadatos cambian cuando los países modifican sus planes; se debe actualizar la dependencia y registrar la versión.
- Los teléfonos son datos personales potenciales. Deben aplicarse minimización, cifrado, control de acceso y retención limitada.
- No se deben llamar números ni enviar SMS para “verificarlos” sin consentimiento y un protocolo ético aprobado.

## 7. Dataset general o uno por tipo de phishing

La recomendación es una estructura híbrida:

1. **un manifiesto general** que permita inventariar todas las muestras con las mismas etiquetas conceptuales;
2. **datasets procesados separados por modalidad** porque correo, SMS, audio y QR requieren entradas y modelos diferentes;
3. **un orquestador final** que presente una respuesta común.

No se recomienda un único archivo de entrenamiento con texto, imagen, audio y QR mezclados. Las columnas quedarían casi siempre vacías y una red aprendería el formato del dataset en vez del comportamiento fraudulento.

```text
manifest_general
  ├─ email_dataset  -> modelo correo: legítimo/phishing -> genérico/spear
  ├─ sms_dataset    -> modelo SMS: legítimo/smishing -> tema de estafa
  ├─ voice_dataset  -> modelo acústico + modelo de transcripción
  └─ qr_dataset     -> modelo QR/URL + OCR del contexto
```

### Campos comunes del manifiesto

`record_id`, `source_dataset`, `source_version`, `channel`, `language`, `is_phishing`, `attack_type`, `targeting`, `scam_theme`, `group_id`, `split`, `license`, `label_status`, `is_synthetic` y `quality_flags`.

### Campos específicos por modalidad

| Modalidad | Datos específicos |
|---|---|
| correo | asunto, cuerpo, remitente, cabeceras, URLs, adjuntos |
| SMS/WhatsApp | mensaje, teléfonos derivados, URL, marca, remitente visible |
| voz | ruta del audio, transcripción, hablante/grupo, autenticidad acústica |
| QR | ruta de imagen, URL decodificada, dominio, OCR circundante |

## 8. Revisión de los datasets actuales

### Correo electrónico

- **SpaPhish V5:** núcleo para legítimo/phishing en español.
- **SpearPhishMX:** detector de spear phishing y prueba externa.
- **PhishLing-ES:** sólo evaluación cualitativa; demasiado pequeño.
- **Correo inglés 50K:** benchmark aparte; no mezclar con el núcleo español y excluir `phishing_probability`.

Estos datasets pueden compartir una taxonomía, pero SpaPhish y SpearPhishMX deben conservar `source_dataset` y grupos independientes para medir generalización.

### SMS y WhatsApp

- **IMC25 español:** muy útil para temas de smishing; todos son maliciosos.
- **Dataset_5971:** principalmente inglés y con conflictos; auxiliar.
- **spam_spanish:** distingue spam, no phishing confirmado.
- **Capturas OCR:** permiten construir un conjunto multimodal propio con mensaje, teléfono y URL, pero requieren anotación manual.

Con lo disponible todavía no se puede crear un detector binario de smishing español bien validado: faltan SMS legítimos naturales comparables. Sí puede entrenarse el clasificador de tema de estafa usando IMC25.

### Voz

HABLA sirve para `bonafide/spoof`, no para vishing. Debe ser un dataset y modelo separados. Para vishing faltan llamadas fraudulentas/legítimas con transcripción e intención.

### QR

CIC-Trap4Phish sirve para benigno/malicioso. Debe dividirse por URL o dominio para evitar que QR visualmente distintos de la misma URL crucen entrenamiento y prueba.

## 9. Propuesta para el dataset de SMS/WhatsApp con teléfonos

Cada muestra debería representar un mensaje o conversación, no un teléfono aislado:

| Grupo | Campos |
|---|---|
| contenido | `text_original`, `text_ocr`, `url_count`, `language` |
| teléfono privado | `phone_e164_encrypted`, `phone_hash` |
| metadatos telefónicos | país, tipo, posible, válido, región asumida, granularidad |
| contexto | marca declarada, país de la marca, canal, hora visible |
| objetivos | `is_phishing`, `attack_type=smishing`, `scam_theme` |
| calidad | confianza OCR, validación manual, errores OCR |
| agrupación | `campaign_id`, `template_hash`, `phone_hash`, `domain_hash` |

Las particiones deben hacerse por campaña. Si el mismo número, dominio o plantilla aparece en entrenamiento y prueba, el modelo puede memorizar la campaña y las métricas serán artificialmente altas.

## 10. Recomendación final

Integrar libphonenumber porque:

- funciona offline y preserva mejor la privacidad;
- normaliza números internacionales de forma reproducible;
- permite detectar errores OCR y formatos imposibles;
- aporta señales de coherencia entre país, marca y mensaje;
- facilita agrupar campañas sin depender del formato visual del número.

Debe integrarse como un módulo de enriquecimiento previo al clasificador de SMS/WhatsApp y como extractor opcional cuando un correo contenga teléfonos. No debe emitir por sí solo un veredicto de phishing.

Para los datasets, mantener un catálogo general y un contrato común de salida, pero entrenar modelos separados por modalidad. Correo y SMS pueden compartir técnicas de NLP e incluso un encoder en experimentos futuros, pero deben conservar particiones, métricas y cabezas de clasificación independientes. Audio y QR necesariamente requieren pipelines especializados.
