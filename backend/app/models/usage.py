from sqlalchemy import Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import CreatedAt, TenantModel


class UsageEvent(CreatedAt, TenantModel):
    __tablename__ = "usage_events"
    __table_args__ = (Index("ix_usage_events_business_created", "business_id", "created_at"),)

    kind: Mapped[str] = mapped_column(
        String(48), nullable=False
    )  # e.g. llm_call, tool:create_order
    tokens_in: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    tokens_out: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
