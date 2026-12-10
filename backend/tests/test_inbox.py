import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.security import JWTVerifier, get_jwt_verifier
from app.main import create_app
from app.models import (
    Booking,
    Business,
    Conversation,
    Customer,
    Message,
    MessageDirection,
    MessageSender,
    Order,
    WhatsAppAccount,
)
from app.whatsapp.outbound import get_sender_factory
from tests.conftest import BUSINESS, auth_headers


class FakeSender:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    async def send_text(self, to: str, text: str) -> str:
        self.sent.append((to, text))
        return f"wamid.out{len(self.sent)}"


@pytest.fixture
def sender() -> FakeSender:
    return FakeSender()


@pytest.fixture
async def client(
    test_verifier: JWTVerifier, db_session: AsyncSession, sender: FakeSender
) -> AsyncIterator[AsyncClient]:
    app = create_app()

    async def _session() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides.update(
        {
            get_jwt_verifier: lambda: test_verifier,
            get_session: _session,
            get_sender_factory: lambda: lambda account: sender,
        }
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def _world(
    client: AsyncClient, db: AsyncSession, *, connected: bool = True, hours_ago: float = 1
) -> dict[str, Any]:
    headers = auth_headers(uuid.uuid4())
    business_id = (await client.post("/businesses", json=BUSINESS, headers=headers)).json()["id"]
    business = await db.get(Business, uuid.UUID(business_id))
    assert business is not None
    customer = Customer(business_id=business.id, wa_id="201055556666", name="منى")
    db.add(customer)
    await db.flush()
    conv = Conversation(
        business_id=business.id, customer_id=customer.id, last_message_at=datetime.now(UTC)
    )
    db.add(conv)
    await db.flush()
    db.add(
        Message(
            business_id=business.id,
            conversation_id=conv.id,
            direction=MessageDirection.inbound,
            sender=MessageSender.customer,
            content="عايزة أكلم حد",
            wa_message_id=f"w{uuid.uuid4().hex[:8]}",
        )
    )
    await db.flush()
    await db.execute(
        update(Message)
        .where(Message.conversation_id == conv.id)
        .values(created_at=datetime.now(UTC) - timedelta(hours=hours_ago))
    )
    if connected:
        db.add(
            WhatsAppAccount(
                business_id=business.id,
                phone_number_id=f"9{uuid.uuid4().int % 10**9}",
                waba_id="70000001",
                display_phone="+20 100",
                access_token_encrypted="x",
            )
        )
    await db.flush()
    return {"headers": headers, "business": business, "customer": customer, "conv": conv}


async def test_inbox_takeover_reply_release(
    client: AsyncClient, db_session: AsyncSession, sender: FakeSender
) -> None:
    w = await _world(client, db_session)
    h, conv_id = w["headers"], str(w["conv"].id)

    convs = (await client.get("/conversations", headers=h)).json()
    assert convs[0]["last_message"] == "عايزة أكلم حد"
    assert convs[0]["customer"]["phone"] == "201055556666"

    blocked = await client.post(
        f"/conversations/{conv_id}/messages", json={"text": "أهلاً"}, headers=h
    )
    assert blocked.status_code == 409

    assert (await client.post(f"/conversations/{conv_id}/takeover", headers=h)).json() == {
        "status": "human"
    }
    assert (await client.get("/conversations/summary", headers=h)).json() == {"needs_human": 1}

    sent = await client.post(
        f"/conversations/{conv_id}/messages", json={"text": "أهلاً يا منى، معاكي أحمد"}, headers=h
    )
    assert sent.status_code == 200, sent.text
    assert sent.json()["delivery"] == "sent"
    assert sender.sent == [("201055556666", "أهلاً يا منى، معاكي أحمد")]

    thread = (await client.get(f"/conversations/{conv_id}/messages", headers=h)).json()
    assert [m["sender"] for m in thread] == ["customer", "agent"]

    assert (await client.post(f"/conversations/{conv_id}/release", headers=h)).json() == {
        "status": "bot"
    }


async def test_reply_outside_24h_window_is_not_sent(
    client: AsyncClient, db_session: AsyncSession, sender: FakeSender
) -> None:
    w = await _world(client, db_session, hours_ago=30)
    h, conv_id = w["headers"], str(w["conv"].id)
    await client.post(f"/conversations/{conv_id}/takeover", headers=h)
    r = await client.post(f"/conversations/{conv_id}/messages", json={"text": "إزيك؟"}, headers=h)
    assert r.json()["delivery"] == "outside_window"
    assert sender.sent == []


async def test_order_status_notifies_customer(
    client: AsyncClient, db_session: AsyncSession, sender: FakeSender
) -> None:
    w = await _world(client, db_session)
    order = Order(
        business_id=w["business"].id,
        customer_id=w["customer"].id,
        items=[{"name": "كشري كبير", "qty": 2, "unit_price": "45.00"}],
        total=Decimal("90"),
    )
    db_session.add(order)
    await db_session.flush()
    h = w["headers"]

    listed = (await client.get("/orders", headers=h)).json()
    assert listed[0]["status"] == "new" and listed[0]["customer"]["name"] == "منى"

    r = await client.patch(f"/orders/{order.id}", json={"status": "confirmed"}, headers=h)
    assert r.json() == {"delivery": "sent"}
    assert str(order.id)[:8] in sender.sent[0][1]
    note = await db_session.scalar(
        select(Message).where(
            Message.type == "notification", Message.business_id == w["business"].id
        )
    )
    assert note is not None and note.sender is MessageSender.bot

    quiet = await client.patch(
        f"/orders/{order.id}", json={"status": "preparing", "notify": False}, headers=h
    )
    assert quiet.json() == {"delivery": None}
    assert len(sender.sent) == 1


async def test_booking_status_and_closed_bookings(
    client: AsyncClient, db_session: AsyncSession, sender: FakeSender
) -> None:
    w = await _world(client, db_session, connected=False)
    booking = Booking(
        business_id=w["business"].id,
        customer_id=w["customer"].id,
        service="كشف",
        starts_at=datetime(2030, 1, 7, 15, 0, tzinfo=UTC),
    )
    db_session.add(booking)
    await db_session.flush()
    h = w["headers"]

    assert (await client.get("/bookings", headers=h)).json()[0]["service"] == "كشف"
    r = await client.patch(f"/bookings/{booking.id}", json={"status": "cancelled"}, headers=h)
    assert r.json() == {"delivery": "not_connected"}  # stored in the chat, no WhatsApp number yet
    again = await client.patch(f"/bookings/{booking.id}", json={"status": "done"}, headers=h)
    assert again.status_code == 409


async def test_inbox_is_tenant_isolated(client: AsyncClient, db_session: AsyncSession) -> None:
    w = await _world(client, db_session)
    other = auth_headers(uuid.uuid4())
    await client.post("/businesses", json=BUSINESS, headers=other)
    conv_id = str(w["conv"].id)
    assert (
        await client.get(f"/conversations/{conv_id}/messages", headers=other)
    ).status_code == 404
    assert (
        await client.post(f"/conversations/{conv_id}/takeover", headers=other)
    ).status_code == 404
    assert (await client.get("/conversations", headers=other)).json() == []
