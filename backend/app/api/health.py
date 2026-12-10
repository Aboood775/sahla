"""Liveness endpoint. ?deep=1 also touches the database (keeps free Supabase projects active)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text

from app.config import Settings, get_settings
from app.core.db import get_sessionmaker

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: str
    app: str
    env: str
    database: str | None = None


@router.get("/health")
async def health(
    settings: Annotated[Settings, Depends(get_settings)], deep: bool = False
) -> HealthResponse:
    database = None
    if deep:
        try:
            async with get_sessionmaker()() as session:
                await session.execute(text("select 1"))
            database = "ok"
        except Exception:
            database = "unavailable"
    return HealthResponse(
        status="ok", app=settings.app_name, env=settings.app_env, database=database
    )
