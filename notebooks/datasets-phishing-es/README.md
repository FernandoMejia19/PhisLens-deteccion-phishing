# Datasets de phishing en español por modalidad

Esta carpeta documenta una selección pequeña de datasets complementarios a SpaPhish/SpearPhishMX. La búsqueda se cerró el **29 de noviembre de 2026**. Se priorizaron datos reales, español, procedencia verificable, licencia explícita y etiquetas útiles para distinguir modalidades o subtipos.

## Contenido

| Cuaderno | Dataset | Modalidad | Resultado |
|---|---|---|---|
| `00_comparativo.ipynb` | comparación | todas | arquitectura y selección final |
| `01_phishling_es.ipynb` | PhishLing-ES | correo | útil sólo como apoyo cualitativo |
| `02_imc25_smishing_es.ipynb` | IMC25 | smishing | recomendado; 4.639 mensajes ES |
| `03_habla_vishing_auxiliar.ipynb` | HABLA | voz | anti-spoofing auxiliar, no vishing real |
| `04_cic_trap4phish_quishing.ipynb` | CIC-Trap4Phish | quishing | recomendado para módulo QR/URL |

Los CSV pequeños de PhishLing-ES e IMC25 se incluyen en `data/` para que el análisis sea reproducible. HABLA y CIC-Trap4Phish no se descargan por su tamaño; sus cuadernos analizan las cifras y metadatos publicados.

## Conclusión corta

- **Mejor nuevo dataset en español:** IMC25, para smishing multiclase.
- **Mejor dataset para quishing:** CIC-Trap4Phish, aunque no es lingüístico ni específicamente español.
- **Voz:** HABLA detecta audio falso en español, pero no contiene llamadas de vishing.
- **Correo:** PhishLing-ES es demasiado pequeño y no tiene negativos; SpaPhish y SpearPhishMX siguen siendo superiores.

## Reproducción

```powershell
python notebooks/datasets-phishing-es/build_notebooks.py
jupyter nbconvert --to notebook --execute --inplace notebooks/datasets-phishing-es/*.ipynb
```

Los cuadernos no abren URLs maliciosas ni ejecutan adjuntos. En IMC25 las URLs y datos personales están sustituidos por marcadores.

## Fuentes principales

- [PhishLing-ES (Hugging Face)](https://huggingface.co/datasets/dana4programming/PhishLing_ES_Phishing_Linguistic_Analysis)
- [IMC25 Smishing (GitHub)](https://github.com/reportsmishing/Smishing-Dataset-IMC25) y [artículo](https://doi.org/10.1145/3730567.3764431)
- [HABLA (Zenodo)](https://doi.org/10.5281/zenodo.7370804) y [artículo](https://doi.org/10.21437/Interspeech.2023-2272)
- [CIC-Trap4Phish (UNB)](https://www.unb.ca/cic/datasets/trap4phish2025.html)
