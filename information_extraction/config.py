"""Fuentes y vocabulario del agregador de noticias."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TrustedSource:
    key: str
    name: str
    feed_url: str
    website: str
    allowed_hosts: tuple[str, ...]
    source_type: str
    language: str
    default_methods: tuple[str, ...] = ()


TRUSTED_SOURCES = (
    TrustedSource(
        key="cisa",
        name="CISA",
        feed_url="https://www.cisa.gov/cybersecurity-advisories/all.xml",
        website="https://www.cisa.gov/",
        allowed_hosts=("cisa.gov", "www.cisa.gov"),
        source_type="agencia_gubernamental",
        language="en",
    ),
    TrustedSource(
        key="ncsc_uk",
        name="NCSC UK",
        feed_url="https://www.ncsc.gov.uk/api/1/services/v1/news-rss-feed.xml",
        website="https://www.ncsc.gov.uk/",
        allowed_hosts=("ncsc.gov.uk", "www.ncsc.gov.uk"),
        source_type="agencia_gubernamental",
        language="en",
    ),
    TrustedSource(
        key="ftc",
        name="FTC Consumer Advice",
        feed_url="https://www.consumer.ftc.gov/blog/gd-rss.xml",
        website="https://consumer.ftc.gov/consumer-alerts",
        allowed_hosts=("consumer.ftc.gov", "www.consumer.ftc.gov", "ftc.gov", "www.ftc.gov"),
        source_type="agencia_gubernamental",
        language="en",
    ),
    TrustedSource(
        key="microsoft_security",
        name="Microsoft Security Blog",
        feed_url="https://www.microsoft.com/en-us/security/blog/feed/",
        website="https://www.microsoft.com/en-us/security/blog/",
        allowed_hosts=("microsoft.com", "www.microsoft.com"),
        source_type="inteligencia_de_amenazas",
        language="en",
    ),
    TrustedSource(
        key="microsoft_phishing",
        name="Microsoft Security Blog",
        feed_url="https://www.microsoft.com/en-us/security/blog/tag/phishing/feed/",
        website="https://www.microsoft.com/en-us/security/blog/tag/phishing/",
        allowed_hosts=("microsoft.com", "www.microsoft.com"),
        source_type="inteligencia_de_amenazas",
        language="en",
    ),
    TrustedSource(
        key="incibe_avisos",
        name="INCIBE Avisos",
        feed_url="https://www.incibe.es/ciudadania/avisos/feed",
        website="https://www.incibe.es/ciudadania/avisos",
        allowed_hosts=("incibe.es", "www.incibe.es"),
        source_type="agencia_gubernamental",
        language="es",
    ),
    TrustedSource(
        key="incibe_empresas",
        name="INCIBE Empresas",
        feed_url="https://www.incibe.es/empresas/blog/feed",
        website="https://www.incibe.es/empresas/blog",
        allowed_hosts=("incibe.es", "www.incibe.es"),
        source_type="agencia_gubernamental",
        language="es",
    ),
    TrustedSource(
        key="welivesecurity_es",
        name="WeLiveSecurity en Español",
        feed_url="https://www.welivesecurity.com/la-es/feed/",
        website="https://www.welivesecurity.com/es/",
        allowed_hosts=("welivesecurity.com", "www.welivesecurity.com"),
        source_type="inteligencia_de_amenazas",
        language="es",
    ),
    TrustedSource(
        key="kaspersky_latam",
        name="Kaspersky Latinoamérica",
        feed_url="https://latam.kaspersky.com/blog/feed/",
        website="https://latam.kaspersky.com/blog/",
        allowed_hosts=("latam.kaspersky.com", "kaspersky.com", "www.kaspersky.com"),
        source_type="inteligencia_de_amenazas",
        language="es",
    ),
    TrustedSource(
        key="kaspersky_phishing",
        name="Kaspersky Latinoamérica",
        feed_url="https://latam.kaspersky.com/blog/tag/phishing/feed/",
        website="https://latam.kaspersky.com/blog/tag/phishing/",
        allowed_hosts=("latam.kaspersky.com", "kaspersky.com", "www.kaspersky.com"),
        source_type="inteligencia_de_amenazas",
        language="es",
    ),
    TrustedSource(
        key="kaspersky_vishing",
        name="Kaspersky Latinoamérica",
        feed_url="https://latam.kaspersky.com/blog/tag/vishing/feed/",
        website="https://latam.kaspersky.com/blog/tag/vishing/",
        allowed_hosts=("latam.kaspersky.com", "kaspersky.com", "www.kaspersky.com"),
        source_type="inteligencia_de_amenazas",
        language="es",
        default_methods=("vishing",),
    ),
    TrustedSource(
        key="kaspersky_smishing",
        name="Kaspersky Latinoamérica",
        feed_url="https://latam.kaspersky.com/blog/tag/smishing/feed/",
        website="https://latam.kaspersky.com/blog/tag/smishing/",
        allowed_hosts=("latam.kaspersky.com", "kaspersky.com", "www.kaspersky.com"),
        source_type="inteligencia_de_amenazas",
        language="es",
        default_methods=("smishing_whatsapp",),
    ),
    TrustedSource(
        key="kaspersky_spear_phishing",
        name="Kaspersky Latinoamérica",
        feed_url="https://latam.kaspersky.com/blog/tag/spear-phishing/feed/",
        website="https://latam.kaspersky.com/blog/tag/spear-phishing/",
        allowed_hosts=("latam.kaspersky.com", "kaspersky.com", "www.kaspersky.com"),
        source_type="inteligencia_de_amenazas",
        language="es",
        default_methods=("spear_phishing",),
    ),
    TrustedSource(
        key="kaspersky_bec",
        name="Kaspersky Latinoamérica",
        feed_url="https://latam.kaspersky.com/blog/tag/bec/feed/",
        website="https://latam.kaspersky.com/blog/tag/bec/",
        allowed_hosts=("latam.kaspersky.com", "kaspersky.com", "www.kaspersky.com"),
        source_type="inteligencia_de_amenazas",
        language="es",
        default_methods=("bec",),
    ),
    TrustedSource(
        key="kaspersky_whatsapp",
        name="Kaspersky Latinoamérica",
        feed_url="https://latam.kaspersky.com/blog/tag/whatsapp/feed/",
        website="https://latam.kaspersky.com/blog/tag/whatsapp/",
        allowed_hosts=("latam.kaspersky.com", "kaspersky.com", "www.kaspersky.com"),
        source_type="inteligencia_de_amenazas",
        language="es",
    ),
    TrustedSource(
        key="kaspersky_qr",
        name="Kaspersky Latinoamérica",
        feed_url="https://latam.kaspersky.com/blog/tag/qr/feed/",
        website="https://latam.kaspersky.com/blog/tag/qr/",
        allowed_hosts=("latam.kaspersky.com", "kaspersky.com", "www.kaspersky.com"),
        source_type="inteligencia_de_amenazas",
        language="es",
        default_methods=("quishing",),
    ),
    TrustedSource(
        key="kaspersky_social_media",
        name="Kaspersky Latinoamérica",
        feed_url="https://latam.kaspersky.com/blog/tag/social-media/feed/",
        website="https://latam.kaspersky.com/blog/tag/social-media/",
        allowed_hosts=("latam.kaspersky.com", "kaspersky.com", "www.kaspersky.com"),
        source_type="inteligencia_de_amenazas",
        language="es",
    ),
)


CATEGORY_TERMS: dict[str, tuple[str, ...]] = {
    "phishing": (
        "phishing",
        "credential theft",
        "credential stealing",
        "credential harvesting",
        "robo de credenciales",
        "aitm",
        "adversary-in-the-middle",
    ),
    "smishing": (
        "smishing",
        "sms phishing",
        "text message scam",
        "text scam",
        "fraude por sms",
        "mensaje de texto fraudulento",
    ),
    "quishing": (
        "quishing",
        "qr phishing",
        "qr code phishing",
        "malicious qr",
        "código qr malicioso",
    ),
    "suplantacion": (
        "impersonation",
        "impersonator",
        "impersonating",
        "impersonates",
        "spoofing",
        "suplantación",
        "suplantacion",
        "hacerse pasar",
        "business email compromise",
        "bec scam",
    ),
    "ingenieria_social": (
        "social engineering",
        "ingeniería social",
        "ingenieria social",
        "spear phishing",
        "vishing",
        "voice phishing",
        "phishing-as-a-service",
        "phaas",
    ),
}


METHODS: dict[str, dict[str, object]] = {
    "email_phishing": {
        "label": "Phishing por correo",
        "description": "Correos fraudulentos, adjuntos, enlaces y robo de credenciales.",
        "terms": (
            "email phishing", "phishing email", "email-based phishing", "correo de phishing",
            "correo electrónico de phishing", "correos fraudulentos", "correo fraudulento",
            "malicious email", "credential phishing", "email threat", "factura falsa",
            "por correo", "correo electrónico", "correo electronico", "spoofing de email",
            "email spoofing", "bandeja de entrada", "pdf malicioso", "amenazas por correo",
        ),
    },
    "smishing_whatsapp": {
        "label": "Smishing, SMS y WhatsApp",
        "description": "Suplantación mediante SMS, WhatsApp, Telegram u otra mensajería.",
        "terms": (
            "smishing", "sms phishing", "text message scam", "text scam", "fraude por sms",
            "mensaje de texto", "mensajes de texto", "whatsapp", "telegram", "mensajería instantánea",
            "mensajeria instantanea", "cuenta de whatsapp", "falso sms",
        ),
    },
    "quishing": {
        "label": "Quishing o QR phishing",
        "description": "Códigos QR usados para redirigir a sitios o flujos maliciosos.",
        "terms": (
            "quishing", "qr phishing", "qr code phishing", "malicious qr", "código qr",
            "codigo qr", "qr malicioso", "phishing mediante qr",
        ),
    },
    "spear_phishing": {
        "label": "Spear phishing y whaling",
        "description": "Campañas dirigidas contra personas, cargos u organizaciones concretas.",
        "terms": (
            "spear phishing", "spear-phishing", "targeted phishing", "phishing dirigido",
            "phishing selectivo", "whaling", "caza de ballenas",
        ),
    },
    "vishing": {
        "label": "Vishing o phishing por voz",
        "description": "Llamadas y mensajes de voz que suplantan a entidades o personas.",
        "terms": (
            "vishing", "voice phishing", "phone scam", "scam call", "llamada fraudulenta",
            "llamadas fraudulentas", "fraude telefónico", "fraude telefonico", "llamada telefónica",
        ),
    },
    "bec": {
        "label": "BEC y fraude del CEO",
        "description": "Suplantación de directivos, proveedores o cuentas corporativas.",
        "terms": (
            "business email compromise", "bec scam", "bec attack", "fraude del ceo", "fraude ceo",
            "correo corporativo comprometido", "suplantación de proveedor", "supplier impersonation",
            "invoice fraud", "fraude de facturas",
        ),
    },
    "social_media": {
        "label": "Phishing en redes sociales",
        "description": "Perfiles, anuncios y mensajes privados que suplantan identidades.",
        "terms": (
            "social media phishing", "social media scam", "redes sociales", "perfil falso",
            "cuenta falsa", "anuncio falso", "imposter ad", "direct message scam",
        ),
    },
}


def method_catalog() -> list[dict[str, object]]:
    return [
        {"id": method_id, "label": str(data["label"]), "description": str(data["description"])}
        for method_id, data in METHODS.items()
    ]

DEFAULT_LIMIT = 6
MAX_LIMIT = 12
CACHE_TTL_SECONDS = 60 * 60 * 6
