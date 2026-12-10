import uuid
from enum import StrEnum
from typing import Any

from sqlalchemy import ARRAY, Boolean, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, TenantModel, UUIDPk, str_enum


class BusinessType(StrEnum):
    restaurant = "restaurant"
    clinic = "clinic"
    shop = "shop"
    other = "other"


class Dialect(StrEnum):
    eg = "eg"
    sa = "sa"
    en = "en"


class Business(UUIDPk, CreatedAt, Base):
    __tablename__ = "businesses"

    # Supabase auth.users.id. MVP: one business per owner.
    owner_user_id: Mapped[uuid.UUID] = mapped_column(unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    type: Mapped[BusinessType] = mapped_column(
        str_enum(BusinessType, "business_type"), nullable=False
    )
    dialect: Mapped[Dialect] = mapped_column(
        str_enum(Dialect, "dialect"), nullable=False, server_default=Dialect.eg.value
    )
    tone: Mapped[str] = mapped_column(String(60), nullable=False, server_default="friendly")
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, server_default="Africa/Cairo")
    # {"sat": [{"open": "09:00", "close": "17:00"}], ...}
    hours: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    handoff_keywords: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, server_default=text("'{}'::text[]")
    )


class WhatsAppAccount(TenantModel):
    __tablename__ = "whatsapp_accounts"

    phone_number_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    waba_id: Mapped[str] = mapped_column(String(64), nullable=False)
    display_phone: Mapped[str] = mapped_column(String(32), nullable=False)
    access_token_encrypted: Mapped[str] = mapped_column(Text, nullable=False)
    verified: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
