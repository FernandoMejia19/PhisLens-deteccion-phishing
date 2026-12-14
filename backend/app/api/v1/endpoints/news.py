from fastapi import APIRouter, Query
from fastapi.concurrency import run_in_threadpool

from information_extraction.service import NewsService


router = APIRouter(tags=["news"])
news_service = NewsService()


@router.get("/cyber-news")
async def cyber_news(limit: int = Query(6, ge=1, le=6), refresh: bool = Query(False)) -> dict:
    return await run_in_threadpool(news_service.get_news, limit, refresh, None, None)
