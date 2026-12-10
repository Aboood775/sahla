"""Catalog items (products / services with prices) for the current business."""

import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from app.core.crud import apply_updates, get_owned
from app.core.tenancy import CurrentBusinessDep, SessionDep
from app.models import CatalogItem
from app.schemas.catalog import CatalogItemCreate, CatalogItemOut, CatalogItemUpdate

router = APIRouter(prefix="/catalog/items", tags=["catalog"])

NON_NULLABLE = {"name_ar", "price", "currency", "is_available"}


@router.get("")
async def list_items(
    business: CurrentBusinessDep,
    session: SessionDep,
    category: str | None = None,
    available_only: bool = False,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[CatalogItemOut]:
    stmt = select(CatalogItem).where(CatalogItem.business_id == business.id)
    if category is not None:
        stmt = stmt.where(CatalogItem.category == category)
    if available_only:
        stmt = stmt.where(CatalogItem.is_available.is_(True))
    stmt = stmt.order_by(CatalogItem.category, CatalogItem.name_ar).limit(limit).offset(offset)
    rows = await session.scalars(stmt)
    return [CatalogItemOut.model_validate(r) for r in rows]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_item(
    payload: CatalogItemCreate, business: CurrentBusinessDep, session: SessionDep
) -> CatalogItemOut:
    item = CatalogItem(business_id=business.id, **payload.model_dump())
    session.add(item)
    await session.commit()
    await session.refresh(item)
    return CatalogItemOut.model_validate(item)


@router.get("/{item_id}")
async def get_item(
    item_id: uuid.UUID, business: CurrentBusinessDep, session: SessionDep
) -> CatalogItemOut:
    return CatalogItemOut.model_validate(
        await get_owned(session, CatalogItem, item_id, business.id)
    )


@router.patch("/{item_id}")
async def update_item(
    item_id: uuid.UUID,
    payload: CatalogItemUpdate,
    business: CurrentBusinessDep,
    session: SessionDep,
) -> CatalogItemOut:
    item = await get_owned(session, CatalogItem, item_id, business.id)
    values = payload.model_dump(exclude_unset=True)
    if any(values.get(k, ...) is None for k in NON_NULLABLE):
        raise HTTPException(status_code=422, detail="Required fields cannot be null")
    apply_updates(item, values)
    await session.commit()
    await session.refresh(item)
    return CatalogItemOut.model_validate(item)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_item(
    item_id: uuid.UUID, business: CurrentBusinessDep, session: SessionDep
) -> None:
    item = await get_owned(session, CatalogItem, item_id, business.id)
    await session.delete(item)
    await session.commit()
