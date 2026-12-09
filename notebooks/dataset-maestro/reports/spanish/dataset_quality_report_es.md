# Auditoría del dataset maestro exclusivamente en español

## Resultado

- Registros aceptados: **8,042** de 93,764 integrados previamente.
- Legítimos: **1,737**.
- Phishing: **6,305**.
- Modalidad conocida: **5,598**.
- Modalidad desconocida: **707**.
- Provisionales conservados sólo en el maestro: **0**.
- Dataset binario verificado: **8,042**.
- Dataset de modalidades conocidas: **5,598**.
- Grupos duplicados exactos: **529**.
- Candidatos similares: **77**.
- Conflictos de etiqueta exactos: **0**.

## Fuentes españolas aceptadas

| Fuente | Registros |
|---|---:|
| `imc25_smishing` | 3,715 |
| `spearphishmx_v1` | 2,969 |
| `spaphish_v5` | 1,355 |
| `phishling_es` | 3 |

## Modalidades

| Modalidad | Registros |
|---|---:|
| `smishing` | 3,715 |
| `spear_phishing` | 1,883 |
| `not_applicable` | 1,737 |
| `unknown` | 707 |

## Suficiencia para experimentos

El archivo binario puede utilizarse para experimentos iniciales si ambas clases conservan volumen suficiente y
la partición se realiza por `related_group_id`. El clasificador de modalidades sólo debe comenzar si cada clase
conocida tiene soporte razonable; las clases ausentes o pequeñas no deben inventarse ni combinarse por comodidad.
Los registros `unknown` permanecen en el maestro para análisis abierto, pero se excluyen del entrenamiento
multiclase supervisado.

## Riesgos

- La asociación entre fuente y clase puede permitir que el modelo aprenda procedencia.
- Los textos cortos y bilingües se excluyen conservadoramente, reduciendo cobertura.
- Los datos provisionales no entran en las vistas de entrenamiento.
- No se aplicó balanceo, SMOTE ni partición definitiva.
