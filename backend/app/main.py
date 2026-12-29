from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.api.v1.router import router
from backend.app.core.config import settings
from backend.app.core.exceptions import PhisLensError
from backend.app.ml.model_loader import model_loader
from backend.app.services.ocr_store import get_ocr_store
from fastapi.concurrency import run_in_threadpool


logger = logging.getLogger("phislens")


async def _purge_ocr():
    try:
        await run_in_threadpool(lambda: get_ocr_store().purge())
    except PhisLensError:
        logger.warning("El almacenamiento OCR canónico no está disponible.")


async def _maintain_ocr():
    while True:
        await asyncio.sleep(60)
        await _purge_ocr()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await run_in_threadpool(model_loader.get)
    await _purge_ocr()
    maintenance = asyncio.create_task(_maintain_ocr())
    try:
        yield
    finally:
        maintenance.cancel()
        with suppress(asyncio.CancelledError):
            await maintenance


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="API de análisis experimental con RF-012 y extracción OCR revisable.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.allowed_origins),
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Accept", "Content-Type"],
)
app.include_router(router, prefix=settings.api_prefix)


@app.exception_handler(PhisLensError)
async def phislens_error_handler(_request: Request, exc: PhisLensError) -> JSONResponse:
    logger.warning("Solicitud rechazada: code=%s", exc.code)
    headers = {"Cache-Control": "no-store"} if _request.query_params.get("contract") == "normalized-v1" else None
    return JSONResponse(status_code=exc.status_code, content={"error": {"code": exc.code, "message": exc.message}},
                        headers=headers)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = [{"field": ".".join(str(part) for part in item["loc"][1:]), "message": item["msg"]} for item in exc.errors()]
    headers = {"Cache-Control": "no-store"} if _request.query_params.get("contract") == "normalized-v1" else None
    return JSONResponse(status_code=422, content={"error": {"code": "validation_error", "message": "Revisa los datos enviados.", "details": errors}},
                        headers=headers)


@app.get("/health", include_in_schema=False)
def legacy_health() -> dict[str, object]:
    """Compatibilidad con la ruta inicial del proyecto."""
    return {"status": "ok", "service": "phislens"}
