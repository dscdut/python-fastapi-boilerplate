from httpx import AsyncClient

USERS = "/api/v1/users"
USER = {"password": "member-password", "name": "An", "email": "an@example.com"}


async def test_user_crud(client: AsyncClient):
    result = await client.post(USERS, json={**USER, "name": "  An ", "email": "AN@example.com"})
    assert result.status_code == 201
    user = result.json()
    assert user == {"id": 2, "name": "An", "email": "an@example.com", "role": "member"}
    url = f"{USERS}/{user['id']}"
    assert (await client.get(url)).json() == user
    assert (await client.get(USERS + "?offset=1")).json() == [user]

    update = await client.patch(url, json={"name": "Bình"})
    assert update.json() == {**user, "name": "Bình"}
    assert (await client.get(url)).json() == update.json()

    deleted = await client.delete(url)
    assert deleted.status_code == 204
    assert deleted.content == b""
    assert (await client.get(url)).status_code == 404
    assert (await client.get(USERS + "?offset=1")).json() == []


async def test_email_conflict(client: AsyncClient):
    await client.post(USERS, json=USER)
    duplicate = await client.post(USERS, json={**USER, "email": "AN@example.com"})
    assert duplicate.status_code == 409
    second = (await client.post(USERS, json={**USER, "name": "B", "email": "b@example.com"})).json()
    url = f"{USERS}/{second['id']}"
    assert (await client.patch(url, json={"email": USER["email"]})).status_code == 409
    assert (await client.get(url)).json() == second
    assert (await client.get(f"{USERS}?offset=2&limit=1")).json() == [second]


async def test_invalid_inputs(client: AsyncClient):
    for invalid in [{"email": "bad"}, {"name": " "}, {"is_admin": True}]:
        assert (await client.post(USERS, json={**USER, **invalid})).status_code == 422
    for invalid in [{}, {"email": None}, {"name": None}, {"id": 2}]:
        assert (await client.patch(f"{USERS}/1", json=invalid)).status_code == 422
    assert (await client.get(f"{USERS}?limit=101")).status_code == 422


async def test_missing_user(client: AsyncClient):
    url = f"{USERS}/999"
    assert (await client.patch(url, json={"name": "An"})).status_code == 404
    assert (await client.delete(url)).status_code == 404
