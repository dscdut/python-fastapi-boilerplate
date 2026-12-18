from httpx import AsyncClient

AUTH = "/api/v1/auth"
USERS = "/api/v1/users"


async def test_member_permissions(anonymous: AsyncClient):
    data = {"name": "Member", "email": "member@example.com", "password": "member-password"}
    assert (await anonymous.get(USERS)).status_code == 401
    assert (
        await anonymous.post(f"{AUTH}/register", json={**data, "role": "admin"})
    ).status_code == 422
    member = await anonymous.post(f"{AUTH}/register", json=data)
    assert member.status_code == 201
    assert set(member.json()) == {"id", "name", "email", "role"}
    form = {"username": data["email"], "password": data["password"]}
    assert (
        await anonymous.post(f"{AUTH}/login", data={**form, "password": "wrong"})
    ).status_code == 401
    login = await anonymous.post(f"{AUTH}/login", data=form)
    anonymous.headers["Authorization"] = "Bearer " + login.json()["access_token"]
    assert (await anonymous.get(f"{AUTH}/me")).json()["role"] == "member"
    assert (await anonymous.get(USERS)).status_code == 403
    assert (await anonymous.delete(f"{USERS}/1")).status_code == 403
    anonymous.headers["Authorization"] = "Bearer invalid"
    assert (await anonymous.get(f"{AUTH}/me")).status_code == 401


async def test_admin(client: AsyncClient):
    me = (await client.get(f"{AUTH}/me")).json()
    assert me["role"] == "admin"
    assert (await client.delete(f"{USERS}/{me['id']}")).status_code == 403
    assert (await client.get(USERS)).status_code == 200
