from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys


MODULE_PATH = Path(__file__).parents[1] / "ocr-phishing" / "structured_ocr_extraction.py"
SPEC = spec_from_file_location("structured_ocr_extraction", MODULE_PATH)
assert SPEC and SPEC.loader
MODULE = module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)

OCRRegion = MODULE.OCRRegion
classify_capture = MODULE.classify_capture
extract_email = MODULE.extract_email
extract_whatsapp = MODULE.extract_whatsapp


def region(text: str, x: float, y: float, width: float = 220) -> OCRRegion:
    return OCRRegion(text=text, confidence=0.95, x_min=x, x_max=x + width, y_min=y, y_max=y + 24)


def test_classifies_and_extracts_email() -> None:
    regions = [
        region("Asunto: Verifica tu cuenta", 10, 10),
        region("De: Soporte <soporte@example.com>", 10, 50),
        region("Para: usuario@example.org", 10, 80),
        region("Cuerpo del correo:", 10, 120),
        region("Ingresa únicamente desde el sitio oficial", 10, 150, 400),
    ]
    assert classify_capture(regions)["document_type"] == "email"
    result = extract_email(regions)["email"]
    assert result["subject"] == "Verifica tu cuenta"
    assert result["sender"]["email"] == "soporte@example.com"
    assert result["recipients"] == ["usuario@example.org"]
    assert result["body"] == "Ingresa únicamente desde el sitio oficial"


def test_classifies_and_extracts_whatsapp_conversation() -> None:
    regions = [
        region("Abuela", 380, 10),
        region("en línea", 380, 38),
        region("22 DE AGOSTO DE 2014", 480, 85),
        region("Elias cual es mi contraseña", 320, 145, 400),
        region("23:10", 760, 175, 60),
        region("No tienes facebook 23:11", 560, 225, 300),
    ]
    assert classify_capture(regions)["document_type"] == "whatsapp"
    result = extract_whatsapp(regions, image_width=1200)["whatsapp"]
    assert result["chat_name"] == "Abuela"
    assert result["messages"][0]["time"] == "23:10"
    assert result["messages"][0]["direction"] == "incoming"
    assert result["messages"][1]["direction"] == "outgoing"


def test_detects_whatsapp_chat_list() -> None:
    regions = [
        region("Chats", 180, 10),
        region("+1 (707) 744-5834", 200, 100),
        region("Mensaje uno", 200, 135),
        region("15.44", 900, 100, 70),
        region("+1 (239) 748-8974", 200, 210),
        region("Mensaje dos", 200, 245),
        region("15:43", 900, 210, 70),
    ]
    assert classify_capture(regions)["document_type"] == "whatsapp"
    extracted = extract_whatsapp(regions, image_width=1080)
    assert extracted["subtype"] == "chat_list"
    assert len(extracted["whatsapp"]["chats"]) == 2
    assert extracted["whatsapp"]["chats"][0]["phone_e164"] == "+17077445834"
