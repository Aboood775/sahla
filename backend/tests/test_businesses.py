from collections.abc import Callable

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import JWTVerifier
from tests.conftest import BUSINESS

NewUser = Callable[[], dict[str, str]]


async def test_me_before_onboarding_is_404(db_client: AsyncClient, new_user: NewUser) -> None:
    response = await db_client.get("/businesses/me", headers=new_user())
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "business_not_found"


async def test_onboarding_flow(db_client: AsyncClient, new_user: NewUser) -> None:
    headers = new_user()
    payload = {
        **BUSINESS,
        "hours": {"sat": [{"open": "09:00", "close": "23:00"}]},
        "handoff_keywords": ["موظف", "human"],
    }
    created = await db_client.post("/businesses", json=payload, headers=headers)
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["name"] == "مطعم أبو علي"
    assert body["timezone"] == "Africa/Cairo"
    assert body["hours"]["sat"][0]["close"] == "23:00:00"

    again = await db_client.post("/businesses", json=payload, headers=headers)
    assert again.status_code == 409

    me = await db_client.get("/businesses/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["id"] == body["id"]

    patched = await db_client.patch(
        "/businesses/me", json={"dialect": "sa", "tone": "formal"}, headers=headers
    )
    assert patched.status_code == 200
    assert patched.json()["dialect"] == "sa"
    assert patched.json()["name"] == "مطعم أبو علي"


async def test_invalid_hours_rejected(db_client: AsyncClient, new_user: NewUser) -> None:
    payload = {**BUSINESS, "hours": {"mon": [{"open": "18:00", "close": "09:00"}]}}
    response = await db_client.post("/businesses", json=payload, headers=new_user())
    assert response.status_code == 422


async def test_invalid_type_rejected(db_client: AsyncClient, new_user: NewUser) -> None:
    response = await db_client.post(
        "/businesses", json={**BUSINESS, "type": "spaceship"}, headers=new_user()
    )
    assert response.status_code == 422


async def test_patch_cannot_null_required(db_client: AsyncClient, new_user: NewUser) -> None:
    headers = new_user()
    await db_client.post("/businesses", json=BUSINESS, headers=headers)
    response = await db_client.patch("/businesses/me", json={"name": None}, headers=headers)
    assert response.status_code == 422


async def test_demo_business(test_verifier: JWTVerifier, db_session: AsyncSession) -> None:
    import uuid as _uuid
    from collections.abc import AsyncIterator

    from httpx import ASGITransport
    from httpx import AsyncClient as _Client

    from app.api.businesses import get_seed_sessionmaker
    from app.core.db import get_session
    from app.core.security import get_jwt_verifier
    from app.llm.embeddings import FakeEmbeddings, get_embeddings
    from app.main import create_app
    from app.rag.storage import get_storage
    from tests.conftest import auth_headers
    from tests.rag_helpers import MemoryStorage, SameSession

    app = create_app()

    async def _session() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides.update(
        {
            get_jwt_verifier: lambda: test_verifier,
            get_session: _session,
            get_seed_sessionmaker: lambda: SameSession(db_session),
            get_storage: lambda: MemoryStorage(),
            get_embeddings: lambda: FakeEmbeddings(),
        }
    )
    headers = auth_headers(_uuid.uuid4())
    async with _Client(transport=ASGITransport(app=app), base_url="http://test") as c:
        r = await c.post("/businesses/demo", json={"kind": "clinic"}, headers=headers)
        assert r.status_code == 201, r.text
        assert r.json()["name"] == "عيادة د. سارة لطب الأسنان"
        items = (await c.get("/catalog/items", headers=headers)).json()
        assert len(items) == 7
        docs = (await c.get("/knowledge/documents", headers=headers)).json()
        assert docs[0]["status"] == "ready"
        again = await c.post("/businesses/demo", json={"kind": "restaurant"}, headers=headers)
        assert again.status_code == 409
