import uuid

from httpx import AsyncClient

from tests.conftest import make_token


async def test_missing_token_is_401(client: AsyncClient) -> None:
    response = await client.get("/businesses/me")
    assert response.status_code == 401


async def test_garbage_token_is_401(client: AsyncClient) -> None:
    response = await client.get("/businesses/me", headers={"Authorization": "Bearer nope"})
    assert response.status_code == 401


async def test_expired_token_is_401(client: AsyncClient) -> None:
    token = make_token(uuid.uuid4(), exp=1)
    response = await client.get("/businesses/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


async def test_wrong_audience_is_401(client: AsyncClient) -> None:
    token = make_token(uuid.uuid4(), aud="someone-else")
    response = await client.get("/businesses/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


async def test_anon_role_is_401(client: AsyncClient) -> None:
    token = make_token(uuid.uuid4(), role="anon")
    response = await client.get("/businesses/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401
