from fastapi import APIRouter

from backend.app.api.v1.endpoints import analyze, health, model, news


router = APIRouter()
router.include_router(health.router)
router.include_router(model.router)
router.include_router(analyze.router)
router.include_router(news.router)
