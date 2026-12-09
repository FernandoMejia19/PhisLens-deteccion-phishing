# Inventario de datasets

El inventario distingue fuentes canónicas, copias, datos ambiguos y derivados. Los archivos originales no se modifican.

## email_detection_50k

- Ruta: `notebooks/data/email-detection-dataset/dataset_v2.csv`
- Formato: CSV (`,`)
- Tamaño: 34,795,895 bytes
- Registros: 50,000
- Columnas: 44
- Filas duplicadas: 0
- Licencia: unknown
- Procedencia: No documentada; corpus aparentemente sintético según sus plantillas
- Decisión: `integrate_provisional`

| Columna | Tipo | Nulos |
|---|---:|---:|
| `email_id` | `str` | 0.00% |
| `sender_name` | `str` | 0.00% |
| `sender_email` | `str` | 0.00% |
| `sender_ip` | `str` | 0.00% |
| `sender_country` | `str` | 0.00% |
| `sender_domain` | `str` | 0.00% |
| `domain_age_days` | `int64` | 0.00% |
| `recipient_email` | `str` | 0.00% |
| `subject` | `str` | 0.00% |
| `email_body` | `str` | 0.00% |
| `contains_link` | `str` | 0.00% |
| `url_domain` | `str` | 42.26% |
| `url_reputation` | `str` | 0.00% |
| `contains_attachment` | `str` | 0.00% |
| `attachment_type` | `str` | 45.39% |
| `brand_impersonated` | `str` | 48.07% |
| `spf_status` | `str` | 0.00% |
| `dkim_status` | `str` | 0.00% |
| `dmarc_status` | `str` | 0.00% |
| `is_html_email` | `str` | 0.00% |
| `email_length` | `int64` | 0.00% |
| `word_count` | `int64` | 0.00% |
| `reading_time_minutes` | `float64` | 0.00% |
| `character_entropy` | `float64` | 0.00% |
| `readability_score` | `int64` | 0.00% |
| `num_links` | `int64` | 0.00% |
| `num_special_characters` | `int64` | 0.00% |
| `num_uppercase_words` | `int64` | 0.00% |
| `suspicious_keyword_count` | `int64` | 0.00% |
| `urgency_score` | `int64` | 0.00% |
| `grammar_score` | `int64` | 0.00% |
| `sender_reputation` | `str` | 0.00% |
| `spoofed_domain` | `str` | 0.00% |
| `sent_date` | `str` | 0.00% |
| `sent_time` | `str` | 0.00% |
| `day_of_week` | `str` | 0.00% |
| `month` | `str` | 0.00% |
| `hour` | `int64` | 0.00% |
| `language` | `str` | 0.00% |
| `email_category` | `str` | 0.00% |
| `device_type` | `str` | 0.00% |
| `email_client` | `str` | 0.00% |
| `phishing_probability` | `int64` | 0.00% |
| `label` | `str` | 0.00% |

**Distribución de etiquetas**

```json
{
  "phishing_probability": {
    "100": 10831,
    "96": 1897,
    "95": 1886,
    "99": 1840,
    "98": 1777,
    "97": 1709,
    "20": 1284,
    "21": 1261,
    "24": 1256,
    "22": 1251,
    "23": 1235,
    "19": 1221,
    "18": 1181,
    "16": 1147,
    "17": 1130,
    "25": 1109,
    "26": 1104,
    "15": 1047,
    "14": 990,
    "27": 980,
    "29": 913,
    "28": 913,
    "30": 844,
    "13": 837,
    "12": 809,
    "31": 717,
    "32": 668,
    "33": 625,
    "11": 611,
    "10": 572
  },
  "label": {
    "Legitimate": 29629,
    "Phishing": 20371
  }
}
```

## email_detection_50k_copy

- Ruta: `notebooks/data/PhishingEmailDetection50KEmails/phishing_email_detection_dataset_v2.csv`
- Formato: CSV (`,`)
- Tamaño: 35,495,577 bytes
- Registros: 50,000
- Columnas: 44
- Filas duplicadas: 0
- Licencia: unknown
- Procedencia: Mismo contenido lógico que email_detection_50k; cambia el fin de línea del cuerpo
- Decisión: `exclude_duplicate`

| Columna | Tipo | Nulos |
|---|---:|---:|
| `email_id` | `str` | 0.00% |
| `sender_name` | `str` | 0.00% |
| `sender_email` | `str` | 0.00% |
| `sender_ip` | `str` | 0.00% |
| `sender_country` | `str` | 0.00% |
| `sender_domain` | `str` | 0.00% |
| `domain_age_days` | `int64` | 0.00% |
| `recipient_email` | `str` | 0.00% |
| `subject` | `str` | 0.00% |
| `email_body` | `str` | 0.00% |
| `contains_link` | `str` | 0.00% |
| `url_domain` | `str` | 42.26% |
| `url_reputation` | `str` | 0.00% |
| `contains_attachment` | `str` | 0.00% |
| `attachment_type` | `str` | 45.39% |
| `brand_impersonated` | `str` | 48.07% |
| `spf_status` | `str` | 0.00% |
| `dkim_status` | `str` | 0.00% |
| `dmarc_status` | `str` | 0.00% |
| `is_html_email` | `str` | 0.00% |
| `email_length` | `int64` | 0.00% |
| `word_count` | `int64` | 0.00% |
| `reading_time_minutes` | `float64` | 0.00% |
| `character_entropy` | `float64` | 0.00% |
| `readability_score` | `int64` | 0.00% |
| `num_links` | `int64` | 0.00% |
| `num_special_characters` | `int64` | 0.00% |
| `num_uppercase_words` | `int64` | 0.00% |
| `suspicious_keyword_count` | `int64` | 0.00% |
| `urgency_score` | `int64` | 0.00% |
| `grammar_score` | `int64` | 0.00% |
| `sender_reputation` | `str` | 0.00% |
| `spoofed_domain` | `str` | 0.00% |
| `sent_date` | `str` | 0.00% |
| `sent_time` | `str` | 0.00% |
| `day_of_week` | `str` | 0.00% |
| `month` | `str` | 0.00% |
| `hour` | `int64` | 0.00% |
| `language` | `str` | 0.00% |
| `email_category` | `str` | 0.00% |
| `device_type` | `str` | 0.00% |
| `email_client` | `str` | 0.00% |
| `phishing_probability` | `int64` | 0.00% |
| `label` | `str` | 0.00% |

**Distribución de etiquetas**

```json
{
  "phishing_probability": {
    "100": 10831,
    "96": 1897,
    "95": 1886,
    "99": 1840,
    "98": 1777,
    "97": 1709,
    "20": 1284,
    "21": 1261,
    "24": 1256,
    "22": 1251,
    "23": 1235,
    "19": 1221,
    "18": 1181,
    "16": 1147,
    "17": 1130,
    "25": 1109,
    "26": 1104,
    "15": 1047,
    "14": 990,
    "27": 980,
    "29": 913,
    "28": 913,
    "30": 844,
    "13": 837,
    "12": 809,
    "31": 717,
    "32": 668,
    "33": 625,
    "11": 611,
    "10": 572
  },
  "label": {
    "Legitimate": 29629,
    "Phishing": 20371
  }
}
```

## spaphish_raw

- Ruta: `notebooks/data/spanish-dataset/SpanishDataset.csv`
- Formato: CSV (`,`)
- Tamaño: 5,098,917 bytes
- Registros: 1,395
- Columnas: 47
- Filas duplicadas: 0
- Licencia: CC BY 4.0
- Procedencia: SpaPhish V5, DOI 10.17632/hz2d6gz7pc.5
- Decisión: `exclude_replaced`

| Columna | Tipo | Nulos |
|---|---:|---:|
| `hash` | `str` | 0.00% |
| `subject` | `str` | 0.22% |
| `body` | `str` | 0.00% |
| `date` | `str` | 1.72% |
| `url_count` | `int64` | 0.00% |
| `urls` | `str` | 13.98% |
| `attachments_count` | `int64` | 0.00% |
| `attachments_types` | `str` | 80.57% |
| `attachments_total_size` | `int64` | 0.00% |
| `attachments_sizes` | `str` | 80.57% |
| `hops_count` | `int64` | 0.00% |
| `Label` | `int64` | 0.00% |
| `authority_A` | `int64` | 0.00% |
| `justif_authority_A` | `str` | 0.00% |
| `social_proof_A` | `int64` | 0.00% |
| `justif_social_proof_A` | `str` | 0.00% |
| `liking_similarity_deception_A` | `int64` | 0.00% |
| `justif_liking_similarity_deception_A` | `str` | 0.00% |
| `commitment_integrity_reciprocation_A` | `int64` | 0.00% |
| `justif_commitment_integrity_reciprocation_A` | `str` | 0.00% |
| `distraction_A` | `int64` | 0.00% |
| `justif_distraction_A` | `str` | 0.36% |
| `authority_B` | `int64` | 0.00% |
| `justif_authority_B` | `str` | 0.00% |
| `social_proof_B` | `int64` | 0.00% |
| `justif_social_proof_B` | `str` | 0.00% |
| `liking_similarity_deception_B` | `int64` | 0.00% |
| `justif_liking_similarity_deception_B` | `str` | 0.00% |
| `commitment_integrity_reciprocation_B` | `int64` | 0.00% |
| `justif_commitment_integrity_reciprocation_B` | `str` | 0.00% |
| `distraction_B` | `int64` | 0.00% |
| `justif_distraction_B` | `str` | 0.22% |
| `authority_C` | `int64` | 0.00% |
| `justif_authority_C` | `str` | 0.00% |
| `social_proof_C` | `int64` | 0.00% |
| `justif_social_proof_C` | `str` | 0.00% |
| `liking_similarity_deception_C` | `int64` | 0.00% |
| `justif_liking_similarity_deception_C` | `str` | 0.00% |
| `commitment_integrity_reciprocation_C` | `int64` | 0.00% |
| `justif_commitment_integrity_reciprocation_C` | `str` | 0.00% |
| `distraction_C` | `int64` | 0.00% |
| `justif_distraction_C` | `str` | 0.00% |
| `authority` | `int64` | 0.00% |
| `social_proof` | `int64` | 0.00% |
| `liking_similarity_deception` | `int64` | 0.00% |
| `commitment_integrity_reciprocation` | `int64` | 0.00% |
| `distraction` | `int64` | 0.00% |

**Distribución de etiquetas**

```json
{
  "Label": {
    "1": 731,
    "0": 664
  }
}
```

## spaphish_v5

- Ruta: `notebooks/data/processed/spaphish_v5/spaphish_v5_corpus.csv`
- Formato: CSV (`,`)
- Tamaño: 3,821,867 bytes
- Registros: 1,395
- Columnas: 8
- Filas duplicadas: 0
- Licencia: CC BY 4.0
- Procedencia: SpaPhish V5 preparado de forma reproducible desde el CSV original
- Decisión: `integrate`

| Columna | Tipo | Nulos |
|---|---:|---:|
| `text_original` | `str` | 0.00% |
| `text` | `str` | 0.00% |
| `target` | `int64` | 0.00% |
| `language` | `str` | 0.00% |
| `source_dataset` | `str` | 0.00% |
| `record_id` | `str` | 0.00% |
| `group_id` | `str` | 0.00% |
| `split` | `str` | 0.00% |

**Distribución de etiquetas**

```json
{
  "target": {
    "1": 731,
    "0": 664
  }
}
```

## spearphishmx_v1

- Ruta: `notebooks/data/spear-pish/SpearPhishMX_dataset_publico.csv`
- Formato: CSV (`;`)
- Tamaño: 5,170,312 bytes
- Registros: 3,006
- Columnas: 17
- Filas duplicadas: 0
- Licencia: CC BY 4.0
- Procedencia: SpearPhishMX V1, DOI 10.17632/h4bxjk84jb.1
- Decisión: `integrate`

| Columna | Tipo | Nulos |
|---|---:|---:|
| `hash` | `str` | 0.00% |
| `id_original` | `int64` | 0.00% |
| `etiqueta` | `int64` | 0.00% |
| `asunto` | `str` | 0.07% |
| `cuerpo_sanitizado` | `str` | 0.00% |
| `fecha` | `float64` | 100.00% |
| `conteo_urls` | `int64` | 0.00% |
| `urls_desactivadas` | `str` | 0.00% |
| `dirigido_a_persona_v2` | `bool` | 0.00% |
| `destinatario_detectado_v2` | `str` | 9.41% |
| `destinatario_tiene_apellido_v2` | `bool` | 0.00% |
| `destinatario_normalizado` | `str` | 0.00% |
| `conteo_adjuntos` | `int64` | 0.00% |
| `tipos_adjuntos` | `float64` | 100.00% |
| `tamano_total_adjuntos` | `int64` | 0.00% |
| `tamanos_adjuntos` | `float64` | 100.00% |
| `conteo_saltos` | `float64` | 100.00% |

**Distribución de etiquetas**

```json
{
  "etiqueta": {
    "1": 1891,
    "0": 1115
  }
}
```

## sms_spam_5971

- Ruta: `notebooks/data/spam/Dataset_5971.csv`
- Formato: CSV (`,`)
- Tamaño: 595,987 bytes
- Registros: 5,971
- Columnas: 5
- Filas duplicadas: 17
- Licencia: unknown
- Procedencia: No documentada en el repositorio
- Decisión: `integrate_ham_smishing_provisional`

| Columna | Tipo | Nulos |
|---|---:|---:|
| `LABEL` | `str` | 0.00% |
| `TEXT` | `str` | 0.00% |
| `URL` | `str` | 0.00% |
| `EMAIL` | `str` | 0.00% |
| `PHONE` | `str` | 0.00% |

**Distribución de etiquetas**

```json
{
  "LABEL": {
    "ham": 4844,
    "Smishing": 616,
    "spam": 466,
    "Spam": 23,
    "smishing": 22
  }
}
```

## spam_spanish

- Ruta: `notebooks/data/spam/data.csv`
- Formato: CSV (`,`)
- Tamaño: 1,304,717 bytes
- Registros: 15,016
- Columnas: 2
- Filas duplicadas: 266
- Licencia: unknown
- Procedencia: No documentada; 0/1 representa spam, no una modalidad verificable de phishing
- Decisión: `exclude_ambiguous`

| Columna | Tipo | Nulos |
|---|---:|---:|
| `text` | `str` | 0.00% |
| `labels` | `int64` | 0.00% |

**Distribución de etiquetas**

```json
{
  "labels": {
    "1": 7982,
    "0": 7034
  }
}
```

## spam_multilingual_augmented

- Ruta: `notebooks/data/spam/data-augmented.csv`
- Formato: CSV (`,`)
- Tamaño: 14,234,243 bytes
- Registros: 5,572
- Columnas: 23
- Filas duplicadas: 0
- Licencia: unknown
- Procedencia: No documentada; traducciones automáticas y solapamiento con sms_spam_5971
- Decisión: `exclude_ambiguous`

| Columna | Tipo | Nulos |
|---|---:|---:|
| `Unnamed: 0` | `int64` | 0.00% |
| `labels` | `str` | 0.00% |
| `text` | `str` | 0.00% |
| `text_hi` | `str` | 0.00% |
| `text_de` | `str` | 0.00% |
| `text_fr` | `str` | 0.00% |
| `text_es` | `str` | 0.00% |
| `text_zh` | `str` | 0.47% |
| `text_ar` | `str` | 0.02% |
| `text_bn` | `str` | 0.00% |
| `text_ru` | `str` | 0.00% |
| `text_pt` | `str` | 0.00% |
| `text_ja` | `str` | 0.00% |
| `text_id` | `str` | 0.00% |
| `text_ur` | `str` | 0.00% |
| `text_pa` | `str` | 0.00% |
| `text_jv` | `str` | 0.00% |
| `text_tr` | `str` | 0.00% |
| `text_ko` | `str` | 1.00% |
| `text_mr` | `str` | 0.00% |
| `text_uk` | `str` | 0.00% |
| `text_sv` | `str` | 0.00% |
| `text_no` | `str` | 0.00% |

**Distribución de etiquetas**

```json
{
  "labels": {
    "ham": 4825,
    "spam": 747
  }
}
```

## phishling_es

- Ruta: `notebooks/datasets-phishing-es/data/phishling_es.csv`
- Formato: CSV (`,`)
- Tamaño: 14,488 bytes
- Registros: 25
- Columnas: 17
- Filas duplicadas: 0
- Licencia: CC BY 4.0
- Procedencia: Hugging Face dana4programming/PhishLing_ES_Phishing_Linguistic_Analysis
- Decisión: `integrate_confirmed_only`

| Columna | Tipo | Nulos |
|---|---:|---:|
| `ID` | `str` | 0.00% |
| `Fecha` | `str` | 0.00% |
| `Asunto` | `str` | 0.00% |
| `Nombre remitente` | `str` | 0.00% |
| `Dominio remitente` | `str` | 0.00% |
| `Patrón de remitente` | `str` | 8.00% |
| `Tipo de engaño` | `str` | 0.00% |
| `Estrategia de urgencia` | `str` | 0.00% |
| `Manipulación de caracteres` | `str` | 0.00% |
| `Registro lingüístico` | `str` | 0.00% |
| `Personalización` | `str` | 0.00% |
| `Idioma` | `str` | 0.00% |
| `Dominio coherente con marca` | `str` | 0.00% |
| `Notas lingüísticas` | `str` | 0.00% |
| `Veredicto final` | `str` | 0.00% |
| `Infraestructura compartida` | `str` | 0.00% |
| `Riesgo` | `str` | 0.00% |

**Distribución de etiquetas**

```json
{
  "Veredicto final": {
    "Phishing confirmado": 12,
    "Ambiguo": 9,
    "Spam comercial agresivo": 4
  }
}
```

## imc25_smishing

- Ruta: `notebooks/datasets-phishing-es/data/imc25_smishing.csv`
- Formato: CSV (`,`)
- Tamaño: 9,462,365 bytes
- Registros: 33,869
- Columnas: 12
- Filas duplicadas: 3,063
- Licencia: CC BY 4.0
- Procedencia: GitHub reportsmishing/Smishing-Dataset-IMC25 y DOI 10.1145/3730567.3764431
- Decisión: `integrate`

| Columna | Tipo | Nulos |
|---|---:|---:|
| `time` | `str` | 8.56% |
| `sender_id` | `str` | 52.54% |
| `telephone_number_type` | `str` | 55.00% |
| `original_network_name` | `str` | 67.44% |
| `original_network_country` | `str` | 66.64% |
| `text` | `str` | 0.00% |
| `translation` | `str` | 65.42% |
| `language` | `str` | 0.24% |
| `url_shortener` | `str` | 81.84% |
| `named_entity` | `str` | 26.29% |
| `scam_type` | `str` | 0.24% |
| `lure_principles` | `str` | 4.26% |

**Distribución de etiquetas**

```json
{
  "scam_type": {
    "banking": 15277,
    "others": 6922,
    "delivery": 3810,
    "government": 3248,
    "telecom": 2226,
    "spam": 1710,
    "wrong number": 332,
    "hey mum/dad": 263,
    "nan": 81
  }
}
```
