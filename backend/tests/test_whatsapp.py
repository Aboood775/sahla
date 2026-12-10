import hashlib
import hmac
import json
import uuid
from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime, timedelta
from typing import Any, ClassVar

import httpx
import pytest
from cryptography.fernet import Fernet
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.whatsapp import get_whatsapp_client_factory
from app.config import get_settings
from app.core import crypto
from app.core.db import get_session
from app.core.ratelimit import NoLimit
from app.core.security import JWTVerifier, get_jwt_verifier
from app.llm.embeddings import FakeEmbeddings
from app.main import create_app
from app.models import Message, MessageSender, WhatsAppAccount
from app.whatsapp.client import WhatsAppClient
from app.whatsapp.inbound import Inbound, parse_webhook, verify_signature
from app.whatsapp.processing import Deps, process_inbound
from app.whatsapp.window import within_window
from app.workers.queue import get_queue
from tests.agent_helpers import ScriptedChat, call, say, seeded_context
from tests.conftest import BUSINESS, auth_headers
from tests.rag_helpers import RecordingQueue, SameSession

SECRET = "test-app-secret"
VERIFY = "verify-me"
PHONE_ID = "1234567890"


@pytest.fixture(autouse=True)
def whatsapp_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("WHATSAPP_APP_SECRET", SECRET)
    monkeypatch.setenv("WHATSAPP_VERIFY_TOKEN", VERIFY)
    monkeypatch.setenv("FERNET_KEY", Fernet.generate_key().decode())
    get_settings.cache_clear()
    crypto._fernet.cache_clear()
    yield
    get_settings.cache_clear()
    crypto._fernet.cache_clear()


def _payload(*messages: dict[str, Any], phone_id: str = PHONE_ID) -> dict[str, Any]:
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "metadata": {"phone_number_id": phone_id},
                            "contacts": [{"wa_id": "201011112222", "profile": {"name": "أحمد"}}],
                            "messages": list(messages),
                        },
                    }
                ]
            }
        ],
    }


def _text(body: str, mid: str = "wamid.1") -> dict[str, Any]:
    return {
        "from": "201011112222",
        "id": mid,
        "timestamp": "1700000000",
        "type": "text",
        "text": {"body": body},
    }


def _sign(body: bytes) -> str:
    return "sha256=" + hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()


# --- parsing & signatures -------------------------------------------------------------


def test_parse_webhook_variants() -> None:
    button = {
        "from": "201011112222",
        "id": "wamid.2",
        "type": "interactive",
        "interactive": {
            "type": "button_reply",
            "button_reply": {"id": "confirm", "title": "تأكيد ✅"},
        },
    }
    audio = {"from": "201011112222", "id": "wamid.3", "type": "audio", "audio": {"id": "media"}}
    parsed = parse_webhook(_payload(_text("أهلاً"), button, audio))
    assert [(m.type, m.text) for m in parsed] == [
        ("text", "أهلاً"),
        ("interactive", "تأكيد ✅"),
        ("audio", None),
    ]
    assert parsed[0].profile_name == "أحمد"
    statuses_only = {
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "metadata": {"phone_number_id": PHONE_ID},
                            "statuses": [{"id": "x"}],
                        }
                    }
                ]
            }
        ]
    }
    assert parse_webhook(statuses_only) == []


def test_signature() -> None:
    body = b'{"a":1}'
    assert verify_signature(body, _sign(body), SECRET)
    assert not verify_signature(body, _sign(b"tampered"), SECRET)
    assert not verify_signature(body, None, SECRET)
    assert not verify_signature(body, _sign(body), "")


def test_24h_window() -> None:
    now = datetime(2030, 1, 5, 12, tzinfo=UTC)
    assert within_window(now - timedelta(hours=23), now)
    assert not within_window(now - timedelta(hours=25), now)
    assert not within_window(None, now)


# --- webhook routes ---------------------------------------------------------------------


@pytest.fixture
async def hook_client() -> AsyncIterator[tuple[AsyncClient, RecordingQueue]]:
    queue = RecordingQueue()
    app = create_app()
    app.dependency_overrides[get_queue] = lambda: queue
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c, queue


async def test_verification_handshake(hook_client: tuple[AsyncClient, RecordingQueue]) -> None:
    client, _ = hook_client
    ok = await client.get(
        "/webhooks/whatsapp",
        params={"hub.mode": "subscribe", "hub.verify_token": VERIFY, "hub.challenge": "42"},
    )
    assert ok.status_code == 200 and ok.text == "42"
    bad = await client.get(
        "/webhooks/whatsapp",
        params={"hub.mode": "subscribe", "hub.verify_token": "nope", "hub.challenge": "42"},
    )
    assert bad.status_code == 403


async def test_webhook_requires_signature_and_enqueues(
    hook_client: tuple[AsyncClient, RecordingQueue],
) -> None:
    client, queue = hook_client
    body = json.dumps(_payload(_text("بكام الكشري؟"), _text("وفي توصيل؟", "wamid.9"))).encode()
    unsigned = await client.post("/webhooks/whatsapp", content=body)
    assert unsigned.status_code == 401
    assert queue.jobs == []

    signed = await client.post(
        "/webhooks/whatsapp", content=body, headers={"X-Hub-Signature-256": _sign(body)}
    )
    assert signed.status_code == 200
    assert signed.json() == {"received": 2}
    assert [fn for fn, _ in queue.jobs] == ["process_whatsapp_message"] * 2
    assert queue.jobs[0][1][0]["text"] == "بكام الكشري؟"


# --- processing -------------------------------------------------------------------------


class FakeSender:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str, Any]] = []
        self.read: list[str] = []

    async def send_text(self, to: str, text: str) -> str:
        self.sent.append(("text", to, text))
        return f"wamid.out{len(self.sent)}"

    async def send_buttons(self, to: str, text: str, buttons: list[tuple[str, str]]) -> str:
        self.sent.append(("buttons", to, buttons))
        return f"wamid.out{len(self.sent)}"

    async def send_template(
        self, to: str, name: str, language: str, params: list[str] | None = None
    ) -> str:
        self.sent.append(("template", to, name))
        return "wamid.tpl"

    async def mark_read(self, message_id: str, typing: bool = True) -> None:
        self.read.append(message_id)


class Deny:
    async def allow(self, key: str) -> bool:
        return False


async def _setup(db_session: AsyncSession) -> Any:
    ctx = await seeded_context(db_session, "restaurant")
    db_session.add(
        WhatsAppAccount(
            business_id=ctx.business.id,
            phone_number_id=PHONE_ID,
            waba_id="999",
            display_phone="+20 100 000 0000",
            access_token_encrypted=crypto.encrypt("EAAG-test-token"),
            verified=True,
        )
    )
    await db_session.flush()
    return ctx


def _deps(
    db_session: AsyncSession, chat: ScriptedChat, sender: FakeSender, limiter: Any = None
) -> Deps:
    return Deps(
        sessionmaker=SameSession(db_session),  # type: ignore[arg-type]
        chat=chat,
        embeddings=FakeEmbeddings(),
        settings=get_settings(),
        sender_factory=lambda account: sender,
        limiter=limiter or NoLimit(),
    )


def _inbound(text: str | None, mid: str = "wamid.in1", kind: str = "text") -> Inbound:
    return Inbound(
        phone_number_id=PHONE_ID,
        wa_id="201011112222",
        message_id=mid,
        type=kind,
        text=text,
        profile_name="أحمد",
    )


async def test_process_replies_and_dedupes(db_session: AsyncSession) -> None:
    ctx = await _setup(db_session)
    sender = FakeSender()
    chat = ScriptedChat(say("أهلاً بيك! تحب تطلب إيه؟"))
    assert (
        await process_inbound(_inbound("السلام عليكم"), _deps(db_session, chat, sender))
        == "replied"
    )
    assert sender.sent == [("text", "201011112222", "أهلاً بيك! تحب تطلب إيه؟")]
    assert sender.read == ["wamid.in1"]

    rows = list(
        await db_session.scalars(
            select(Message)
            .where(Message.business_id == ctx.business.id)
            .order_by(Message.created_at)
        )
    )
    assert [(r.sender, r.wa_message_id) for r in rows] == [
        (MessageSender.customer, "wamid.in1"),
        (MessageSender.bot, "wamid.out1"),
    ]

    # Meta retry of the same message: ignored, no LLM call.
    again = ScriptedChat()
    assert (
        await process_inbound(_inbound("السلام عليكم"), _deps(db_session, again, sender))
        == "duplicate"
    )
    assert again.requests == []


async def test_unknown_number_is_ignored(db_session: AsyncSession) -> None:
    await _setup(db_session)
    msg = _inbound("hi").model_copy(update={"phone_number_id": "000"})
    assert (
        await process_inbound(msg, _deps(db_session, ScriptedChat(), FakeSender()))
        == "unknown_number"
    )


async def test_human_mode_stores_without_reply(db_session: AsyncSession) -> None:
    await _setup(db_session)
    sender = FakeSender()
    await process_inbound(
        _inbound("عايز اكلم المدير", "wamid.a"), _deps(db_session, ScriptedChat(), sender)
    )
    assert sender.sent[0][0] == "text"  # handoff acknowledgement
    sender.sent.clear()
    result = await process_inbound(
        _inbound("في حد؟", "wamid.b"), _deps(db_session, ScriptedChat(), sender)
    )
    assert result == "stored_human_mode"
    assert sender.sent == []


async def test_confirmation_uses_buttons(db_session: AsyncSession) -> None:
    ctx = await _setup(db_session)
    from app.agent.tools import run_tool

    item_id = (await run_tool(ctx, "list_catalog", {"query": "شاي"}))["items"][0]["item_id"]
    chat = ScriptedChat(
        call(
            "create_order", {"items": [{"item_id": item_id, "qty": 2}], "customer_confirmed": False}
        ),
        say("2 شاي بـ 20 جنيه. أأكد الطلب؟"),
    )
    sender = FakeSender()
    assert (
        await process_inbound(_inbound("عايز 2 شاي"), _deps(db_session, chat, sender)) == "replied"
    )
    kind, _, buttons = sender.sent[0]
    assert kind == "buttons"
    assert [b[0] for b in buttons] == ["confirm", "change"]


async def test_voice_note_gets_text_only_reply(db_session: AsyncSession) -> None:
    await _setup(db_session)
    sender = FakeSender()
    chat = ScriptedChat()
    assert (
        await process_inbound(_inbound(None, kind="audio"), _deps(db_session, chat, sender))
        == "unsupported"
    )
    assert "الرسايل المكتوبة" in sender.sent[0][2]
    assert chat.requests == []


async def test_rate_limited_customer_skips_llm(db_session: AsyncSession) -> None:
    await _setup(db_session)
    chat, sender = ScriptedChat(), FakeSender()
    assert (
        await process_inbound(_inbound("spam"), _deps(db_session, chat, sender, Deny()))
        == "rate_limited"
    )
    assert chat.requests == [] and sender.sent == []


# --- client payloads --------------------------------------------------------------------


async def test_client_payloads() -> None:
    seen: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        assert request.headers["Authorization"] == "Bearer tok"
        return httpx.Response(200, json={"messages": [{"id": "wamid.X"}]})

    client = WhatsAppClient(
        PHONE_ID, "tok", "https://graph.test/v24.0", transport=httpx.MockTransport(handler)
    )
    assert (
        await client.send_buttons(
            "2010",
            "تأكيد؟",
            [("confirm", "تأكيد الطلب حالاً من فضلك ✅"), ("a", "1"), ("b", "2"), ("c", "3")],
        )
        == "wamid.X"
    )
    buttons = seen[0]["interactive"]["action"]["buttons"]
    assert len(buttons) == 3 and len(buttons[0]["reply"]["title"]) <= 20
    await client.mark_read("wamid.Y")
    assert seen[1] == {
        "messaging_product": "whatsapp",
        "status": "read",
        "message_id": "wamid.Y",
        "typing_indicator": {"type": "text"},
    }


# --- connection API ---------------------------------------------------------------------


class FakeInfoClient:
    subscribed: ClassVar[list[str]] = []

    def __init__(self, ok: bool) -> None:
        self.ok = ok

    async def subscribe_app(self, waba_id: str) -> None:
        FakeInfoClient.subscribed.append(waba_id)

    async def phone_info(self) -> dict[str, Any]:
        from app.whatsapp.client import WhatsAppError

        if not self.ok:
            raise WhatsAppError(401, "bad token")
        return {"display_phone_number": "+20 100", "verified_name": "مطعم أبو علي"}


async def test_connect_whatsapp_account(
    test_verifier: JWTVerifier, db_session: AsyncSession
) -> None:
    app = create_app()

    async def _session() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides.update(
        {
            get_jwt_verifier: lambda: test_verifier,
            get_session: _session,
            get_whatsapp_client_factory: lambda: (
                lambda phone, token: FakeInfoClient(token == "EAAG-good-token-123456")
            ),
        }
    )
    headers = auth_headers(uuid.uuid4())
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        await c.post("/businesses", json=BUSINESS, headers=headers)
        assert (await c.get("/whatsapp/account", headers=headers)).json()["connected"] is False

        body = {
            "phone_number_id": "5550001",
            "waba_id": "7770001",
            "display_phone": "+20 100 000 0000",
            "access_token": "EAAG-good-token-123456",
        }
        r = await c.put("/whatsapp/account", json=body, headers=headers)
        assert r.status_code == 200, r.text
        assert r.json()["verified"] is True and r.json()["verified_name"] == "مطعم أبو علي"
        # Connecting also subscribes our app to the account's webhooks.
        assert FakeInfoClient.subscribed[-1] == "7770001"
        stored = await db_session.scalar(
            select(WhatsAppAccount).where(WhatsAppAccount.phone_number_id == "5550001")
        )
        assert stored is not None and "EAAG" not in stored.access_token_encrypted
        assert crypto.decrypt(stored.access_token_encrypted) == "EAAG-good-token-123456"

        bad = await c.put(
            "/whatsapp/account",
            json={**body, "access_token": "EAAG-bad-token-0000000"},
            headers=headers,
        )
        assert bad.json()["verified"] is False

        assert (await c.delete("/whatsapp/account", headers=headers)).status_code == 204
        assert (await c.get("/whatsapp/account", headers=headers)).json()["connected"] is False
