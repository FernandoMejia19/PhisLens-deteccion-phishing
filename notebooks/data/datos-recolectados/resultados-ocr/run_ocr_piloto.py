"""Extrae OCR local del piloto sin modificar las evidencias originales."""

from __future__ import annotations

import csv
import hashlib
import importlib.metadata
from datetime import datetime, timedelta, timezone
from pathlib import Path

import easyocr


BASE_DIR = Path(__file__).resolve().parent.parent
MANIFEST_PATH = BASE_DIR / "manifest_piloto.csv"
OUTPUT_PATH = Path(__file__).resolve().parent / "resultados_ocr_piloto.csv"
ENGINE = "EasyOCR"
LANGUAGES = ["es", "en"]
CONFIGURATION = (
    "languages=es,en;gpu=false;download_enabled=false;"
    "transformations=none;decoder=greedy;detail=1;paragraph=false"
)
GUAYAQUIL_TZ = timezone(timedelta(hours=-5), name="America/Guayaquil")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_manifest() -> list[dict[str, str]]:
    with MANIFEST_PATH.open("r", encoding="utf-8-sig", newline="") as source:
        rows = list(csv.DictReader(source))
    if len(rows) != 5:
        raise ValueError(f"Se esperaban 5 evidencias; se encontraron {len(rows)}")
    return rows


def extract(reader: easyocr.Reader, image_path: Path) -> tuple[str, int, float | None, float | None]:
    detections = reader.readtext(
        str(image_path),
        decoder="greedy",
        detail=1,
        paragraph=False,
    )
    text_ocr = "\n".join(item[1] for item in detections)
    confidences = [float(item[2]) for item in detections]
    mean_confidence = sum(confidences) / len(confidences) if confidences else None
    min_confidence = min(confidences) if confidences else None
    return text_ocr, len(detections), mean_confidence, min_confidence


def warning_for(text_ocr: str, regions: int, min_confidence: float | None) -> str:
    warnings: list[str] = []
    if not text_ocr:
        warnings.append("sin_texto_detectado")
    if regions == 0:
        warnings.append("sin_regiones_detectadas")
    if min_confidence is not None and min_confidence < 0.30:
        warnings.append("alguna_region_con_confianza_menor_a_0.30")
    return ";".join(warnings) if warnings else "none"


def main() -> int:
    rows = load_manifest()
    engine_version = importlib.metadata.version("easyocr")
    extracted_at = datetime.now(GUAYAQUIL_TZ).replace(microsecond=0).isoformat()
    reader: easyocr.Reader | None = None
    reader_error = ""
    try:
        reader = easyocr.Reader(
            LANGUAGES,
            gpu=False,
            verbose=False,
            download_enabled=False,
        )
    except Exception as exc:  # pragma: no cover - protege la trazabilidad del lote
        reader_error = f"{type(exc).__name__}: {exc}"

    output_rows: list[dict[str, object]] = []
    for row in rows:
        image_path = BASE_DIR / row["current_filename"]
        expected_sha = row["sha256"].lower()
        status = "error"
        error = ""
        text_ocr = ""
        regions = 0
        mean_confidence: float | None = None
        min_confidence: float | None = None
        actual_sha = ""

        try:
            if not image_path.is_file():
                raise FileNotFoundError(image_path.name)
            actual_sha = sha256_file(image_path)
            if actual_sha != expected_sha:
                status = "blocked_hash_mismatch"
                error = "SHA-256 no coincide con manifest_piloto.csv"
            elif reader is None:
                status = "error_engine_initialization"
                error = reader_error
            else:
                text_ocr, regions, mean_confidence, min_confidence = extract(reader, image_path)
                status = "success" if text_ocr else "empty"
        except Exception as exc:  # cada evidencia conserva una fila aunque falle
            status = "error"
            error = f"{type(exc).__name__}: {exc}"

        warning = warning_for(text_ocr, regions, min_confidence)
        if error:
            warning = error if warning == "none" else f"{warning};{error}"

        output_rows.append(
            {
                "external_id": row["external_id"],
                "source_file": row["current_filename"],
                "source_sha256": actual_sha,
                "text_ocr": text_ocr,
                "reference_transcription": "",
                "ocr_engine": ENGINE,
                "ocr_engine_version": engine_version,
                "ocr_languages": ",".join(LANGUAGES),
                "ocr_configuration": CONFIGURATION,
                "extraction_datetime": extracted_at,
                "ocr_regions": regions,
                "mean_confidence": "" if mean_confidence is None else f"{mean_confidence:.6f}",
                "min_confidence": "" if min_confidence is None else f"{min_confidence:.6f}",
                "status": status,
                "warnings": warning,
                "verification_status": "pending",
            }
        )

    fieldnames = list(output_rows[0])
    with OUTPUT_PATH.open("w", encoding="utf-8-sig", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=fieldnames, quoting=csv.QUOTE_MINIMAL)
        writer.writeheader()
        writer.writerows(output_rows)

    for output_row in output_rows:
        print(
            f"{output_row['external_id']}: status={output_row['status']}; "
            f"regiones={output_row['ocr_regions']}; warnings={output_row['warnings']}"
        )
    print(f"Resultado local: {OUTPUT_PATH}")
    return 0 if all(row["status"] in {"success", "empty"} for row in output_rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
