from collections.abc import Callable

from httpx import AsyncClient

from tests.conftest import BUSINESS

NewUser = Callable[[], dict[str, str]]
CLINIC = {**BUSINESS, "name": "عيادة د. سارة", "type": "clinic"}


async def test_slot_rules_crud(db_client: AsyncClient, new_user: NewUser) -> None:
    headers = new_user()
    assert (await db_client.post("/businesses", json=CLINIC, headers=headers)).status_code == 201

    created = await db_client.post(
        "/slots/rules",
        json={"weekday": 5, "start_time": "10:00", "end_time": "14:00", "slot_minutes": 20},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    rule = created.json()
    assert rule["capacity"] == 1

    await db_client.post(
        "/slots/rules",
        json={"weekday": 0, "start_time": "16:00", "end_time": "20:00"},
        headers=headers,
    )
    listed = (await db_client.get("/slots/rules", headers=headers)).json()
    assert [r["weekday"] for r in listed] == [0, 5]

    patched = await db_client.patch(
        f"/slots/rules/{rule['id']}", json={"capacity": 3}, headers=headers
    )
    assert patched.json()["capacity"] == 3

    bad_patch = await db_client.patch(
        f"/slots/rules/{rule['id']}", json={"end_time": "09:00"}, headers=headers
    )
    assert bad_patch.status_code == 422

    assert (
        await db_client.delete(f"/slots/rules/{rule['id']}", headers=headers)
    ).status_code == 204
    assert len((await db_client.get("/slots/rules", headers=headers)).json()) == 1


async def test_invalid_slot_rule_rejected(db_client: AsyncClient, new_user: NewUser) -> None:
    headers = new_user()
    await db_client.post("/businesses", json=CLINIC, headers=headers)
    for body in (
        {"weekday": 7, "start_time": "10:00", "end_time": "12:00"},
        {"weekday": 1, "start_time": "12:00", "end_time": "10:00"},
        {"weekday": 1, "start_time": "10:00", "end_time": "12:00", "slot_minutes": 1},
    ):
        response = await db_client.post("/slots/rules", json=body, headers=headers)
        assert response.status_code == 422, body
