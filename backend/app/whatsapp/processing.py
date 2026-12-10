"""Process one inbound WhatsApp message: route, dedupe, rate-limit, run the agent, reply."""

import logging
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.agent.context import AgentContext
from app.agent.loop import Agent, local_now
from app.config import Settings
from app.core.crypto import decrypt
from app.core.ratelimit import RateLimiter
from app.llm.chat import ChatProvider
from app.llm.embeddings import EmbeddingProvider
from app.models import (
    Business,
    Conversation,
    ConversationStatus,
    Customer,
    Dialect,
    Message,
    MessageDirection,
    MessageSender,
    WhatsAppAccount,
)
from app.whatsapp.client import WhatsAppClient, WhatsAppError, WhatsAppSender
from app.whatsapp.inbound import Inbound

log = logging.getLogger(__name__)

SenderFactory = Callable[[WhatsAppAccount], WhatsAppSender]

CONFIRM_BUTTONS: dict[Dialect, list[tuple[str, str]]] = {
    Dialect.eg: [("confirm", "تأكيد ✅"), ("change", "تعديل ✏️")],
    Dialect.sa: [("confirm", "تأكيد ✅"), ("change", "تعديل ✏️")],
    Dialect.en: [("confirm", "Confirm ✅"), ("change", "Change ✏️")],
}
UNSUPPORTED_REPLY: dict[Dialect, str] = {
    Dialect.eg: "معلش، لسه مبقدرش أفهم غير الرسايل المكتوبة. ممكن تكتبلي طلبك؟ 🙏",
    Dialect.sa: "المعذرة، حالياً أقدر أقرأ الرسائل المكتوبة بس. ممكن تكتب لي طلبك؟ 🙏",
    Dialect.en: "Sorry, I can only read text messages for now. Could you type your request? 🙏",
}


def default_sender_factory(settings: Settings) -> SenderFactory:
    def build(account: WhatsAppAccount) -> WhatsAppSender:
        token = decrypt(account.access_token_encrypted)
        return WhatsAppClient(account.phone_number_id, token, settings.whatsapp_graph_url)

    return build


@dataclass
class Deps:
    sessionmaker: async_sessionmaker[AsyncSession]
    chat: ChatProvider
    embeddings: EmbeddingProvider
    settings: Settings
    sender_factory: SenderFactory
    limiter: RateLimiter


async def _customer(session: AsyncSession, business: Business, msg: Inbound) -> Customer:
    customer = await session.scalar(
        select(Customer).where(Customer.business_id == business.id, Customer.wa_id == msg.wa_id)
    )
    if customer is None:
        customer = Customer(
            business_id=business.id, wa_id=msg.wa_id, phone=msg.wa_id, name=msg.profile_name
        )
        session.add(customer)
        await session.flush()
    elif not customer.name and msg.profile_name:
        customer.name = msg.profile_name[:120]
    return customer


async def _conversation(
    session: AsyncSession, business: Business, customer: Customer
) -> Conversation:
    conv = await session.scalar(
        select(Conversation)
        .where(
            Conversation.business_id == business.id,
            Conversation.customer_id == customer.id,
            Conversation.status != ConversationStatus.closed,
        )
        .order_by(Conversation.last_message_at.desc().nulls_last())
        .limit(1)
    )
    if conv is None:
        conv = Conversation(business_id=business.id, customer_id=customer.id)
        session.add(conv)
        await session.flush()
    return conv


async def process_inbound(msg: Inbound, deps: Deps) -> str:
    """Returns an outcome label (for logs/tests). Never logs message text or phone numbers."""
    async with deps.sessionmaker() as session:
        account = await session.scalar(
            select(WhatsAppAccount).where(WhatsAppAccount.phone_number_id == msg.phone_number_id)
        )
        if account is None:
            log.warning("whatsapp: message for unknown phone_number_id")
            return "unknown_number"
        if await session.scalar(select(Message.id).where(Message.wa_message_id == msg.message_id)):
            return "duplicate"  # Meta retries deliveries
        business = await session.scalar(select(Business).where(Business.id == account.business_id))
        if business is None:
            return "unknown_number"

        customer = await _customer(session, business, msg)
        conv = await _conversation(session, business, customer)
        sender = deps.sender_factory(account)

        if msg.text is None:  # voice notes, images, stickers...
            session.add(
                Message(
                    business_id=business.id,
                    conversation_id=conv.id,
                    direction=MessageDirection.inbound,
                    sender=MessageSender.customer,
                    type=msg.type[:32],
                    content=f"[{msg.type}]",
                    wa_message_id=msg.message_id,
                )
            )
            try:
                await session.commit()
            except IntegrityError:
                return "duplicate"
            if conv.status is not ConversationStatus.human:
                await _send(sender, msg.wa_id, UNSUPPORTED_REPLY[business.dialect])
            return "unsupported"

        if not await deps.limiter.allow(f"{business.id}:{msg.wa_id}"):
            session.add(
                Message(
                    business_id=business.id,
                    conversation_id=conv.id,
                    direction=MessageDirection.inbound,
                    sender=MessageSender.customer,
                    content=msg.text,
                    wa_message_id=msg.message_id,
                )
            )
            await session.commit()
            log.warning("whatsapp: rate limited a customer of business %s", business.id)
            return "rate_limited"

        await sender.mark_read(msg.message_id, typing=conv.status is not ConversationStatus.human)
        ctx = AgentContext(
            session=session,
            business=business,
            customer=customer,
            conversation=conv,
            embeddings=deps.embeddings,
            now=local_now(business.timezone),
        )
        try:
            result = await Agent(deps.chat, deps.settings).respond(
                ctx, msg.text, wa_message_id=msg.message_id, message_type=msg.type[:32]
            )
            await session.commit()
        except IntegrityError:
            await session.rollback()
            return "duplicate"

        if result.reply is None:
            return "stored_human_mode"
        if result.awaiting_confirmation:
            wa_id = await _send(sender, msg.wa_id, result.reply, CONFIRM_BUTTONS[business.dialect])
        else:
            wa_id = await _send(sender, msg.wa_id, result.reply)
        if wa_id and result.reply_message_id is not None:
            row = await session.get(Message, result.reply_message_id)
            if row is not None:
                row.wa_message_id = wa_id
                await session.commit()
        return "replied" if wa_id else "send_failed"


async def _send(
    sender: WhatsAppSender, to: str, text: str, buttons: list[tuple[str, str]] | None = None
) -> str | None:
    try:
        if buttons:
            return await sender.send_buttons(to, text, buttons)
        return await sender.send_text(to, text)
    except WhatsAppError as exc:
        log.error("whatsapp: send failed (%s)", exc.status)
        return None
