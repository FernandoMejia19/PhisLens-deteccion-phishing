"""Puente entre la API y el prototipo de OCR estructurado existente."""

from __future__ import annotations

import importlib.util
import sys
import tempfile
import threading
from pathlib import Path
from typing import Any

import numpy as np
import phonenumbers
from phonenumbers import carrier, geocoder
from backend.app.services.structured_extraction_service import extract_structured_information


ROOT = Path(__file__).resolve().parents[1]
OCR_MODULE_PATH = ROOT / "ocr-phishing" / "structured_ocr_extraction.py"
_READER: Any | None = None
_READER_LOCK = threading.Lock()


def _load_ocr_module() -> Any:
    module_name = "phislens_structured_ocr"
    if module_name in sys.modules:
        return sys.modules[module_name]
    spec = importlib.util.spec_from_file_location(module_name, OCR_MODULE_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("No se pudo cargar el módulo de OCR de PhisLens.")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


OCR = _load_ocr_module()


def get_reader() -> Any:
    """Crea el lector una sola vez; EasyOCR es costoso de inicializar."""
    global _READER
    if _READER is None:
        with _READER_LOCK:
            if _READER is None:
                _READER = OCR.easyocr.Reader(["es", "en"], gpu=False)
    return _READER


def phone_details(value: str | None, default_region: str = "EC") -> dict[str, Any] | None:
    if not value:
        return None
    try:
        parsed = phonenumbers.parse(value, None if value.strip().startswith("+") else default_region)
    except phonenumbers.NumberParseException:
        return {"raw": value, "e164": None, "country_code": None, "country": None, "location": None, "carrier": None}
    if not phonenumbers.is_possible_number(parsed):
        return {"raw": value, "e164": None, "country_code": None, "country": None, "location": None, "carrier": None}
    region_code = phonenumbers.region_code_for_number(parsed)
    country = geocoder.country_name_for_number(parsed, "es") or None
    location = geocoder.description_for_number(parsed, "es") or country
    return {
        "raw": value,
        "e164": phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164),
        "country_code": region_code,
        "country": country,
        "location": location,
        "carrier": carrier.name_for_number(parsed, "es") or None,
    }


def _enrich_whatsapp(result: dict[str, Any]) -> None:
    whatsapp = result.get("whatsapp") or {}
    if result.get("subtype") == "chat_list":
        for chat in whatsapp.get("chats", []):
            chat["phone_details"] = phone_details(chat.get("phone_e164") or chat.get("phone_raw"))
        return
    whatsapp["phone_details"] = phone_details(whatsapp.get("phone_e164") or whatsapp.get("phone_raw"))


def public_result(result: dict[str, Any], original_name: str) -> dict[str, Any]:
    """Normaliza la salida para el frontend y elimina la ruta temporal local."""
    result["source_image"] = original_name
    if result.get("document_type") == "unknown":
        result["document_type"] = "text"
        result["subtype"] = "plain_text"
        result["warnings"] = [] if result.get("raw_text") else ["No se detectó texto legible en la imagen."]
    elif result.get("document_type") == "whatsapp":
        _enrich_whatsapp(result)
    result["normalized_text"] = " ".join(str(result.get("raw_text") or "").split())
    result["structured_extraction"] = extract_structured_information(
        raw_text=str(result.get("raw_text") or ""),
        document_type=result.get("document_type"),
        ocr=result.get("ocr") or {},
        regions=(result.get("ocr") or {}).get("regions") or [],
        specific={key: value for key, value in result.items() if key in {"email", "whatsapp", "entities", "subtype"}},
    )
    result["structured_extraction"]["evidence"] = [
        {**item, "ocr_confidence": next((float(region.get("confidence")) for region in (result.get("ocr") or {}).get("regions", [])
                                         if item.get("source_text", "") in str(region.get("text", ""))), None)}
        for item in result["structured_extraction"].get("evidence", [])
    ]
    return result


def analyze_image_memory(content: bytes, original_name: str) -> dict[str, Any]:
    """Read canonical OCR uploads without creating a second image file."""
    pixels = OCR.cv2.imdecode(np.frombuffer(content, dtype=np.uint8), OCR.cv2.IMREAD_COLOR)
    if pixels is None:
        raise ValueError("No se pudo decodificar la imagen.")
    regions = [OCR.region_from_easyocr(item) for item in get_reader().readtext(pixels, detail=1, paragraph=False)]
    result = public_result(OCR.analyze_regions(regions, Path(original_name), pixels.shape), original_name)
    result["image_size"] = (pixels.shape[1], pixels.shape[0])
    return result


def analyze_image_bytes(content: bytes, original_name: str, suffix: str) -> dict[str, Any]:
    """Analiza bytes de imagen sin conservar el archivo subido."""
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as temporary:
            temporary.write(content)
            temporary_path = Path(temporary.name)
        result = OCR.analyze_screenshot(temporary_path, reader=get_reader())
        return public_result(result, original_name)
    finally:
        if temporary_path:
            temporary_path.unlink(missing_ok=True)

