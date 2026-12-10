from collections.abc import AsyncIterator, Callable

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.security import JWTVerifier, get_jwt_verifier
from app.llm.chat import get_chat
from app.llm.embeddings import FakeEmbeddings, get_embeddings
from app.main import create_app
from tests.agent_helpers import ScriptedChat, call, say
from tests.conftest import BUSINESS

NewUser = Callable[[], dict[str, str]]


@pytest.fixture
def chat() -> ScriptedChat:
    return ScriptedChat()


@pytest.fixture
async def pg_client(
    test_verifier: JWTVerifier, db_session: AsyncSession, chat: ScriptedChat
) -> AsyncIterator[AsyncClient]:
    app = create_app()

    async def _session() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides.update(
        {
            get_jwt_verifier: lambda: test_verifier,
            get_session: _session,
            get_chat: lambda: chat,
            get_embeddings: lambda: FakeEmbeddings(),
        }
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def test_playground_chat_state_and_reset(
    pg_client: AsyncClient, chat: ScriptedChat, new_user: NewUser
) -> None:
    headers = new_user()
    await pg_client.post(
        "/businesses", json={**BUSINESS, "handoff_keywords": ["موظف"]}, headers=headers
    )

    chat.steps += [call("list_catalog", {}), say("المنيو لسه فاضي، تحب أحوّلك لموظف؟")]
    r = await pg_client.post("/playground/chat", json={"message": "عندكم إيه؟"}, headers=headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["reply"] == "المنيو لسه فاضي، تحب أحوّلك لموظف؟"
    assert body["tools"][0]["name"] == "list_catalog"
    assert body["tools"][0]["result"]["items"] == []
    assert body["status"] == "bot"

    state = (await pg_client.get("/playground/state", headers=headers)).json()
    assert [m["sender"] for m in state["messages"]] == ["customer", "bot"]

    r = await pg_client.post("/playground/chat", json={"message": "عايز موظف"}, headers=headers)
    assert r.json()["status"] == "human"

    assert (await pg_client.post("/playground/reset", headers=headers)).status_code == 204
    state = (await pg_client.get("/playground/state", headers=headers)).json()
    assert state == {"conversation_id": None, "status": None, "messages": []}


async def test_playground_requires_business(pg_client: AsyncClient, new_user: NewUser) -> None:
    r = await pg_client.post("/playground/chat", json={"message": "hi"}, headers=new_user())
    assert r.status_code == 404
