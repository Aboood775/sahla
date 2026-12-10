from datetime import time
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Numeric, SmallInteger, String, Text, Time, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import CreatedAt, TenantModel


class CatalogItem(CreatedAt, TenantModel):
    __tablename__ = "catalog_items"
    __table_args__ = (CheckConstraint("price >= 0", name="price_non_negative"),)

    name_ar: Mapped[str] = mapped_column(String(200), nullable=False)
    name_en: Mapped[str | None] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, server_default="EGP")
    category: Mapped[str | None] = mapped_column(String(100), index=True)
    is_available: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))


class SlotRule(TenantModel):
    __tablename__ = "slot_rules"
    __table_args__ = (
        # 0 = Monday ... 6 = Sunday (Python's date.weekday()).
        CheckConstraint("weekday BETWEEN 0 AND 6", name="weekday_range"),
        CheckConstraint("end_time > start_time", name="end_after_start"),
        CheckConstraint("slot_minutes BETWEEN 5 AND 480", name="slot_minutes_range"),
        CheckConstraint("capacity >= 1", name="capacity_positive"),
    )

    weekday: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    slot_minutes: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    capacity: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="1")
