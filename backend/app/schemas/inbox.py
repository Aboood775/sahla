import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import BaseModel, StringConstraints

from app.models import BookingStatus, ConversationStatus, MessageSender, OrderStatus


class CustomerOut(BaseModel):
    id: uuid.UUID
    name: str | None
    phone: str | None
    is_playground: bool


class ConversationOut(BaseModel):
    id: uuid.UUID
    status: ConversationStatus
    last_message_at: datetime | None
    last_message: str | None
    last_sender: MessageSender | None
    customer: CustomerOut


class MessageOut(BaseModel):
    id: uuid.UUID
    sender: MessageSender
    type: str
    content: str
    created_at: datetime


class AgentReply(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4096)]


class SendResult(BaseModel):
    message: MessageOut
    delivery: str


class OrderOut(BaseModel):
    id: uuid.UUID
    status: OrderStatus
    items: list[dict[str, Any]]
    total: Decimal
    address: str | None
    notes: str | None
    created_at: datetime
    customer: CustomerOut


class OrderUpdate(BaseModel):
    status: OrderStatus
    notify: bool = True


class BookingOut(BaseModel):
    id: uuid.UUID
    status: BookingStatus
    service: str
    starts_at: datetime
    notes: str | None
    customer: CustomerOut


class BookingUpdate(BaseModel):
    status: Literal["confirmed", "cancelled", "done"]
    notify: bool = True


class StatusChange(BaseModel):
    delivery: str | None
