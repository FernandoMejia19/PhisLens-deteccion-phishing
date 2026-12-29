# Evolución arquitectónica de PhisLens

El objetivo es analizar mensajes de distintos canales y combinar señales independientes de contenido, identidad, enlaces y calidad de la información. Cada resultado debe conservar su origen, versión y límites de disponibilidad.

| Fase | Estado | Resultado |
| --- | --- | --- |
| 0. Diagnóstico | Concluida | [Diagnóstico del estado actual](fase-00-diagnostico/diagnostico-estado-actual.md) |
| 1A. Diseño del contrato de entrada, procedencia y disponibilidad | Diseño aprobado como referencia de 1B | [Contrato, versiones e idempotencia](fase-01-contrato-normalizacion/diseno-contrato-entrada.md), [matriz de disponibilidad](fase-01-contrato-normalizacion/matriz-disponibilidad.md), [matriz de compatibilidad](fase-01-contrato-normalizacion/matriz-compatibilidad.md) y [plan de pruebas](fase-01-contrato-normalizacion/plan-pruebas.md) |
| 1B.1 y 1B.1-R. Contrato y correcciones | Aprobadas | Contrato opcional, precedencia de asunto y remitente asociado a su declaración |
| 1B.2 y 1B.2-R. Persistencia, concurrencia y correcciones | Aprobadas | [Operación de SQLite, esquema y retención](fase-01-contrato-normalizacion/persistencia-ocr-1b2.md) |
| 1B.3. Integración del frontend | Aprobada para el piloto optativo | [Uso del modo canónico y prueba de navegador](../../frontend/README.md#modo-con-revisión-y-recuperación-ocr) |
| 1C.1. Preparación y auditoría del corpus externo | Protocolo preparado, corpus pendiente | [Diseño, condiciones de admisión y auditoría](../../notebooks/modelado-experimental/validacion-externa/PROTOCOLO_CORPUS_1C1.md) |
| Fases posteriores. Identidad, contenido, URLs y decisión | Secuencia propuesta | Evolución de analizadores, evaluación y política de decisión |

## Aprobado

- Avanzar hacia arquitectura híbrida y multicapa, empezando por el contrato de entrada, procedencia y disponibilidad.
- Mantener RF-012 `features_005` como predeterminado y B3 `b3_word_char` como referencia congelada. Preservar artefactos, preprocesamiento, características y umbral.
- `subject` es exclusivo de `email`; SMS, WhatsApp y general usan `not_applicable` sin valor. En OCR sólo se habilita después de confirmar email. Ni un asunto rechazado ni uno no aplicable alimentan analizadores.

## Decisiones consolidadas para el piloto local

- Unión discriminada de Pydantic, motivos por estado y referencias que deben resolver a una fuente del mismo análisis.
- Contrato optativo por query en rutas modernas con marcador y validación de respuesta. Mantener las formas v1 y aprobar de manera explícita el cambio de comportamiento que evita usar asuntos incompatibles en el modo heredado.
- Versiones inmutables y recálculo tras confirmar. SQLite de aplicación para OCR canónico en un host, con reserva y publicación transaccionales. Límite provisional de 30 minutos por análisis y replay de hasta 10 minutos dentro de ese plazo. La imagen sólo permanece durante OCR.
- Plan de aceptación con dobles, pruebas de reinicio/concurrencia, navegador, OCR real local y paridad RF-012/B3. La revisión actual fue documental.

La Etapa 1B.3 está cerrada para el piloto optativo. V1 sigue siendo el modo predeterminado y la observación heredada pilot-whatsapp permanece abierta. El [diagnóstico consolidado](estado-consolidado-piloto-1b3.md) recoge resultados y límites. La Etapa 1C.1 dispone de protocolo y auditoría complementaria. Faltan fuentes autorizadas y revisores independientes para admitir muestras. La evaluación pareada requiere autorización explícita.
