"""Per-message state shared by the agent loop and its tools."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.llm.embeddings import EmbeddingProvider
from app.models import Business, Conversation, Customer


@dataclass
class AgentContext:
    session: AsyncSession
    business: Business
    customer: Customer
    conversation: Conversation
    embeddings: EmbeddingProvider
    now: datetime  # timezone-aware, in the business's timezone
    trace: list[dict[str, Any]] = field(default_factory=list)

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.business.timezone)
