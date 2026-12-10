from collections.abc import Callable

from httpx import AsyncClient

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
