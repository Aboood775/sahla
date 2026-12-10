"""Tenant-scoped data helpers. Always pass the current business id."""

import uuid
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.base import Base, TenantModel


async def get_owned[ModelT: TenantModel](
    session: AsyncSession, model: type[ModelT], obj_id: uuid.UUID, business_id: uuid.UUID
) -> ModelT:
    """Fetch a row by id *within* a business. Other tenants' rows look like 404, never 403."""
    obj = await session.scalar(
        select(model).where(model.id == obj_id, model.business_id == business_id)
    )
    if obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    return obj


def apply_updates(obj: Base, values: dict[str, Any]) -> None:
    for field, value in values.items():
        setattr(obj, field, value)
