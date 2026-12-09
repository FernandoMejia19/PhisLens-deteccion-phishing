# Análisis y selección de variables

El contenido principal recomendado es `subject` + `message`, manteniendo ambos campos separados. Los conteos
estructurales se recalculan con una misma regla para todas las fuentes. `sender`, `url` y `phone` requieren
transformaciones que eviten memorizar entidades concretas. `channel` y `language` sirven para enrutamiento,
análisis estratificado y, tras una ablación, como contexto.

`date`, destinatario, licencia y advertencias de calidad se conservan como metadatos. `source_dataset`, IDs,
etiqueta original y grupos nunca deben ser predictores. Las variables del corpus de 50 mil correos que parecen
derivar de la etiqueta (`phishing_probability`, reputación y autenticación) no se integran como features para
evitar fuga.

El detalle editable está en `processed/data_dictionary.csv`.
