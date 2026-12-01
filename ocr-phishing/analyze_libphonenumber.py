"""Enriquece teléfonos con metadatos locales de Google libphonenumber.

No consulta redes, operadoras ni servicios externos. La validez representa
compatibilidad con el plan de numeración, no asignación, actividad o legitimidad.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
import phonenumbers
from phonenumbers import PhoneNumberType, ValidationResult, carrier, geocoder, timezone


ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "results" / "whatsapp_phone_analysis.csv"
OUTPUT_CSV = ROOT / "results" / "libphonenumber_analysis.csv"
OUTPUT_JSON = ROOT / "results" / "libphonenumber_analysis.json"

TYPE_NAMES = {
    PhoneNumberType.FIXED_LINE: "fixed_line",
    PhoneNumberType.MOBILE: "mobile",
    PhoneNumberType.FIXED_LINE_OR_MOBILE: "fixed_line_or_mobile",
    PhoneNumberType.TOLL_FREE: "toll_free",
    PhoneNumberType.PREMIUM_RATE: "premium_rate",
    PhoneNumberType.SHARED_COST: "shared_cost",
    PhoneNumberType.VOIP: "voip",
    PhoneNumberType.PERSONAL_NUMBER: "personal_number",
    PhoneNumberType.PAGER: "pager",
    PhoneNumberType.UAN: "uan",
    PhoneNumberType.VOICEMAIL: "voicemail",
    PhoneNumberType.UNKNOWN: "unknown",
}

VALIDATION_NAMES = {
    ValidationResult.IS_POSSIBLE: "is_possible",
    ValidationResult.IS_POSSIBLE_LOCAL_ONLY: "is_possible_local_only",
    ValidationResult.INVALID_COUNTRY_CODE: "invalid_country_code",
    ValidationResult.TOO_SHORT: "too_short",
    ValidationResult.INVALID_LENGTH: "invalid_length",
    ValidationResult.TOO_LONG: "too_long",
}


def analyze_number(raw_phone: str, default_region: str = "EC") -> dict[str, Any]:
    """Analiza un teléfono sin transmitirlo fuera del equipo."""
    raw = str(raw_phone).strip()
    region_assumed = not raw.startswith("+")
    parse_region = default_region if region_assumed else None
    try:
        number = phonenumbers.parse(raw, parse_region)
    except phonenumbers.NumberParseException as exc:
        return {
            "telefono_entrada": raw,
            "region_asumida": region_assumed,
            "region_parseo": parse_region,
            "parseado": False,
            "numero_posible": False,
            "numero_valido_metadatos": False,
            "error_parseo": str(exc),
            "version_phonenumbers": phonenumbers.__version__,
        }

    region = phonenumbers.region_code_for_number(number)
    possible_reason = phonenumbers.is_possible_number_with_reason(number)
    country_name = geocoder.country_name_for_number(number, "es") or None
    area = geocoder.description_for_number(number, "es") or None
    valid = phonenumbers.is_valid_number(number)
    valid_for_region = bool(region and phonenumbers.is_valid_number_for_region(number, region))
    number_type = phonenumbers.number_type(number)
    is_geographical = phonenumbers.is_number_geographical(number)

    if area and country_name and area.casefold() != country_name.casefold():
        location_granularity = "city_or_area"
    elif area or country_name:
        location_granularity = "country_or_region"
    else:
        location_granularity = "not_available"

    return {
        "telefono_entrada": raw,
        "region_asumida": region_assumed,
        "region_parseo": parse_region,
        "parseado": True,
        "telefono_e164": phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164),
        "telefono_internacional": phonenumbers.format_number(
            number, phonenumbers.PhoneNumberFormat.INTERNATIONAL
        ),
        "telefono_nacional": phonenumbers.format_number(
            number, phonenumbers.PhoneNumberFormat.NATIONAL
        ),
        "codigo_llamada_pais": number.country_code,
        "numero_nacional_significativo": phonenumbers.national_significant_number(number),
        "region_iso": region,
        "pais": country_name,
        "ciudad_o_zona": area,
        "granularidad_ubicacion": location_granularity,
        "es_numero_geografico": is_geographical,
        "tipo_numero": TYPE_NAMES.get(number_type, "unknown"),
        "operador_original": carrier.name_for_number(number, "es") or None,
        "zonas_horarias": list(timezone.time_zones_for_number(number)),
        "numero_posible": phonenumbers.is_possible_number(number),
        "motivo_posibilidad": VALIDATION_NAMES.get(possible_reason, str(possible_reason)),
        "numero_valido_metadatos": valid,
        "valido_para_region_inferida": valid_for_region,
        "marcacion_internacional_posible": phonenumbers.can_be_internationally_dialled(number),
        "version_phonenumbers": phonenumbers.__version__,
        "advertencia": (
            "Validez estructural según metadatos; no confirma asignación, actividad, "
            "titular, ubicación actual ni legitimidad."
        ),
    }


def main() -> None:
    source = pd.read_csv(INPUT)
    enriched = source["telefono_ocr"].apply(analyze_number).apply(pd.Series)
    result = pd.concat(
        [source[["telefono_ocr", "confianza_telefono"]], enriched.drop(columns=["telefono_entrada"])],
        axis=1,
    )
    result.to_csv(OUTPUT_CSV, index=False, encoding="utf-8")
    OUTPUT_JSON.write_text(
        json.dumps(result.where(pd.notna(result), None).to_dict(orient="records"), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Versión: {phonenumbers.__version__}")
    print(f"Analizados: {len(result)}")
    print(f"Válidos según metadatos: {int(result['numero_valido_metadatos'].sum())}")
    print(f"CSV: {OUTPUT_CSV}")
    print(f"JSON: {OUTPUT_JSON}")


if __name__ == "__main__":
    main()
