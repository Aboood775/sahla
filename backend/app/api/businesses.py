"""Business onboarding and profile."""

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings, get_settings
from app.core.crud import apply_updates
from app.core.db import get_sessionmaker
from app.core.security import CurrentUserDep
from app.core.tenancy import CurrentBusinessDep, SessionDep
from app.llm.embeddings import EmbeddingProvider, get_embeddings
from app.models import Business
from app.rag.storage import Storage, get_storage
from app.schemas.business import BusinessCreate, BusinessOut, BusinessUpdate
from app.seed import seed_business

router = APIRouter(prefix="/businesses", tags=["businesses"])

_EXISTS = HTTPException(
    status_code=status.HTTP_409_CONFLICT,
    detail={"code": "business_exists", "message": "You already have a business"},
)


def _to_columns(data: dict[str, Any]) -> dict[str, Any]:
    # hours is stored as JSON: serialize times to "HH:MM:SS".
    if data.get("hours") is not None:
        data["hours"] = {
            day: [{"open": r["open"].isoformat(), "close": r["close"].isoformat()} for r in ranges]
            for day, ranges in data["hours"].items()
        }
    return data


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_business(
    payload: BusinessCreate, user: CurrentUserDep, session: SessionDep
) -> BusinessOut:
    if await session.scalar(select(Business.id).where(Business.owner_user_id == user.id)):
        raise _EXISTS
    business = Business(owner_user_id=user.id, **_to_columns(payload.model_dump()))
    session.add(business)
    try:
        await session.commit()
    except IntegrityError as exc:  # concurrent onboarding
        await session.rollback()
        raise _EXISTS from exc
    await session.refresh(business)
    return BusinessOut.model_validate(business)


@router.get("/me")
async def get_my_business(business: CurrentBusinessDep) -> BusinessOut:
    return BusinessOut.model_validate(business)


@router.patch("/me")
async def update_my_business(
    payload: BusinessUpdate, business: CurrentBusinessDep, session: SessionDep
) -> BusinessOut:
    values = _to_columns(payload.model_dump(exclude_unset=True))
    if any(v is None for k, v in values.items() if k in {"name", "type", "dialect", "timezone"}):
        raise HTTPException(status_code=422, detail="Required fields cannot be null")
    apply_updates(business, {k: v for k, v in values.items() if v is not None})
    await session.commit()
    await session.refresh(business)
    return BusinessOut.model_validate(business)


class DemoRequest(BaseModel):
    kind: Literal["restaurant", "clinic"]


def get_seed_sessionmaker() -> async_sessionmaker[AsyncSession]:
    """Overridable in tests (seeding opens its own sessions)."""
    return get_sessionmaker()


@router.post("/demo", status_code=status.HTTP_201_CREATED)
async def create_demo_business(
    payload: DemoRequest,
    user: CurrentUserDep,
    session: SessionDep,
    sessionmaker: Annotated[async_sessionmaker[AsyncSession], Depends(get_seed_sessionmaker)],
    storage: Annotated[Storage, Depends(get_storage)],
    embeddings: Annotated[EmbeddingProvider, Depends(get_embeddings)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> BusinessOut:
    """Onboarding shortcut: a ready demo restaurant or clinic (menu, hours, FAQ) to try the bot."""
    if await session.scalar(select(Business.id).where(Business.owner_user_id == user.id)):
        raise _EXISTS
    business_id = await seed_business(
        payload.kind,
        user.id,
        sessionmaker=sessionmaker,
        storage=storage,
        embeddings=embeddings,
        settings=settings,
    )
    business = await session.scalar(select(Business).where(Business.id == business_id))
    if business is None:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Demo creation failed")
    return BusinessOut.model_validate(business)
