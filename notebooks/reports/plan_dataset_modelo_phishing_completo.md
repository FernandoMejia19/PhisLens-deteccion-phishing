# Plan para construir el dataset y el sistema de reconocimiento de tipos de phishing

**Fecha del análisis:** 29 de noviembre de 2026  
**Proyecto:** PhisLens  
**Objetivo:** construir conjuntos reproducibles de entrenamiento, validación y prueba para determinar primero si una entrada es phishing y, cuando lo sea, identificar su modalidad y subtipo.

## 1. Conclusión ejecutiva

No se recomienda concatenar todos los CSV disponibles y entrenar un único clasificador con clases como `legítimo`, `correo`, `spear`, `smishing`, `vishing` y `quishing`. Esas etiquetas mezclan conceptos distintos:

- `correo`, `SMS`, `voz` y `QR` describen el **canal o formato**;
- `phishing/no phishing` describe la **maliciosidad**;
- `spear phishing` describe el **grado de personalización**;
- `banca`, `paquetería` o `gobierno` describen el **tema de la estafa**;
- autoridad, urgencia o distracción describen **técnicas de persuasión**.

La solución recomendada es un sistema jerárquico con modelos especializados por modalidad:

```text
Entrada
  ├─ correo ──> detector correo legítimo/phishing ──> spear/genérico + persuasión
  ├─ SMS ─────> detector SMS legítimo/smishing ────> banca/entrega/gobierno/otros
  ├─ audio ───> autenticidad de voz ───────────────> análisis de la transcripción
  └─ QR ──────> QR/URL benigno o malicioso ───────> análisis del texto circundante
                                      │
                                      └─> decisión final + tipo + evidencia + incertidumbre
```

Con los datos actuales se puede construir una primera versión sólida para **correo electrónico**, un buen clasificador de **subtipos de smishing** y un módulo de **quishing**. Para smishing binario faltan SMS legítimos naturales en español comparables con los ataques. Para vishing todavía faltan llamadas fraudulentas y legítimas etiquetadas; HABLA sólo permite entrenar un detector auxiliar de voz sintética.

## 2. Inventario de datasets disponibles

### 2.1 Datasets principales o recomendados

| Dataset | Modalidad | Registros útiles | Etiquetas | Licencia | Decisión |
|---|---|---:|---|---|---|
| SpaPhish V5 | correo en español | 1.395 | 664 legítimos, 731 phishing | CC BY 4.0 | Núcleo del detector binario de correo |
| SpearPhishMX | spear phishing en español | 3.006 | 1.115 legítimos, 1.891 spear phishing | CC BY 4.0 | Modelo de personalización y evaluación externa |
| IMC25 Smishing, subconjunto ES | SMS maliciosos en español | 4.639 | todos smishing; 8 temas observados | CC BY 4.0 | Núcleo del clasificador de subtipos de smishing |
| CIC-Trap4Phish | QR/URL y adjuntos | aproximadamente 1 millón de QR | benigno/malicioso | uso sujeto a condiciones de CIC y cita | Módulo separado de quishing |
| HABLA | audio español LATAM | 80.816 | 22.816 voz auténtica, 58.000 voz falsa | CC BY 4.0 | Sólo módulo auxiliar de anti-spoofing |

SpaPhish ofrece texto español nativo, clases casi equilibradas, atributos técnicos y anotaciones psicológicas. La versión local ya dispone de una preparación 70/15/15 con 977 registros de entrenamiento, 208 de validación y 210 de prueba. Antes de considerarla definitiva deben resolverse los 142 pares de similitud pendientes que actualmente atraviesan particiones. Fuente: [SpaPhish V5](https://data.mendeley.com/datasets/hz2d6gz7pc/5).

SpearPhishMX define explícitamente `1 = spear-phishing` y `0 = legítimo`, incluye texto sanitizado, URLs desactivadas y señales de personalización. Es una fuente válida y no una traducción automática. Fuente: [SpearPhishMX V1](https://data.mendeley.com/datasets/h4bxjk84jb/1).

IMC25 contiene 33.869 mensajes de smishing multilingües; 4.639 están marcados como español. Sus clases temáticas españolas están dominadas por banca (2.428), entregas (919), otros (690), gobierno (326), spam (131), telecomunicaciones (94), familiar en apuros (48) y número equivocado (3). No contiene SMS legítimos. Fuente: [IMC25 Smishing](https://github.com/reportsmishing/Smishing-Dataset-IMC25).

CIC-Trap4Phish es útil para QR y URL, pero no aporta español conversacional. La ficha publica 430.000 QR benignos y 575.000 maliciosos, cuya suma es 1.005.000 aunque el total mostrado sea 1.000.000; esta diferencia debe aclararse al descargar. Fuente: [CIC-Trap4Phish](https://www.unb.ca/cic/datasets/trap4phish2025.html).

HABLA diferencia voz auténtica y voz sintetizada/convertida en cinco acentos latinoamericanos. No tiene etiquetas de fraude, persuasión o intención. Una llamada de vishing hecha por una persona real sería `bonafide`, por lo que HABLA no puede ser tratado como corpus de vishing. Fuente: [HABLA](https://doi.org/10.5281/zenodo.7370804).

### 2.2 Datasets auxiliares o de uso restringido

| Dataset | Registros | Utilidad correcta | Razón para no usarlo como núcleo |
|---|---:|---|---|
| PhishLing-ES | 25 | Casos cualitativos y atributos lingüísticos | Sólo 9 registros en español, 16 en inglés, sin clase legítima ni cuerpo completo |
| `spam/data.csv` | 15.016 | Tarea auxiliar spam/no spam | Spam no equivale a phishing; fuente/licencia y diccionario de etiquetas pendientes |
| `Dataset_5971.csv` | 5.971 | Benchmark auxiliar SMS en inglés | Sólo 2 textos detectados claramente como español, 49 conflictos de etiqueta y duplicados |
| corpus aumentado multilingüe | 5.572 | Experimentos de robustez/traducción | Comparte 4.933 textos con `Dataset_5971`; alto riesgo de fuga |
| correo inglés de 50.000 | 50.000 | Benchmark inglés controlado | Probablemente sintético; `phishing_probability` filtra directamente la etiqueta |
| segunda copia de correo 50.000 | 50.000 | Ninguna utilidad adicional | Duplicado exacto byte a byte |

El corpus inglés de 50.000 sólo debe conservarse una vez y nunca debe usarse `phishing_probability` como predictor: los legítimos ocupan 0–49 y los phishing 50–100 por construcción. Tampoco deben juntarse los corpus SMS solapados y luego dividir aleatoriamente, porque el mismo texto terminaría en entrenamiento y prueba.

## 3. Taxonomía de etiquetas recomendada

La tabla maestra debe guardar etiquetas ortogonales. Ningún valor desconocido debe convertirse automáticamente en negativo.

| Campo | Valores propuestos | Función |
|---|---|---|
| `channel` | `email`, `sms`, `voice`, `qr`, `web`, `unknown` | Canal o tipo físico de entrada |
| `is_phishing` | `0`, `1`, vacío | Decisión binaria; vacío significa no anotado |
| `attack_type` | `email_phishing`, `smishing`, `vishing`, `quishing`, vacío | Modalidad confirmada |
| `targeting` | `bulk`, `spear`, `whaling`, `unknown`, vacío | Grado de personalización |
| `scam_theme` | `banking`, `delivery`, `government`, `telecom`, `family_emergency`, `credential`, `other`, vacío | Tema o señuelo |
| `is_spam` | `0`, `1`, vacío | Tarea distinta de phishing |
| `voice_authenticity` | `bonafide`, `spoof`, vacío | Salida acústica, no intención fraudulenta |
| `persuasion_labels` | lista multietiqueta | Autoridad, urgencia, distracción, reciprocidad, etc. |
| `label_status` | `verified`, `mapped`, `ambiguous`, `unlabeled` | Calidad de la anotación |

Ejemplos importantes:

- SpaPhish `Label=1` se mapea a `channel=email`, `is_phishing=1`, `attack_type=email_phishing`.
- SpearPhishMX `etiqueta=1` se mapea además a `targeting=spear`.
- IMC25 se mapea a `channel=sms`, `is_phishing=1`, `attack_type=smishing`; `scam_type` pasa a `scam_theme`.
- PhishLing `Ambiguo` debe conservar `is_phishing` vacío y `label_status=ambiguous`.
- `spam_spanish labels=1` significa spam, no debe convertirse en `is_phishing=1`.
- HABLA `spoof` sólo llena `voice_authenticity`; no implica `is_phishing=1`.

## 4. Estructura física del dataset

No conviene almacenar audio, imágenes y texto en un único CSV. Se recomienda un manifiesto común y tablas procesadas por modalidad:

```text
notebooks/data/
  raw/                         # fuentes originales, inmutables
    spaphish_v5/
    spearphishmx_v1/
    imc25/
    habla/
    cic_trap4phish/
  interim/                     # normalización, OCR, transcripción y deduplicación
  processed/phislens_v1/
    manifest.parquet
    email/
      train.parquet
      validation.parquet
      test.parquet
      external_test.parquet
    sms/
      train.parquet
      validation.parquet
      test.parquet
    voice/
      train_manifest.parquet
      validation_manifest.parquet
      test_manifest.parquet
    qr/
      train_manifest.parquet
      validation_manifest.parquet
      test_manifest.parquet
    label_mapping.json
    dataset_card.md
    checksums.sha256
```

El manifiesto común debería contener como mínimo:

| Grupo | Columnas mínimas |
|---|---|
| Identidad | `record_id`, `source_dataset`, `source_version`, `source_record_id` |
| Contenido | `text`, `subject`, `asset_path`, `language`, `channel` |
| Objetivos | `is_phishing`, `attack_type`, `targeting`, `scam_theme`, `is_spam`, `voice_authenticity` |
| Agrupación | `exact_hash`, `normalized_hash`, `template_hash`, `campaign_id`, `group_id` |
| Partición | `split`, `split_version`, `split_reason` |
| Calidad | `label_status`, `is_synthetic`, `is_translated`, `ocr_used`, `quality_flags` |
| Procedencia | `license`, `citation`, `collection_date`, `ingested_at`, `transformations` |

`record_id`, hashes, nombres de fuentes, fechas y rutas jamás deben entrar como predictores. Son campos de trazabilidad.

## 5. Construcción de cada conjunto de entrenamiento

### 5.1 Correo: detector binario y spear phishing

Primera versión recomendada:

1. Finalizar la revisión de similitud de SpaPhish V5.
2. Entrenar el detector binario inicial sólo con SpaPhish usando su partición agrupada.
3. Usar SpearPhishMX inicialmente como **prueba externa**, no concatenarlo inmediatamente. Esto medirá si el modelo generaliza de phishing general a mensajes dirigidos.
4. Después crear un segundo experimento combinado SpaPhish + SpearPhishMX, deduplicando entre fuentes y manteniendo un test completo por fuente.
5. Entrenar un clasificador adicional `targeting=spear/bulk/unknown` únicamente con registros cuya definición esté confirmada.

El modelo binario no debe usar las anotaciones psicológicas creadas por evaluadores como predictores, porque no existen al recibir un correo nuevo. Sí pueden usarse como objetivos auxiliares para un modelo explicativo. Para el baseline deben emplearse asunto+cuerpo, TF-IDF de palabras y caracteres y características observables como longitud, cantidad de URL y adjuntos.

### 5.2 SMS: detección y subtipo de smishing

IMC25 permite entrenar ahora mismo el segundo nivel, es decir, `smishing → tema`. Las clases con muy pocos ejemplos, como `wrong number` con 3, no deben conservarse como clase entrenable independiente. Deben agruparse temporalmente en `other` o ampliarse mediante nueva recolección real.

Para el primer nivel `SMS legítimo/smishing` falta un conjunto negativo español comparable. No es correcto usar automáticamente todo `spam_spanish` como phishing ni traducir los 4.844 `ham` ingleses de `Dataset_5971` y presentar el resultado como tráfico natural español.

La recolección necesaria es:

- al menos 4.000–5.000 SMS legítimos españoles anonimizados;
- mensajes transaccionales de banca, entregas, operadoras, citas y códigos OTP;
- mensajes personales breves;
- variedad de Ecuador y otros países latinoamericanos;
- eliminación de PII con marcadores consistentes;
- consentimiento, licencia de investigación y validación manual.

Los SMS legítimos deben ser parecidos a los ataques en longitud, marcas y presencia de números. Si los negativos son sólo conversaciones personales, el modelo aprenderá “mensaje bancario = phishing” y generará falsos positivos.

### 5.3 Voz: anti-spoofing y vishing

HABLA permite entrenar un modelo acústico `bonafide/spoof`, preferiblemente respetando el protocolo oficial y separando hablantes. No se deben repartir audios del mismo hablante o de la misma frase entre entrenamiento y prueba.

Para detectar vishing hace falta un corpus adicional con:

- llamadas fraudulentas y legítimas en español;
- audio y transcripción alineados;
- etiquetas de intención, suplantación, solicitud de credenciales/dinero y urgencia;
- voz humana y sintética en ambas clases cuando sea posible;
- división por hablante, campaña y guion.

Mientras ese corpus no exista, la salida correcta es “voz posiblemente sintetizada” y no “vishing confirmado”. La decisión de vishing debe combinar el resultado acústico con un modelo semántico sobre la transcripción.

### 5.4 QR: quishing

CIC-Trap4Phish permite entrenar dos detectores complementarios:

1. detector visual sobre la imagen QR;
2. detector léxico sobre la URL decodificada de forma segura.

La división debe agrupar todas las variantes visuales de la misma URL o dominio. Si un QR generado desde la misma URL aparece en entrenamiento y prueba con distinto tamaño o color, la métrica estará inflada. El texto español que rodea al QR debe procesarse por OCR y analizarse con un modelo de texto separado.

## 6. Política de deduplicación y particiones

La deduplicación ocurre **antes** de separar los datos. Se recomienda crear grupos en este orden:

1. hash exacto del contenido;
2. texto normalizado sin cambiar la versión que verá el modelo;
3. plantilla con PII, números y URLs reemplazados sólo para comparar;
4. similitud de n-gramas de caracteres;
5. campaña, dominio, destinatario, hablante o URL de origen.

Todos los miembros de un `group_id` deben permanecer en una sola partición.

La distribución recomendada para datasets nuevos es 70 % entrenamiento, 15 % validación y 15 % prueba, pero la prioridad es la independencia de grupos, no alcanzar porcentajes exactos. Además debe existir una evaluación externa por fuente:

| Evaluación | Propósito |
|---|---|
| test interno agrupado | rendimiento sobre la misma familia de datos sin duplicados |
| test por fuente no vista | generalización entre datasets |
| test temporal | resistencia a campañas posteriores |
| test por país/variedad | generalización regional |
| test de perturbaciones | OCR, faltas, Unicode invisible, URLs y números alterados |

El conjunto de prueba queda congelado y no se usa para seleccionar características, umbrales ni hiperparámetros. El umbral de decisión se elige con validación.

## 7. Arquitectura de modelos recomendada

### 7.1 Enrutamiento

El canal normalmente se conoce por el endpoint: correo cargado, SMS pegado, audio o imagen. Debe usarse ese dato como enrutador determinista. No hace falta que un modelo de lenguaje adivine si un archivo WAV es voz o si una imagen contiene QR.

### 7.2 Modelos de texto

Para correo y SMS se deben comparar, en este orden:

1. TF-IDF de caracteres y palabras + regresión logística;
2. TF-IDF + Linear SVM, calibrado si se necesita probabilidad;
3. variables estructurales + Random Forest o gradient boosting;
4. fusión tardía de la probabilidad textual y el modelo estructural;
5. BETO, XLM-R o un transformer equivalente sólo después de fijar los baselines.

Random Forest no debe recibir decenas de miles de columnas TF-IDF sin selección. Es más adecuado para conteos, longitud, proporción de mayúsculas, cantidad de URL, discrepancia de dominios, adjuntos y señales de personalización. El modelo lineal suele ser un baseline más fuerte y eficiente para texto disperso.

### 7.3 Modelo jerárquico

La respuesta del sistema puede seguir este contrato:

```json
{
  "is_phishing": true,
  "phishing_probability": 0.91,
  "channel": "sms",
  "attack_type": "smishing",
  "scam_theme": "banking",
  "targeting": "bulk",
  "evidence": ["urgencia", "suplantación bancaria", "solicitud de acceso"],
  "model_version": "phislens-sms-v1",
  "uncertainty": "low"
}
```

Las probabilidades deben calibrarse. Si el modelo especializado no tiene cobertura suficiente, debe devolver `unknown` o pedir revisión, en lugar de forzar una clase.

## 8. Métricas de evaluación

### Detección binaria

- recall/sensibilidad de phishing;
- precisión de phishing;
- F1 de phishing;
- PR-AUC, especialmente con clases desbalanceadas;
- tasa de falsos positivos;
- matriz de confusión;
- Brier score o curva de calibración para probabilidades.

### Clasificación de tipo o tema

- macro-F1 como métrica principal;
- recall y precisión por clase;
- balanced accuracy;
- matriz de confusión;
- F1 ponderado sólo como complemento;
- rendimiento condicional: tipo correcto dado que el primer nivel detectó phishing;
- rendimiento extremo a extremo desde la entrada hasta el tipo final.

Las métricas deben reportarse también por dataset, idioma, país, longitud, año, marca, presencia de URL y uso de OCR. Una accuracy global alta puede ocultar que el sistema nunca reconoce `government` o `family_emergency`.

## 9. Dataset mínimo viable con lo disponible hoy

| Componente | Entrenamiento | Validación/prueba | Estado |
|---|---|---|---|
| correo binario ES | SpaPhish V5 | splits agrupados existentes | Casi listo; cerrar revisión de similitud |
| generalización spear | todavía no mezclar | SpearPhishMX completo o split externo | Listo como evaluación externa |
| spear binario | SpearPhishMX agrupado | 15/15 % + test por fuente | Posible |
| subtipo smishing ES | IMC25 español | split por campaña/fuente/tiempo | Posible ahora |
| smishing binario ES | IMC25 positivos + negativos por recolectar | test natural español | Bloqueado por falta de negativos adecuados |
| voz auténtica/falsa | HABLA, protocolo por hablante | protocolo oficial | Posible como módulo auxiliar |
| vishing semántico | no disponible | no disponible | No entrenable todavía |
| QR benigno/malicioso | CIC-Trap4Phish | split por URL/dominio | Posible tras descargar y auditar |

## 10. Orden de implementación

1. Congelar las fuentes, versiones, licencias y hashes en un manifiesto.
2. Resolver los pares similares de SpaPhish que cruzan particiones.
3. Crear el esquema común y los mapeos sin eliminar las etiquetas originales.
4. Entrenar el baseline binario de correo con SpaPhish.
5. Evaluarlo externamente con SpearPhishMX.
6. Entrenar el clasificador temático de smishing con IMC25 español.
7. Recolectar SMS legítimos españoles comparables y recién entonces entrenar smishing binario.
8. Auditar y descargar el subconjunto necesario de CIC-Trap4Phish; dividir por URL/dominio.
9. Incorporar HABLA sólo como modelo separado de autenticidad de voz.
10. Integrar las salidas mediante un orquestador y calibrar umbrales por modalidad.
11. Crear un test final manual, pequeño y reciente, de Ecuador/Latinoamérica que nunca participe en desarrollo.

## 11. Criterio de finalización

El dataset puede considerarse listo para una versión de modelo cuando:

- cada fila o activo tiene fuente, licencia, versión y hash;
- las etiquetas originales y mapeadas están documentadas;
- no hay duplicados o campañas compartidas entre splits;
- existe una clase negativa realista para cada detector binario;
- el test permanece congelado;
- las métricas se informan por modalidad y fuente;
- `unknown` es una salida válida;
- las limitaciones de vishing y de datos regionales se muestran al usuario.

La primera entrega defendible de PhisLens debería abarcar correo, spear phishing, subtipos de smishing y quishing. Vishing debe presentarse inicialmente como una capacidad experimental compuesta por autenticidad de voz y análisis textual, no como un detector plenamente validado hasta disponer de llamadas reales etiquetadas.
