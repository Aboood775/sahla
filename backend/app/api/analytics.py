"""Business analytics: volume, resolution vs handoff, top questions, orders, bookings, cost."""

import math
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import Date, case, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.core.tenancy import CurrentBusinessDep, SessionDep
from app.llm.embeddings import EmbeddingProvider, get_embeddings
from app.models import (
    Booking,
    BookingStatus,
    Conversation,
    ConversationStatus,
    Message,
    MessageSender,
    Order,
    OrderStatus,
    UsageEvent,
)

router = APIRouter(prefix="/analytics", tags=["analytics"])

MAX_QUESTIONS = 200
CLUSTER_THRESHOLD = 0.82


class DayCount(BaseModel):
    day: date
    inbound: int
    outbound: int


class QuestionCluster(BaseModel):
    example: str
    count: int


class Analytics(BaseModel):
    days: int
    messages_per_day: list[DayCount]
    messages_total: int
    conversations: int
    handed_off: int
    resolution_rate: float | None  # share of conversations the bot closed without a human
    handoff_rate: float | None
    orders: int
    revenue: Decimal
    bookings: dict[str, int]
    top_questions: list[QuestionCluster]
    tokens_in: int
    tokens_out: int
    estimated_cost_usd: float


def _cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def cluster_questions(
    texts: list[str], vectors: list[list[float]], threshold: float = CLUSTER_THRESHOLD
) -> list[QuestionCluster]:
    """Greedy single-pass clustering on unit vectors; keeps the first message as the example."""
    centroids: list[list[float]] = []
    clusters: list[QuestionCluster] = []
    for text, vector in zip(texts, vectors, strict=True):
        best, best_sim = -1, threshold
        for i, centroid in enumerate(centroids):
            sim = _cosine(vector, centroid)
            if sim >= best_sim:
                best, best_sim = i, sim
        if best < 0:
            centroids.append(list(vector))
            clusters.append(QuestionCluster(example=text, count=1))
        else:
            n = clusters[best].count
            merged = [(c * n + v) / (n + 1) for c, v in zip(centroids[best], vector, strict=True)]
            norm = math.sqrt(sum(x * x for x in merged)) or 1.0
            centroids[best] = [x / norm for x in merged]
            clusters[best].count += 1
    return sorted(clusters, key=lambda c: -c.count)


async def _top_questions(
    session: AsyncSession, embeddings: EmbeddingProvider, business_id: object, since: datetime
) -> list[QuestionCluster]:
    rows = await session.scalars(
        select(Message.content)
        .where(
            Message.business_id == business_id,
            Message.sender == MessageSender.customer,
            Message.type.in_(("text", "interactive")),
            Message.created_at >= since,
        )
        .order_by(Message.created_at.desc())
        .limit(MAX_QUESTIONS)
    )
    # Questions only: skip greetings, confirmations and very short replies.
    texts = [t.strip() for t in rows if len(t.strip()) >= 8]
    if not texts:
        return []
    vectors = await embeddings.embed(texts, task="query")
    return cluster_questions(texts, vectors)[:8]


@router.get("")
async def analytics(
    business: CurrentBusinessDep,
    session: SessionDep,
    embeddings: Annotated[EmbeddingProvider, Depends(get_embeddings)],
    settings: Annotated[Settings, Depends(get_settings)],
    days: Annotated[int, Query(ge=1, le=90)] = 30,
    questions: bool = True,
) -> Analytics:
    since = datetime.now(UTC) - timedelta(days=days)
    bid = business.id

    day = cast(func.timezone(business.timezone, Message.created_at), Date)
    per_day = await session.execute(
        select(
            day.label("day"),
            func.count().filter(Message.sender == MessageSender.customer),
            func.count().filter(Message.sender != MessageSender.customer),
        )
        .where(Message.business_id == bid, Message.created_at >= since)
        .group_by(day)
        .order_by(day)
    )
    counts = {d: (i, o) for d, i, o in per_day}
    today = datetime.now(UTC).date()
    series = [
        DayCount(day=d, inbound=counts.get(d, (0, 0))[0], outbound=counts.get(d, (0, 0))[1])
        for d in (today - timedelta(days=days - 1 - k) for k in range(days))
    ]

    # Conversations with customer activity in the period; a human was involved if the chat is
    # in human mode or a staff member replied in it.
    active = (
        select(Message.conversation_id)
        .where(Message.business_id == bid, Message.created_at >= since)
        .distinct()
        .subquery()
    )
    staff = (
        select(Message.conversation_id)
        .where(Message.business_id == bid, Message.sender == MessageSender.agent)
        .distinct()
        .subquery()
    )
    conv_row = (
        await session.execute(
            select(
                func.count(),
                func.count().filter(
                    (Conversation.status == ConversationStatus.human)
                    | Conversation.id.in_(select(staff.c.conversation_id))
                ),
            ).where(Conversation.id.in_(select(active.c.conversation_id)))
        )
    ).one()
    conversations, handed_off = int(conv_row[0]), int(conv_row[1])

    order_row = (
        await session.execute(
            select(
                func.count(),
                func.coalesce(
                    func.sum(case((Order.status != OrderStatus.cancelled, Order.total), else_=0)), 0
                ),
            ).where(Order.business_id == bid, Order.created_at >= since)
        )
    ).one()
    booking_rows = await session.execute(
        select(Booking.status, func.count())
        .where(Booking.business_id == bid, Booking.created_at >= since)
        .group_by(Booking.status)
    )
    bookings = {s.value: 0 for s in BookingStatus}
    for status, n in booking_rows:
        bookings[status.value] = n

    usage = (
        await session.execute(
            select(
                func.coalesce(func.sum(UsageEvent.tokens_in), 0),
                func.coalesce(func.sum(UsageEvent.tokens_out), 0),
            ).where(UsageEvent.business_id == bid, UsageEvent.created_at >= since)
        )
    ).one()
    tokens_in, tokens_out = int(usage[0]), int(usage[1])
    cost = (
        tokens_in * settings.llm_price_in_per_million
        + tokens_out * settings.llm_price_out_per_million
    ) / 1_000_000

    top = await _top_questions(session, embeddings, bid, since) if questions else []
    return Analytics(
        days=days,
        messages_per_day=series,
        messages_total=sum(d.inbound + d.outbound for d in series),
        conversations=conversations,
        handed_off=handed_off,
        resolution_rate=round(1 - handed_off / conversations, 4) if conversations else None,
        handoff_rate=round(handed_off / conversations, 4) if conversations else None,
        orders=int(order_row[0]),
        revenue=Decimal(order_row[1]),
        bookings=bookings,
        top_questions=top,
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        estimated_cost_usd=round(cost, 4),
    )
