from fastapi import APIRouter

from backend.app.ml.model_loader import model_loader


router = APIRouter(tags=["system"])


@router.get("/health")
def health() -> dict[str, object]:
    model = model_loader.status(load=False)
    return {"status": "ok" if model["available"] else "degraded", "service": "phislens", "model_available": model["available"]}
