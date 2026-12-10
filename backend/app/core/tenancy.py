"""Tenancy: resolve the signed-in user's business. Every tenant query must filter on its id."""

from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.security import CurrentUserDep
from app.models import Business

SessionDep = Annotated[AsyncSession, Depends(get_session)]


async def get_current_business(user: CurrentUserDep, session: SessionDep) -> Business:
    business = await session.scalar(select(Business).where(Business.owner_user_id == user.id))
    if business is None:
        # The dashboard sends the user to onboarding on this code.
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "business_not_found", "message": "Complete onboarding first"},
        )
    return business


CurrentBusinessDep = Annotated[Business, Depends(get_current_business)]
