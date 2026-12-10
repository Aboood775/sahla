import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import CreatedAt, TenantModel, str_enum


class Customer(CreatedAt, TenantModel):
    __tablename__ = "customers"
    __table_args__ = (UniqueConstraint("business_id", "wa_id"),)

    wa_id: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str | None] = mapped_column(String(120))
    phone: Mapped[str | None] = mapped_column(String(32))


class ConversationStatus(StrEnum):
    bot = "bot"
    human = "human"
    closed = "closed"


class Conversation(TenantModel):
    __tablename__ = "conversations"
    __table_args__ = (Index("ix_conversations_business_last", "business_id", "last_message_at"),)

    customer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("customers.id", ondelete="CASCADE"), index=True, nullable=False
    )
    status: Mapped[ConversationStatus] = mapped_column(
        str_enum(ConversationStatus, "conversation_status"),
        nullable=False,
        server_default=ConversationStatus.bot.value,
    )
    last_message_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Rolling summary of messages older than the verbatim history window.
    summary: Mapped[str | None] = mapped_column(Text)
    summary_upto: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class MessageDirection(StrEnum):
    inbound = "in"
    outbound = "out"


class MessageSender(StrEnum):
    customer = "customer"
    bot = "bot"
    agent = "agent"


class Message(CreatedAt, TenantModel):
    """business_id is denormalized here so tenancy checks and realtime filters stay one-hop."""

    __tablename__ = "messages"
    __table_args__ = (Index("ix_messages_conversation_created", "conversation_id", "created_at"),)

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False
    )
    direction: Mapped[MessageDirection] = mapped_column(
        str_enum(MessageDirection, "message_direction"), nullable=False
    )
    sender: Mapped[MessageSender] = mapped_column(
        str_enum(MessageSender, "message_sender"), nullable=False
    )
    type: Mapped[str] = mapped_column(String(32), nullable=False, server_default="text")
    content: Mapped[str] = mapped_column(Text, nullable=False)
    wa_message_id: Mapped[str | None] = mapped_column(String(128), unique=True)
    # clock_timestamp(), not now(): now() is frozen per transaction, so a customer message and the
    # bot's reply saved together would tie and history could come back out of order.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp(), nullable=False
    )
