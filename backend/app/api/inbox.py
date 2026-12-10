"""Inbox (conversations), orders and bookings for the dashboard."""

import uuid
from datetime import datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import aliased

from app.core.crud import get_owned
from app.core.tenancy import CurrentBusinessDep, SessionDep
from app.models import (
    Booking,
    BookingStatus,
    Conversation,
    ConversationStatus,
    Customer,
    Message,
    MessageSender,
    Order,
    OrderStatus,
)
from app.schemas.inbox import (
    AgentReply,
    BookingOut,
    BookingUpdate,
    ConversationOut,
    CustomerOut,
    MessageOut,
    OrderOut,
    OrderUpdate,
    SendResult,
    StatusChange,
)
from app.whatsapp.notifications import booking_text, order_text
from app.whatsapp.outbound import PLAYGROUND_PREFIX, get_sender_factory, send_to_customer
from app.whatsapp.processing import SenderFactory

router = APIRouter(tags=["inbox"])
SenderDep = Annotated[SenderFactory, Depends(get_sender_factory)]


def _customer_out(c: Customer) -> CustomerOut:
    playground = c.wa_id.startswith(PLAYGROUND_PREFIX)
    return CustomerOut(
        id=c.id,
        name=c.name,
        phone=None if playground else (c.phone or c.wa_id),
        is_playground=playground,
    )


def _message_out(m: Message) -> MessageOut:
    return MessageOut(
        id=m.id, sender=m.sender, type=m.type, content=m.content, created_at=m.created_at
    )


# --- conversations -----------------------------------------------------------------------


@router.get("/conversations")
async def list_conversations(
    business: CurrentBusinessDep,
    session: SessionDep,
    status_filter: Annotated[ConversationStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[ConversationOut]:
    last = (
        select(Message.conversation_id, func.max(Message.created_at).label("at"))
        .where(Message.business_id == business.id)
        .group_by(Message.conversation_id)
        .subquery()
    )
    last_msg = aliased(Message)
    stmt = (
        select(Conversation, Customer, last_msg)
        .join(Customer, Customer.id == Conversation.customer_id)
        .outerjoin(last, last.c.conversation_id == Conversation.id)
        .outerjoin(
            last_msg,
            (last_msg.conversation_id == Conversation.id) & (last_msg.created_at == last.c.at),
        )
        .where(Conversation.business_id == business.id)
        .order_by(Conversation.last_message_at.desc().nulls_last())
        .limit(limit)
    )
    if status_filter is not None:
        stmt = stmt.where(Conversation.status == status_filter)
    rows = await session.execute(stmt)
    return [
        ConversationOut(
            id=conv.id,
            status=conv.status,
            last_message_at=conv.last_message_at,
            last_message=msg.content[:140] if msg else None,
            last_sender=msg.sender if msg else None,
            customer=_customer_out(customer),
        )
        for conv, customer, msg in rows
    ]


@router.get("/conversations/{conversation_id}/messages")
async def conversation_messages(
    conversation_id: uuid.UUID, business: CurrentBusinessDep, session: SessionDep
) -> list[MessageOut]:
    conv = await get_owned(session, Conversation, conversation_id, business.id)
    rows = await session.scalars(
        select(Message).where(Message.conversation_id == conv.id).order_by(Message.created_at)
    )
    return [_message_out(m) for m in rows]


async def _set_status(
    conversation_id: uuid.UUID,
    new: ConversationStatus,
    business: CurrentBusinessDep,
    session: SessionDep,
) -> ConversationStatus:
    conv = await get_owned(session, Conversation, conversation_id, business.id)
    conv.status = new
    await session.commit()
    return conv.status


@router.post("/conversations/{conversation_id}/takeover")
async def take_over(
    conversation_id: uuid.UUID, business: CurrentBusinessDep, session: SessionDep
) -> dict[str, ConversationStatus]:
    """Pause the bot: customer messages are stored but not answered automatically."""
    return {
        "status": await _set_status(conversation_id, ConversationStatus.human, business, session)
    }


@router.post("/conversations/{conversation_id}/release")
async def return_to_bot(
    conversation_id: uuid.UUID, business: CurrentBusinessDep, session: SessionDep
) -> dict[str, ConversationStatus]:
    return {"status": await _set_status(conversation_id, ConversationStatus.bot, business, session)}


@router.post("/conversations/{conversation_id}/messages")
async def agent_reply(
    conversation_id: uuid.UUID,
    payload: AgentReply,
    business: CurrentBusinessDep,
    session: SessionDep,
    sender_factory: SenderDep,
) -> SendResult:
    """A staff member replies by hand (sent on WhatsApp when the 24h window allows)."""
    conv = await get_owned(session, Conversation, conversation_id, business.id)
    if conv.status is not ConversationStatus.human:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            {"code": "bot_active", "message": "Take over the conversation before replying"},
        )
    customer = await session.get(Customer, conv.customer_id)
    if customer is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer not found")
    delivery = await send_to_customer(
        session,
        business,
        customer,
        conv,
        payload.text,
        sender_factory,
        as_sender=MessageSender.agent,
    )
    await session.commit()
    last = await session.scalar(
        select(Message)
        .where(Message.conversation_id == conv.id)
        .order_by(Message.created_at.desc())
        .limit(1)
    )
    if last is None:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Message not stored")
    return SendResult(message=_message_out(last), delivery=delivery.value)


@router.get("/conversations/summary")
async def conversation_summary(business: CurrentBusinessDep, session: SessionDep) -> dict[str, int]:
    """Counts for the sidebar badge (conversations waiting for a human)."""
    human = await session.scalar(
        select(func.count())
        .select_from(Conversation)
        .where(
            Conversation.business_id == business.id, Conversation.status == ConversationStatus.human
        )
    )
    return {"needs_human": human or 0}


# --- orders ------------------------------------------------------------------------------


@router.get("/orders")
async def list_orders(
    business: CurrentBusinessDep,
    session: SessionDep,
    status_filter: Annotated[OrderStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> list[OrderOut]:
    stmt = (
        select(Order, Customer)
        .join(Customer, Customer.id == Order.customer_id)
        .where(Order.business_id == business.id)
        .order_by(Order.created_at.desc())
        .limit(limit)
    )
    if status_filter is not None:
        stmt = stmt.where(Order.status == status_filter)
    return [
        OrderOut(
            id=o.id,
            status=o.status,
            items=o.items,
            total=o.total,
            address=o.address,
            notes=o.notes,
            created_at=o.created_at,
            customer=_customer_out(c),
        )
        for o, c in await session.execute(stmt)
    ]


@router.patch("/orders/{order_id}")
async def update_order(
    order_id: uuid.UUID,
    payload: OrderUpdate,
    business: CurrentBusinessDep,
    session: SessionDep,
    sender_factory: SenderDep,
) -> StatusChange:
    order = await get_owned(session, Order, order_id, business.id)
    if order.status == payload.status:
        return StatusChange(delivery=None)
    order.status = payload.status
    delivery = None
    text = order_text(payload.status, business.dialect, order.id) if payload.notify else None
    if text:
        customer = await session.get(Customer, order.customer_id)
        if customer is not None:
            delivery = await send_to_customer(
                session,
                business,
                customer,
                None,
                text,
                sender_factory,
                as_sender=MessageSender.bot,
                message_type="notification",
            )
    await session.commit()
    return StatusChange(delivery=delivery.value if delivery else None)


# --- bookings ----------------------------------------------------------------------------


@router.get("/bookings")
async def list_bookings(
    business: CurrentBusinessDep,
    session: SessionDep,
    start: datetime | None = None,
    end: datetime | None = None,
    status_filter: Annotated[BookingStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
) -> list[BookingOut]:
    stmt = (
        select(Booking, Customer)
        .join(Customer, Customer.id == Booking.customer_id)
        .where(Booking.business_id == business.id)
        .order_by(Booking.starts_at)
        .limit(limit)
    )
    if start is not None:
        stmt = stmt.where(Booking.starts_at >= start)
    if end is not None:
        stmt = stmt.where(Booking.starts_at < end)
    if status_filter is not None:
        stmt = stmt.where(Booking.status == status_filter)
    return [
        BookingOut(
            id=b.id,
            status=b.status,
            service=b.service,
            starts_at=b.starts_at,
            notes=b.notes,
            customer=_customer_out(c),
        )
        for b, c in await session.execute(stmt)
    ]


@router.patch("/bookings/{booking_id}")
async def update_booking(
    booking_id: uuid.UUID,
    payload: BookingUpdate,
    business: CurrentBusinessDep,
    session: SessionDep,
    sender_factory: SenderDep,
) -> StatusChange:
    booking = await get_owned(session, Booking, booking_id, business.id)
    new = BookingStatus(payload.status)
    if booking.status == new:
        return StatusChange(delivery=None)
    if booking.status in (BookingStatus.cancelled, BookingStatus.done):
        raise HTTPException(status.HTTP_409_CONFLICT, "Booking is already closed")
    booking.status = new
    delivery = None
    local = booking.starts_at.astimezone(ZoneInfo(business.timezone))
    text = booking_text(new, business.dialect, booking.service, local) if payload.notify else None
    if text:
        customer = await session.get(Customer, booking.customer_id)
        if customer is not None:
            delivery = await send_to_customer(
                session,
                business,
                customer,
                None,
                text,
                sender_factory,
                as_sender=MessageSender.bot,
                message_type="notification",
            )
    await session.commit()
    return StatusChange(delivery=delivery.value if delivery else None)
