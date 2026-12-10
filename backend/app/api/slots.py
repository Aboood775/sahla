"""Appointment slot rules (working hours per weekday, slot length, capacity)."""

import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.core.crud import apply_updates, get_owned
from app.core.tenancy import CurrentBusinessDep, SessionDep
from app.models import SlotRule
from app.schemas.slots import SlotRuleCreate, SlotRuleOut, SlotRuleUpdate

router = APIRouter(prefix="/slots/rules", tags=["slots"])


@router.get("")
async def list_rules(business: CurrentBusinessDep, session: SessionDep) -> list[SlotRuleOut]:
    rows = await session.scalars(
        select(SlotRule)
        .where(SlotRule.business_id == business.id)
        .order_by(SlotRule.weekday, SlotRule.start_time)
    )
    return [SlotRuleOut.model_validate(r) for r in rows]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_rule(
    payload: SlotRuleCreate, business: CurrentBusinessDep, session: SessionDep
) -> SlotRuleOut:
    rule = SlotRule(business_id=business.id, **payload.model_dump())
    session.add(rule)
    await session.commit()
    await session.refresh(rule)
    return SlotRuleOut.model_validate(rule)


@router.get("/{rule_id}")
async def get_rule(
    rule_id: uuid.UUID, business: CurrentBusinessDep, session: SessionDep
) -> SlotRuleOut:
    return SlotRuleOut.model_validate(await get_owned(session, SlotRule, rule_id, business.id))


@router.patch("/{rule_id}")
async def update_rule(
    rule_id: uuid.UUID, payload: SlotRuleUpdate, business: CurrentBusinessDep, session: SessionDep
) -> SlotRuleOut:
    rule = await get_owned(session, SlotRule, rule_id, business.id)
    values = payload.model_dump(exclude_unset=True)
    if any(v is None for v in values.values()):
        raise HTTPException(status_code=422, detail="Fields cannot be null")
    start = values.get("start_time", rule.start_time)
    end = values.get("end_time", rule.end_time)
    if end <= start:
        raise HTTPException(status_code=422, detail="end_time must be after start_time")
    apply_updates(rule, values)
    await session.commit()
    await session.refresh(rule)
    return SlotRuleOut.model_validate(rule)


@router.delete("/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_rule(
    rule_id: uuid.UUID, business: CurrentBusinessDep, session: SessionDep
) -> None:
    rule = await get_owned(session, SlotRule, rule_id, business.id)
    await session.delete(rule)
    await session.commit()
