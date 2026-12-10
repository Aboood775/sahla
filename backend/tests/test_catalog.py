from collections.abc import Callable

from httpx import AsyncClient

from tests.conftest import BUSINESS

NewUser = Callable[[], dict[str, str]]


async def _onboard(client: AsyncClient, headers: dict[str, str]) -> None:
    response = await client.post("/businesses", json=BUSINESS, headers=headers)
    assert response.status_code == 201, response.text


async def test_catalog_crud(db_client: AsyncClient, new_user: NewUser) -> None:
    headers = new_user()
    await _onboard(db_client, headers)

    created = await db_client.post(
        "/catalog/items",
        json={"name_ar": "كشري كبير", "price": "45.50", "category": "أطباق"},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    item = created.json()
    assert item["currency"] == "EGP"
    assert item["price"] == "45.50"

    await db_client.post(
        "/catalog/items",
        json={"name_ar": "شاي", "price": 10, "category": "مشروبات"},
        headers=headers,
    )
    listed = await db_client.get("/catalog/items", headers=headers)
    assert {i["name_ar"] for i in listed.json()} == {"كشري كبير", "شاي"}

    filtered = await db_client.get(
        "/catalog/items", params={"category": "مشروبات"}, headers=headers
    )
    assert [i["name_ar"] for i in filtered.json()] == ["شاي"]

    patched = await db_client.patch(
        f"/catalog/items/{item['id']}", json={"price": "50", "is_available": False}, headers=headers
    )
    assert patched.status_code == 200
    assert patched.json()["price"] == "50.00"

    available = await db_client.get(
        "/catalog/items", params={"available_only": True}, headers=headers
    )
    assert [i["name_ar"] for i in available.json()] == ["شاي"]

    deleted = await db_client.delete(f"/catalog/items/{item['id']}", headers=headers)
    assert deleted.status_code == 204
    gone = await db_client.get(f"/catalog/items/{item['id']}", headers=headers)
    assert gone.status_code == 404


async def test_negative_price_rejected(db_client: AsyncClient, new_user: NewUser) -> None:
    headers = new_user()
    await _onboard(db_client, headers)
    response = await db_client.post(
        "/catalog/items", json={"name_ar": "غلط", "price": -1}, headers=headers
    )
    assert response.status_code == 422


async def test_catalog_needs_business(db_client: AsyncClient, new_user: NewUser) -> None:
    response = await db_client.get("/catalog/items", headers=new_user())
    assert response.status_code == 404


async def test_tenants_are_isolated(db_client: AsyncClient, new_user: NewUser) -> None:
    owner, intruder = new_user(), new_user()
    await _onboard(db_client, owner)
    await _onboard(db_client, intruder)

    item = (
        await db_client.post(
            "/catalog/items", json={"name_ar": "سر المطعم", "price": 99}, headers=owner
        )
    ).json()
    url = f"/catalog/items/{item['id']}"

    assert (await db_client.get(url, headers=intruder)).status_code == 404
    assert (await db_client.patch(url, json={"price": 1}, headers=intruder)).status_code == 404
    assert (await db_client.delete(url, headers=intruder)).status_code == 404
    assert (await db_client.get("/catalog/items", headers=intruder)).json() == []

    still_there = await db_client.get(url, headers=owner)
    assert still_there.status_code == 200
    assert still_there.json()["price"] == "99.00"
