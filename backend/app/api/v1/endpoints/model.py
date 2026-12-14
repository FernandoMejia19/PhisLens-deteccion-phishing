from fastapi import APIRouter, Query

from backend.app.ml.model_loader import model_loader


router = APIRouter(prefix="/model", tags=["model"])


@router.get("/status")
def model_status(load: bool = Query(False, description="Carga B3 además de verificar su integridad.")) -> dict[str, object]:
    return model_loader.status(load=load)
