"""Business onboarding and profile."""

from typing import Any

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.crud import apply_updates
from app.core.security import CurrentUserDep
from app.core.tenancy import CurrentBusinessDep, SessionDep
from app.models import Business
from app.schemas.business import BusinessCreate, BusinessOut, BusinessUpdate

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
