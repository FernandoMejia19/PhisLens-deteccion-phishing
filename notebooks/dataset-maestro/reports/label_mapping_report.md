# Homologación de etiquetas

La homologación usa únicamente evidencia explícita. `unknown` significa phishing cuya modalidad no puede
determinarse; no se reemplaza por `generic_phishing`. El tema del engaño se conserva en `attack_objective` y
no se confunde con el canal ni con la modalidad.

Las etiquetas `spam` se excluyen porque publicidad no solicitada no demuestra phishing. Los veredictos ambiguos
de PhishLing-ES también se excluyen. La correspondencia completa está en `processed/label_mapping.csv`.

Si en el futuro un registro admite varias modalidades verificables, deberá añadirse una tabla secundaria
`record_phishing_types` en vez de concatenar categorías dentro de una sola celda.
