"""Appointment slot computation from slot_rules minus existing bookings."""

from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Booking, BookingStatus, SlotRule

ACTIVE_BOOKING = (BookingStatus.booked, BookingStatus.confirmed)


@dataclass(frozen=True)
class Slot:
    starts_at: datetime
    remaining: int


async def available_slots(
    session: AsyncSession, business_id: object, day: date, tz: ZoneInfo, now: datetime
) -> list[Slot]:
    rules = list(
        await session.scalars(
            select(SlotRule)
            .where(SlotRule.business_id == business_id, SlotRule.weekday == day.weekday())
            .order_by(SlotRule.start_time)
        )
    )
    if not rules:
        return []
    day_start = datetime.combine(day, time.min, tzinfo=tz)
    taken = Counter(
        b.astimezone(tz)
        for b in await session.scalars(
            select(Booking.starts_at).where(
                Booking.business_id == business_id,
                Booking.status.in_(ACTIVE_BOOKING),
                Booking.starts_at >= day_start,
                Booking.starts_at < day_start + timedelta(days=1),
            )
        )
    )
    slots: dict[datetime, int] = {}
    for rule in rules:
        step = timedelta(minutes=rule.slot_minutes)
        start = datetime.combine(day, rule.start_time, tzinfo=tz)
        end = datetime.combine(day, rule.end_time, tzinfo=tz)
        while start + step <= end:
            if start > now:
                remaining = rule.capacity - taken.get(start, 0)
                if remaining > 0:
                    slots[start] = max(slots.get(start, 0), remaining)
            start += step
    return [Slot(s, r) for s, r in sorted(slots.items())]
