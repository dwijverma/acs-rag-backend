from fastapi import APIRouter

from app.db.mongo import get_database

router = APIRouter(tags=["health"])


@router.get("/")
async def root():
    return {"status": "ok"}


@router.get("/health")
async def health():
    await get_database().command("ping")
    return {"status": "ok", "mongo": "ok"}
