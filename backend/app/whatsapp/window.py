"""WhatsApp 24-hour customer-service window."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Message, MessageSender

WINDOW = timedelta(hours=24)


async def last_customer_message_at(
    session: AsyncSession, conversation_id: object
) -> datetime | None:
    value: datetime | None = await session.scalar(
        select(func.max(Message.created_at)).where(
            Message.conversation_id == conversation_id, Message.sender == MessageSender.customer
        )
    )
    return value


def within_window(last_customer_at: datetime | None, now: datetime | None = None) -> bool:
    """Free-form messages are allowed only within 24h of the customer's last message."""
    if last_customer_at is None:
        return False
    return (now or datetime.now(UTC)) - last_customer_at < WINDOW
