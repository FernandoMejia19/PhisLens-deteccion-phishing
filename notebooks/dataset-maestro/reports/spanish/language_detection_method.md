# Identificación de idioma para el corpus español

## Herramienta

- Biblioteca: `lingua-language-detector`
- Versión: `2.2.0`
- Modo: alta precisión, todos los idiomas hablados para la decisión general.
- Detector auxiliar: español, inglés, portugués, catalán, francés, italiano, alemán, neerlandés y vasco para estimar mezcla.

## Preparación exclusiva para detectar idioma

Se decodifican entidades HTML, se normaliza Unicode NFKC y se retiran temporalmente URLs, correos, teléfonos,
marcadores técnicos y códigos alfanuméricos. El texto original almacenado no se modifica ni traduce.

## Umbrales

- Contenido mínimo: 30 letras y 4 palabras.
- Español directo: confianza ≥ 0.70 y margen sobre el segundo idioma ≥ 0.15.
- Español de alta confianza: confianza ≥ 0.90 y margen ≥ 0.50; prevalece sobre segmentos técnicos aislados.
- Principalmente español: participación estimada ≥ 0.75 y confianza española ≥ 0.45.
- Bilingüe rechazado: al menos cuatro palabras españolas y cuatro de otro idioma, con participación española entre 0.30 y 0.75.
- Discrepancia declarada: si una fuente no declara español pero el detector sí, se segmenta el contenido y se rechaza cuando la participación española es menor a 60 % con suficiente texto en ambos idiomas.
- Inglés u otro idioma: confianza del primer idioma ≥ 0.55.
- El resto se clasifica como indeterminado y se excluye.

La columna de idioma original se conserva como `declared_language`, pero nunca decide por sí sola la inclusión.
