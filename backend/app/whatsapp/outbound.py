"""Send a business-initiated message to a customer (dashboard replies, status notifications)."""

import logging
from enum import StrEnum
from typing import Annotated

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.core.crypto import CryptoError
from app.models import (
    Business,
    Conversation,
    Customer,
    Message,
    MessageDirection,
    MessageSender,
    WhatsAppAccount,
)
from app.whatsapp.client import WhatsAppError
from app.whatsapp.processing import SenderFactory, default_sender_factory
from app.whatsapp.window import last_customer_message_at, within_window

log = logging.getLogger(__name__)
PLAYGROUND_PREFIX = "playground:"


class Delivery(StrEnum):
    sent = "sent"
    stored_only = "stored_only"  # playground customer: shown in the chat, nothing sent
    not_connected = "not_connected"
    outside_window = "outside_window"  # >24h since the customer wrote: needs a template
    failed = "failed"


def get_sender_factory(settings: Annotated[Settings, Depends(get_settings)]) -> SenderFactory:
    return default_sender_factory(settings)


async def latest_conversation(
    session: AsyncSession, business_id: object, customer_id: object
) -> Conversation | None:
    conv: Conversation | None = await session.scalar(
        select(Conversation)
        .where(Conversation.business_id == business_id, Conversation.customer_id == customer_id)
        .order_by(Conversation.last_message_at.desc().nulls_last())
        .limit(1)
    )
    return conv


async def send_to_customer(
    session: AsyncSession,
    business: Business,
    customer: Customer,
    conversation: Conversation | None,
    text: str,
    sender_factory: SenderFactory,
    *,
    as_sender: MessageSender = MessageSender.agent,
    message_type: str = "text",
) -> Delivery:
    """Store the message in the conversation and deliver it on WhatsApp when allowed."""
    conv = conversation or await latest_conversation(session, business.id, customer.id)
    if conv is None:
        conv = Conversation(business_id=business.id, customer_id=customer.id)
        session.add(conv)
        await session.flush()

    row = Message(
        business_id=business.id,
        conversation_id=conv.id,
        direction=MessageDirection.outbound,
        sender=as_sender,
        type=message_type,
        content=text,
    )
    session.add(row)
    await session.flush()
    await session.refresh(row, ["created_at"])
    conv.last_message_at = row.created_at

    if customer.wa_id.startswith(PLAYGROUND_PREFIX):
        return Delivery.stored_only
    account = await session.scalar(
        select(WhatsAppAccount).where(WhatsAppAccount.business_id == business.id)
    )
    if account is None:
        return Delivery.not_connected
    if not within_window(await last_customer_message_at(session, conv.id)):
        return Delivery.outside_window
    try:
        row.wa_message_id = await sender_factory(account).send_text(customer.wa_id, text)
    except (WhatsAppError, CryptoError) as exc:
        log.error("whatsapp: outbound send failed (%s)", type(exc).__name__)
        return Delivery.failed
    return Delivery.sent
