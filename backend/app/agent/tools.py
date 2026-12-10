"""Agent tools: JSON schemas for the LLM and their server-side implementations.

Every fact the agent states about prices, items, policies or slots must come from here.
Totals, availability and ownership are always computed/checked on the server.
"""

import uuid
from collections.abc import Awaitable, Callable
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import select

from app.agent.context import AgentContext
from app.agent.slots import ACTIVE_BOOKING, available_slots
from app.models import Booking, BookingStatus, CatalogItem, ConversationStatus, Order
from app.rag.retrieval import hybrid_search
from app.rag.text import normalize, tokenize

MAX_QTY = 50
MAX_BOOKING_DAYS_AHEAD = 60

Result = dict[str, Any]


def _fn(name: str, description: str, properties: dict[str, Any], required: list[str]) -> Any:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {"type": "object", "properties": properties, "required": required},
        },
    }


TOOL_SPECS: list[dict[str, Any]] = [
    _fn(
        "search_knowledge",
        "Search the business's documents (menu notes, FAQs, policies, delivery, payment, address, "
        "opening details). Use for any question about the business that is not a catalog price.",
        {"query": {"type": "string", "description": "The customer's question, rephrased."}},
        ["query"],
    ),
    _fn(
        "list_catalog",
        "List products/services with their ids and prices. Always use it before quoting a price "
        "or creating an order. Filters are optional.",
        {
            "query": {"type": "string", "description": "Words to match in name/description."},
            "category": {"type": "string"},
            "max_price": {"type": "number"},
        },
        [],
    ),
    _fn(
        "create_order",
        "Prepare or place an order. First call with customer_confirmed=false to get the summary "
        "and total, show it to the customer and ask them to confirm. Only after the customer "
        "explicitly says yes, call again with customer_confirmed=true to place it.",
        {
            "items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "item_id": {"type": "string", "description": "id from list_catalog"},
                        "qty": {"type": "integer", "minimum": 1},
                    },
                    "required": ["item_id", "qty"],
                },
            },
            "address": {"type": "string"},
            "notes": {"type": "string"},
            "customer_confirmed": {"type": "boolean"},
        },
        ["items", "customer_confirmed"],
    ),
    _fn(
        "check_availability",
        "Free appointment times for a date (YYYY-MM-DD, in the business's timezone).",
        {"date": {"type": "string"}, "service": {"type": "string"}},
        ["date"],
    ),
    _fn(
        "book_appointment",
        "Prepare or book an appointment at a time returned by check_availability. First call with "
        "customer_confirmed=false and ask the customer to confirm; after an explicit yes call "
        "again with customer_confirmed=true.",
        {
            "starts_at": {"type": "string", "description": "Local time, YYYY-MM-DDTHH:MM"},
            "service": {"type": "string"},
            "name": {"type": "string", "description": "Customer's name for the booking"},
            "customer_confirmed": {"type": "boolean"},
        },
        ["starts_at", "service", "name", "customer_confirmed"],
    ),
    _fn(
        "list_my_bookings",
        "The customer's upcoming bookings (with ids, needed to cancel).",
        {},
        [],
    ),
    _fn(
        "cancel_booking",
        "Cancel one of the customer's bookings by id (from list_my_bookings).",
        {"booking_id": {"type": "string"}},
        ["booking_id"],
    ),
    _fn(
        "handoff_to_human",
        "Transfer the chat to a human staff member: when the customer asks for a person, is "
        "upset, or you cannot help (missing information, complaints, special requests).",
        {"reason": {"type": "string"}},
        ["reason"],
    ),
]


def _money(value: Decimal) -> str:
    return f"{value:.2f}"


def _item_view(item: CatalogItem) -> Result:
    view: Result = {
        "item_id": str(item.id),
        "name": item.name_ar,
        "price": _money(item.price),
        "currency": item.currency,
    }
    if item.name_en:
        view["name_en"] = item.name_en
    if item.category:
        view["category"] = item.category
    if item.description:
        view["description"] = item.description[:200]
    if not item.is_available:
        view["available"] = False
    return view


async def search_knowledge(ctx: AgentContext, query: str = "", **_: Any) -> Result:
    hits = await hybrid_search(ctx.session, ctx.embeddings, ctx.business.id, query, k=4)
    if not hits:
        return {
            "results": [],
            "note": "Nothing found. Say you don't have this information and offer a human.",
        }
    return {
        "results": [
            {"source": h.metadata.get("filename", "document"), "text": h.content} for h in hits
        ]
    }


async def list_catalog(
    ctx: AgentContext,
    query: str | None = None,
    category: str | None = None,
    max_price: float | None = None,
    **_: Any,
) -> Result:
    items = list(
        await ctx.session.scalars(
            select(CatalogItem)
            .where(CatalogItem.business_id == ctx.business.id)
            .order_by(CatalogItem.category, CatalogItem.name_ar)
            .limit(500)
        )
    )
    if category:
        wanted = normalize(category)
        items = [i for i in items if i.category and wanted in normalize(i.category)]
    if max_price is not None:
        items = [i for i in items if i.price <= Decimal(str(max_price))]
    if query:
        terms = tokenize(query)

        def score(item: CatalogItem) -> int:
            haystack = normalize(
                " ".join(
                    filter(None, [item.name_ar, item.name_en, item.description, item.category])
                )
            )
            return sum(1 for t in terms if t in haystack or t.removeprefix("ال") in haystack)

        scored = [(score(i), i) for i in items]
        matched = [i for s, i in sorted(scored, key=lambda x: -x[0]) if s > 0]
        items = matched or items  # nothing matched: show the menu rather than "not found"
    total = len(items)
    return {"items": [_item_view(i) for i in items[:25]], "total": total}


async def create_order(
    ctx: AgentContext,
    items: list[dict[str, Any]] | None = None,
    address: str | None = None,
    notes: str | None = None,
    customer_confirmed: bool = False,
    **_: Any,
) -> Result:
    if not items:
        return {"error": "No items. Ask what they want, then use list_catalog for item ids."}
    lines: list[tuple[CatalogItem, int]] = []
    for raw in items:
        try:
            item_id = uuid.UUID(str(raw.get("item_id")))
            qty = int(raw.get("qty", 1))
        except (ValueError, TypeError):
            return {"error": f"Invalid item_id {raw.get('item_id')!r}: use ids from list_catalog."}
        if not 1 <= qty <= MAX_QTY:
            return {"error": f"Quantity must be between 1 and {MAX_QTY}."}
        item = await ctx.session.scalar(
            select(CatalogItem).where(
                CatalogItem.id == item_id, CatalogItem.business_id == ctx.business.id
            )
        )
        if item is None:
            return {"error": f"Unknown item_id {item_id}: use ids from list_catalog."}
        if not item.is_available:
            return {"error": f"'{item.name_ar}' is not available right now."}
        lines.append((item, qty))

    currency = lines[0][0].currency
    total = sum((item.price * qty for item, qty in lines), Decimal("0"))
    snapshot = [
        {
            "item_id": str(item.id),
            "name": item.name_ar,
            "qty": qty,
            "unit_price": _money(item.price),
            "line_total": _money(item.price * qty),
        }
        for item, qty in lines
    ]
    summary: Result = {
        "items": snapshot,
        "total": _money(total),
        "currency": currency,
        "address": address,
        "notes": notes,
    }
    if not customer_confirmed:
        return {
            "status": "awaiting_confirmation",
            "summary": summary,
            "instruction": "Show this summary and total, then ask the customer to confirm.",
        }
    order = Order(
        business_id=ctx.business.id,
        customer_id=ctx.customer.id,
        items=snapshot,
        total=total,
        address=(address or None),
        notes=(notes or None),
    )
    ctx.session.add(order)
    await ctx.session.flush()
    return {"status": "placed", "order_id": str(order.id)[:8], "summary": summary}


def _parse_day(value: str, today: date) -> date | None:
    try:
        day = date.fromisoformat(value.strip()[:10])
    except ValueError:
        return None
    if day < today or day > today + timedelta(days=MAX_BOOKING_DAYS_AHEAD):
        return None
    return day


async def check_availability(
    ctx: AgentContext, date: str = "", service: str | None = None, **_: Any
) -> Result:
    day = _parse_day(date, ctx.now.date())
    if day is None:
        return {
            "error": f"Use a date between {ctx.now.date()} and "
            f"{ctx.now.date() + timedelta(days=MAX_BOOKING_DAYS_AHEAD)} (YYYY-MM-DD)."
        }
    slots = await available_slots(ctx.session, ctx.business.id, day, ctx.tz, ctx.now)
    return {
        "date": day.isoformat(),
        "weekday": day.strftime("%A"),
        "available_times": [s.starts_at.strftime("%H:%M") for s in slots],
        "note": None if slots else "No free times that day. Suggest another day.",
    }


async def book_appointment(
    ctx: AgentContext,
    starts_at: str = "",
    service: str = "",
    name: str = "",
    customer_confirmed: bool = False,
    **_: Any,
) -> Result:
    try:
        local = datetime.fromisoformat(starts_at.strip()[:16])
    except ValueError:
        return {"error": "starts_at must be YYYY-MM-DDTHH:MM (business local time)."}
    when = local.replace(tzinfo=ctx.tz) if local.tzinfo is None else local.astimezone(ctx.tz)
    if _parse_day(when.date().isoformat(), ctx.now.date()) is None:
        return {"error": "That date is outside the bookable range."}
    free = {
        s.starts_at
        for s in await available_slots(ctx.session, ctx.business.id, when.date(), ctx.tz, ctx.now)
    }
    if when not in free:
        return {
            "error": "That time is not available. Call check_availability and offer free times."
        }
    if not service.strip() or not name.strip():
        return {"error": "Ask for the service and the customer's name first."}
    details = {
        "date": when.date().isoformat(),
        "time": when.strftime("%H:%M"),
        "service": service.strip(),
        "name": name.strip(),
    }
    if not customer_confirmed:
        return {
            "status": "awaiting_confirmation",
            "booking": details,
            "instruction": "Repeat these details and ask the customer to confirm.",
        }
    booking = Booking(
        business_id=ctx.business.id,
        customer_id=ctx.customer.id,
        service=service.strip()[:200],
        starts_at=when,
    )
    ctx.session.add(booking)
    if not ctx.customer.name:
        ctx.customer.name = name.strip()[:120]
    await ctx.session.flush()
    return {"status": "booked", "booking_id": str(booking.id), "booking": details}


async def list_my_bookings(ctx: AgentContext, **_: Any) -> Result:
    rows = await ctx.session.scalars(
        select(Booking)
        .where(
            Booking.business_id == ctx.business.id,
            Booking.customer_id == ctx.customer.id,
            Booking.status.in_(ACTIVE_BOOKING),
            Booking.starts_at >= ctx.now,
        )
        .order_by(Booking.starts_at)
    )
    return {
        "bookings": [
            {
                "booking_id": str(b.id),
                "service": b.service,
                "starts_at": b.starts_at.astimezone(ctx.tz).strftime("%Y-%m-%d %H:%M"),
                "status": b.status.value,
            }
            for b in rows
        ]
    }


async def cancel_booking(ctx: AgentContext, booking_id: str = "", **_: Any) -> Result:
    try:
        bid = uuid.UUID(booking_id.strip())
    except ValueError:
        return {"error": "Invalid booking_id: use list_my_bookings."}
    booking = await ctx.session.scalar(
        select(Booking).where(
            Booking.id == bid,
            Booking.business_id == ctx.business.id,
            Booking.customer_id == ctx.customer.id,
        )
    )
    if booking is None or booking.status not in ACTIVE_BOOKING:
        return {"error": "No active booking with that id for this customer."}
    booking.status = BookingStatus.cancelled
    await ctx.session.flush()
    return {"status": "cancelled", "booking_id": str(booking.id)}


async def handoff_to_human(ctx: AgentContext, reason: str = "", **_: Any) -> Result:
    ctx.conversation.status = ConversationStatus.human
    await ctx.session.flush()
    return {
        "status": "handed_off",
        "instruction": "Tell the customer a team member will reply soon. Do not promise a time.",
    }


ToolFn = Callable[..., Awaitable[Result]]

TOOLS: dict[str, ToolFn] = {
    "search_knowledge": search_knowledge,
    "list_catalog": list_catalog,
    "create_order": create_order,
    "check_availability": check_availability,
    "book_appointment": book_appointment,
    "list_my_bookings": list_my_bookings,
    "cancel_booking": cancel_booking,
    "handoff_to_human": handoff_to_human,
}


async def run_tool(ctx: AgentContext, name: str, arguments: dict[str, Any]) -> Result:
    fn = TOOLS.get(name)
    if fn is None:
        return {"error": f"Unknown tool {name}."}
    if "_invalid_json" in arguments:
        return {"error": "Arguments were not valid JSON. Try again."}
    try:
        return await fn(ctx, **arguments)
    except (TypeError, ValueError, InvalidOperation) as exc:
        return {"error": f"Bad arguments: {exc}"[:300]}
