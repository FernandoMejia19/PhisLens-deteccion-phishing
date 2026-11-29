from datetime import UTC, datetime

from information_extraction.config import TRUSTED_SOURCES
from information_extraction.service import NewsService, classify, classify_methods, clean_text, safe_link


def test_classifies_phishing_and_impersonation() -> None:
    categories, score = classify(
        "Phishing campaign impersonates a trusted provider",
        "The campaign uses social engineering to steal credentials.",
    )
    assert "phishing" in categories
    assert "suplantacion" in categories
    assert "ingenieria_social" in categories
    assert score > 0


def test_classifies_specific_phishing_methods() -> None:
    methods = classify_methods(
        "Campaña de smishing por WhatsApp",
        "Los mensajes de texto suplantan a una entidad bancaria.",
    )
    assert "smishing_whatsapp" in methods
    assert "email_phishing" not in methods

    assert "quishing" in classify_methods(
        "Alerta de quishing",
        "El código QR conduce a una página de phishing.",
    )


def test_rejects_external_or_insecure_links() -> None:
    cisa = TRUSTED_SOURCES[0]
    assert safe_link("https://www.cisa.gov/news/example", cisa)
    assert safe_link("http://www.cisa.gov/news/example", cisa) is None
    assert safe_link("https://evil.example/phishing", cisa) is None


def test_strips_remote_html() -> None:
    assert clean_text("<p>Alerta <script>bad()</script><b>real</b></p>") == "Alerta real"


def test_selects_six_and_limits_source_dominance() -> None:
    items = []
    for index in range(8):
        items.append(
            {
                "url": f"https://www.microsoft.com/item-{index}",
                "source": "Microsoft Security Blog",
                "published_at": datetime(2026, 11, 20 - index, tzinfo=UTC).isoformat(),
                "relevance_score": 5,
            }
        )
    for index in range(3):
        items.append(
            {
                "url": f"https://www.cisa.gov/item-{index}",
                "source": "CISA",
                "published_at": datetime(2026, 11, 10 - index, tzinfo=UTC).isoformat(),
                "relevance_score": 5,
            }
        )
    selected = NewsService.select_items(items, 6)
    assert len(selected) == 6
    assert sum(item["source"] == "Microsoft Security Blog" for item in selected) == 3
    assert sum(item["source"] == "CISA" for item in selected) == 3


def test_filters_by_method_and_language() -> None:
    items = [
        {"methods": ["vishing"], "language": "es"},
        {"methods": ["vishing"], "language": "en"},
        {"methods": ["quishing"], "language": "es"},
    ]
    assert NewsService.filter_items(items, "vishing", "es") == [items[0]]
