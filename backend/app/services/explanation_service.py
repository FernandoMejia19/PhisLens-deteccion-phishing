from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    code: str
    title: str
    detail: str
    pattern: re.Pattern[str]


RULES = (
    Rule("urgency", "Urgencia o presión", "El mensaje intenta que la persona actúe con rapidez.", re.compile(r"(?i)\b(urgente|inmediatamente|ahora|hoy|últim[oa] aviso|immediately|urgent)\b")),
    Rule("account_threat", "Amenaza sobre una cuenta", "Se menciona bloqueo, cierre o suspensión de una cuenta.", re.compile(r"(?i)\b(bloquead[ao]|suspendid[ao]|suspender|cerrar(?:emos)?|desactivad[ao]|block(?:ed)?|suspend(?:ed)?)\b")),
    Rule("credentials", "Solicitud de credenciales", "Se solicitan o mencionan contraseñas o datos de acceso.", re.compile(r"(?i)\b(contrase(?:ña|na)|password|credenciales?|inicia(?:r)? sesi[oó]n|login)\b")),
    Rule("verification_code", "Solicitud de código", "Se solicita un código de verificación o de un solo uso.", re.compile(r"(?i)\b(c[oó]digo (?:de )?(?:verificaci[oó]n|seguridad|confirmaci[oó]n)|otp|verification code)\b")),
    Rule("suspicious_link", "Enlace en el mensaje", "El contenido incluye una dirección web; conviene comprobar el dominio antes de abrirla.", re.compile(r"(?i)(?:https?://|www\.|\b[\w.-]+\.(?:com|net|org|co|io|mx|ec|info|es)\b)")),
    Rule("prize", "Premio o promoción inesperada", "Se menciona un premio, sorteo u oferta inesperada.", re.compile(r"(?i)\b(premio|ganador(?:a)?|sorteo|regalo|bono|prize|winner)\b")),
    Rule("impersonation", "Posible suplantación institucional", "El mensaje afirma representar a una entidad o área de soporte.", re.compile(r"(?i)\b(banco|servicio de rentas|polic[ií]a|soporte t[eé]cnico|seguridad de (?:tu|su) cuenta|bank|technical support)\b")),
    Rule("payment", "Solicitud de pago o transferencia", "Se solicita dinero, un pago o una transferencia.", re.compile(r"(?i)\b(transferencia|dep[oó]sito|pago|pagar|dinero|cuenta bancaria|transfer|payment|wallet)\b")),
)


def detected_indicators(text: str) -> list[dict[str, object]]:
    indicators = []
    for rule in RULES:
        evidence: list[str] = []
        for match in rule.pattern.finditer(text):
            value = match.group(0).strip()
            if value.casefold() not in {item.casefold() for item in evidence}:
                evidence.append(value[:120])
            if len(evidence) == 3:
                break
        if evidence:
            indicators.append({"code": rule.code, "title": rule.title, "detail": rule.detail, "evidence": evidence})
    return indicators


def user_explanation(is_phishing: bool, indicators: list[dict[str, object]], model_id: str = "RF-012") -> str:
    model_text = f"{model_id} clasificó el contenido como posible phishing." if is_phishing else f"{model_id} no encontró indicios suficientes para clasificar el contenido como phishing."
    if indicators:
        return f"{model_text} Además, las reglas de apoyo detectaron {len(indicators)} indicador(es) visible(s). Estos patrones orientan la revisión, pero no prueban por sí solos que exista fraude."
    return f"{model_text} Las reglas de apoyo no encontraron indicadores concretos de la lista evaluada; esto no garantiza que el mensaje sea legítimo."


def recommendations(is_phishing: bool, indicators: list[dict[str, object]]) -> list[str]:
    values = ["No abras enlaces ni descargues archivos hasta verificar al remitente por un canal oficial.", "No compartas contraseñas, códigos de verificación ni datos bancarios por mensaje.", "Si el mensaje dice representar a una institución, entra escribiendo tú mismo su dirección oficial."]
    if not is_phishing:
        values[0] = "Aunque el modelo no marcó el mensaje, verifica remitente, enlaces y solicitudes antes de actuar."
    if any(item["code"] == "payment" for item in indicators):
        values.append("Confirma cualquier pago o transferencia hablando directamente con la persona o entidad.")
    return values
