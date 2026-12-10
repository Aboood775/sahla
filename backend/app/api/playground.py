"""Playground: chat with the business's agent from the dashboard, without WhatsApp."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select, update

from app.agent.context import AgentContext
from app.agent.loop import Agent, local_now
from app.config import Settings, get_settings
from app.core.security import CurrentUserDep
from app.core.tenancy import CurrentBusinessDep, SessionDep
from app.llm.chat import ChatProvider, get_chat
from app.llm.embeddings import EmbeddingProvider, get_embeddings
from app.models import Business, Conversation, ConversationStatus, Customer, Message
from app.schemas.playground import (
    ChatLine,
    PlaygroundMessage,
    PlaygroundReply,
    PlaygroundState,
    ToolStep,
)

router = APIRouter(prefix="/playground", tags=["playground"])

ChatDep = Annotated[ChatProvider, Depends(get_chat)]
EmbeddingsDep = Annotated[EmbeddingProvider, Depends(get_embeddings)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


def _wa_id(user_id: object) -> str:
    return f"playground:{user_id}"[:32]


async def _customer(session: SessionDep, business: Business, wa_id: str) -> Customer:
    customer = await session.scalar(
        select(Customer).where(Customer.business_id == business.id, Customer.wa_id == wa_id)
    )
    if customer is None:
        customer = Customer(business_id=business.id, wa_id=wa_id, name=None)
        session.add(customer)
        await session.flush()
    return customer


async def _open_conversation(
    session: SessionDep, business: Business, customer: Customer, create: bool
) -> Conversation | None:
    conv = await session.scalar(
        select(Conversation)
        .where(
            Conversation.business_id == business.id,
            Conversation.customer_id == customer.id,
            Conversation.status != ConversationStatus.closed,
        )
        .order_by(Conversation.last_message_at.desc().nulls_first())
        .limit(1)
    )
    if conv is None and create:
        conv = Conversation(business_id=business.id, customer_id=customer.id)
        session.add(conv)
        await session.flush()
    return conv


@router.post("/chat")
async def chat(
    payload: PlaygroundMessage,
    user: CurrentUserDep,
    business: CurrentBusinessDep,
    session: SessionDep,
    llm: ChatDep,
    embeddings: EmbeddingsDep,
    settings: SettingsDep,
) -> PlaygroundReply:
    customer = await _customer(session, business, _wa_id(user.id))
    conv = await _open_conversation(session, business, customer, create=True)
    if conv is None:  # create=True always returns one
        raise RuntimeError("conversation not created")
    ctx = AgentContext(
        session=session,
        business=business,
        customer=customer,
        conversation=conv,
        embeddings=embeddings,
        now=local_now(business.timezone),
    )
    result = await Agent(llm, settings).respond(ctx, payload.message)
    await session.commit()
    return PlaygroundReply(
        conversation_id=conv.id,
        reply=result.reply,
        status=result.status,
        tools=[
            ToolStep(name=t["name"], arguments=t["arguments"], result=t["result"])
            for t in result.trace
        ],
        tokens_in=result.tokens_in,
        tokens_out=result.tokens_out,
    )


@router.get("/state")
async def state(
    user: CurrentUserDep, business: CurrentBusinessDep, session: SessionDep
) -> PlaygroundState:
    customer = await _customer(session, business, _wa_id(user.id))
    conv = await _open_conversation(session, business, customer, create=False)
    await session.commit()
    if conv is None:
        return PlaygroundState(conversation_id=None, status=None, messages=[])
    rows = await session.scalars(
        select(Message).where(Message.conversation_id == conv.id).order_by(Message.created_at)
    )
    return PlaygroundState(
        conversation_id=conv.id,
        status=conv.status,
        messages=[ChatLine(sender=r.sender.value, content=r.content) for r in rows],
    )


@router.post("/reset", status_code=204)
async def reset(user: CurrentUserDep, business: CurrentBusinessDep, session: SessionDep) -> None:
    """Close the playground conversation so the next message starts fresh (memory cleared)."""
    customer = await _customer(session, business, _wa_id(user.id))
    await session.execute(
        update(Conversation)
        .where(
            Conversation.business_id == business.id,
            Conversation.customer_id == customer.id,
            Conversation.status != ConversationStatus.closed,
        )
        .values(status=ConversationStatus.closed)
    )
    await session.commit()
