from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.tools import run_tool
from app.models import Booking, BookingStatus, ConversationStatus, Customer, Order
from tests.agent_helpers import seeded_context


async def test_catalog_search_and_filters(db_session: AsyncSession) -> None:
    ctx = await seeded_context(db_session, "restaurant")
    koshari = await run_tool(ctx, "list_catalog", {"query": "عايز كشري"})
    names = [i["name"] for i in koshari["items"]]
    assert "كشري كبير" in names
    assert all("كشري" in n for n in names[:4])

    cheap = await run_tool(ctx, "list_catalog", {"max_price": 20})
    assert {i["name"] for i in cheap["items"]} == {"شاي", "بيبسي"}

    drinks = await run_tool(ctx, "list_catalog", {"category": "مشروبات"})
    assert drinks["total"] == 3


async def test_order_preview_then_confirm(db_session: AsyncSession) -> None:
    ctx = await seeded_context(db_session, "restaurant")
    items = {i["name"]: i["item_id"] for i in (await run_tool(ctx, "list_catalog", {}))["items"]}
    order_items = [{"item_id": items["كشري كبير"], "qty": 2}, {"item_id": items["شاي"], "qty": 1}]

    preview = await run_tool(
        ctx,
        "create_order",
        {"items": order_items, "address": "الزقازيق، القومية", "customer_confirmed": False},
    )
    assert preview["status"] == "awaiting_confirmation"
    assert preview["summary"]["total"] == "100.00"  # 2*45 + 10, computed server-side
    count = await db_session.scalar(
        select(func.count()).select_from(Order).where(Order.business_id == ctx.business.id)
    )
    assert count == 0

    placed = await run_tool(ctx, "create_order", {"items": order_items, "customer_confirmed": True})
    assert placed["status"] == "placed"
    order = await db_session.scalar(select(Order).where(Order.business_id == ctx.business.id))
    assert order is not None
    assert order.total == Decimal("100.00")
    assert order.customer_id == ctx.customer.id


async def test_order_rejects_invented_items(db_session: AsyncSession) -> None:
    ctx = await seeded_context(db_session, "restaurant")
    bad = await run_tool(
        ctx,
        "create_order",
        {"items": [{"item_id": "pizza-123", "qty": 1}], "customer_confirmed": True},
    )
    assert "error" in bad
    items = (await run_tool(ctx, "list_catalog", {}))["items"]
    too_many = await run_tool(
        ctx,
        "create_order",
        {"items": [{"item_id": items[0]["item_id"], "qty": 500}], "customer_confirmed": False},
    )
    assert "error" in too_many


async def test_availability_booking_and_cancel(db_session: AsyncSession) -> None:
    ctx = await seeded_context(db_session, "clinic")
    slots = await run_tool(ctx, "check_availability", {"date": "2030-01-05"})
    assert slots["weekday"] == "Saturday"
    assert slots["available_times"][0] == "16:00"
    assert len(slots["available_times"]) == 12

    friday = await run_tool(ctx, "check_availability", {"date": "2030-01-04"})
    assert "error" in friday  # in the past relative to FIXED_NOW
    closed = await run_tool(ctx, "check_availability", {"date": "2030-01-11"})  # a Friday
    assert closed["available_times"] == []

    args = {"starts_at": "2030-01-05T16:30", "service": "تنظيف أسنان", "name": "نورة"}
    preview = await run_tool(ctx, "book_appointment", {**args, "customer_confirmed": False})
    assert preview["status"] == "awaiting_confirmation"
    booked = await run_tool(ctx, "book_appointment", {**args, "customer_confirmed": True})
    assert booked["status"] == "booked"
    assert ctx.customer.name == "نورة"

    after = await run_tool(ctx, "check_availability", {"date": "2030-01-05"})
    assert "16:30" not in after["available_times"]
    taken = await run_tool(ctx, "book_appointment", {**args, "customer_confirmed": True})
    assert "error" in taken
    off_grid = await run_tool(
        ctx,
        "book_appointment",
        {**args, "starts_at": "2030-01-05T16:10", "customer_confirmed": True},
    )
    assert "error" in off_grid

    mine = await run_tool(ctx, "list_my_bookings", {})
    assert len(mine["bookings"]) == 1
    booking_id = mine["bookings"][0]["booking_id"]

    # Another customer of the same clinic cannot cancel it.
    other = Customer(business_id=ctx.business.id, wa_id="966500000000")
    db_session.add(other)
    await db_session.flush()
    original = ctx.customer
    ctx.customer = other
    assert "error" in await run_tool(ctx, "cancel_booking", {"booking_id": booking_id})
    ctx.customer = original

    cancelled = await run_tool(ctx, "cancel_booking", {"booking_id": booking_id})
    assert cancelled["status"] == "cancelled"
    booking = await db_session.scalar(select(Booking).where(Booking.business_id == ctx.business.id))
    assert booking is not None and booking.status is BookingStatus.cancelled


async def test_search_knowledge_and_handoff(db_session: AsyncSession) -> None:
    ctx = await seeded_context(db_session, "restaurant")
    found = await run_tool(ctx, "search_knowledge", {"query": "مصاريف التوصيل كام"})
    assert any("15 جنيه" in r["text"] for r in found["results"])

    handed = await run_tool(ctx, "handoff_to_human", {"reason": "complaint"})
    assert handed["status"] == "handed_off"
    assert ctx.conversation.status is ConversationStatus.human


async def test_unknown_tool_and_bad_args(db_session: AsyncSession) -> None:
    ctx = await seeded_context(db_session, "restaurant")
    assert "error" in await run_tool(ctx, "delete_database", {})
    assert "error" in await run_tool(ctx, "list_catalog", {"_invalid_json": "{oops"})
    assert "error" in await run_tool(ctx, "check_availability", {"date": "بكرة"})
