import uuid
from typing import Annotated, Any

from pydantic import BaseModel, StringConstraints

from app.models import ConversationStatus


class PlaygroundMessage(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class ToolStep(BaseModel):
    name: str
    arguments: dict[str, Any]
    result: dict[str, Any]


class PlaygroundReply(BaseModel):
    conversation_id: uuid.UUID
    reply: str | None
    status: ConversationStatus
    tools: list[ToolStep]
    tokens_in: int
    tokens_out: int


class ChatLine(BaseModel):
    sender: str
    content: str


class PlaygroundState(BaseModel):
    conversation_id: uuid.UUID | None
    status: ConversationStatus | None
    messages: list[ChatLine]
