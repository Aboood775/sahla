import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.prompts import build_system_prompt
from app.api.analytics import cluster_questions
from app.core.db import get_session
from app.core.security import JWTVerifier, get_jwt_verifier
from app.llm.embeddings import FakeEmbeddings, get_embeddings
from app.main import create_app
from app.models import (
    Booking,
    Business,
    Conversation,
    ConversationStatus,
    Customer,
    Message,
    MessageDirection,
    MessageSender,
    Order,
    OrderStatus,
    UsageEvent,
)
from tests.conftest import BUSINESS, auth_headers


def test_cluster_questions_groups_similar_texts() -> None:
    a, b, c = [1.0, 0.0], [0.99, 0.141], [0.0, 1.0]
    clusters = cluster_questions(["بكام الكشري", "الكشري بكام", "فين المطعم"], [a, b, c], 0.9)
    assert [(x.example, x.count) for x in clusters] == [("بكام الكشري", 2), ("فين المطعم", 1)]


def test_closed_prompt_still_takes_orders() -> None:
    business = Business(
        owner_user_id=uuid.uuid4(),
        name="مطعم",
        type="restaurant",
        dialect="eg",
        tone="friendly",
        timezone="Africa/Cairo",
        hours={"sat": [{"open": "12:00:00", "close": "23:30:00"}]},
        handoff_keywords=[],
    )
    closed = build_system_prompt(
        business, datetime(2030, 1, 5, 9, 0, tzinfo=ZoneInfo("Africa/Cairo")), None
    )
    assert "closed now" in closed and "Still answer questions, and still take orders" in closed
    opened = build_system_prompt(
        business, datetime(2030, 1, 5, 13, 0, tzinfo=ZoneInfo("Africa/Cairo")), None
    )
    assert "Closed right now" not in opened


async def test_analytics_endpoint(test_verifier: JWTVerifier, db_session: AsyncSession) -> None:
    app = create_app()

    async def _session() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides.update(
        {
            get_jwt_verifier: lambda: test_verifier,
            get_session: _session,
            get_embeddings: lambda: FakeEmbeddings(),
        }
    )
    headers = auth_headers(uuid.uuid4())
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        business_id = uuid.UUID(
            (await client.post("/businesses", json=BUSINESS, headers=headers)).json()["id"]
        )

        async def chat(
            wa: str, texts: list[tuple[MessageSender, str]], status: ConversationStatus
        ) -> None:
            customer = Customer(id=uuid.uuid4(), business_id=business_id, wa_id=wa)
            conv = Conversation(
                id=uuid.uuid4(), business_id=business_id, customer_id=customer.id, status=status
            )
            db_session.add(customer)
            await db_session.flush()
            db_session.add(conv)
            await db_session.flush()
            for sender, text in texts:
                db_session.add(
                    Message(
                        business_id=business_id,
                        conversation_id=conv.id,
                        sender=sender,
                        content=text,
                        direction=MessageDirection.inbound
                        if sender is MessageSender.customer
                        else MessageDirection.outbound,
                    )
                )
            db_session.add(
                Order(
                    business_id=business_id,
                    customer_id=customer.id,
                    items=[],
                    total=Decimal("100"),
                    status=OrderStatus.cancelled if wa == "3" else OrderStatus.new,
                )
            )

        await chat(
            "1",
            [(MessageSender.customer, "بكام الكشري الكبير؟"), (MessageSender.bot, "45 جنيه")],
            ConversationStatus.bot,
        )
        await chat(
            "2",
            [(MessageSender.customer, "الكشري الكبير بكام؟"), (MessageSender.agent, "معاك أحمد")],
            ConversationStatus.bot,
        )
        await chat("3", [(MessageSender.customer, "عايز أكلم موظف حالاً")], ConversationStatus.human)
        await db_session.flush()
        db_session.add(
            UsageEvent(business_id=business_id, kind="llm", tokens_in=1_000_000, tokens_out=0)
        )
        customer = Customer(business_id=business_id, wa_id="4")
        db_session.add(customer)
        await db_session.flush()
        db_session.add(
            Booking(
                business_id=business_id,
                customer_id=customer.id,
                service="كشف",
                starts_at=datetime(2030, 1, 1, tzinfo=UTC),
            )
        )
        await db_session.flush()

        r = await client.get("/analytics", params={"days": 7}, headers=headers)
        assert r.status_code == 200, r.text
        data = r.json()
        assert len(data["messages_per_day"]) == 7
        assert data["messages_total"] == 5
        assert data["messages_per_day"][-1]["inbound"] == 3
        assert data["conversations"] == 3
        assert data["handed_off"] == 2  # human mode + staff reply
        assert data["resolution_rate"] == round(1 / 3, 4)
        assert data["orders"] == 3 and Decimal(data["revenue"]) == Decimal("200")
        assert data["bookings"]["booked"] == 1
        assert data["estimated_cost_usd"] == 0.3
        examples = [q["example"] for q in data["top_questions"]]
        assert "بكام الكشري الكبير؟" in examples or "الكشري الكبير بكام؟" in examples
