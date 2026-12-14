from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.api.v1.router import router
from backend.app.core.config import settings
from backend.app.core.exceptions import PhisLensError


logger = logging.getLogger("phislens")
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="API experimental de análisis de phishing con B3 y extracción OCR revisable.",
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
    return JSONResponse(status_code=exc.status_code, content={"error": {"code": exc.code, "message": exc.message}})


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = [{"field": ".".join(str(part) for part in item["loc"][1:]), "message": item["msg"]} for item in exc.errors()]
    return JSONResponse(status_code=422, content={"error": {"code": "validation_error", "message": "Revisa los datos enviados.", "details": errors}})


@app.get("/health", include_in_schema=False)
def legacy_health() -> dict[str, object]:
    """Compatibilidad con la ruta inicial del proyecto."""
    return {"status": "ok", "service": "phislens"}
