from contextlib import asynccontextmanager
from unittest.mock import AsyncMock

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.infrastructure.database.models import User
from src.infrastructure.database.session import get_session
from src.modules.user.repository import UserRepository

AUTH = "/api/v1/auth"


async def test_health(anonymous: AsyncClient, monkeypatch):
    assert (await anonymous.get("/health/ready")).status_code == 200
    monkeypatch.setattr(AsyncSession, "execute", AsyncMock(side_effect=OSError("offline")))
    assert (await anonymous.get("/health/ready")).status_code == 503
    assert (await anonymous.get("/health")).status_code == 200


async def test_rollback(anonymous, connection):
    with pytest.raises(RuntimeError):
        async with asynccontextmanager(get_session)() as db:
            await UserRepository(db).save(User(name="Rollback", email="rollback@example.com"))
            assert await db.scalar(text("SELECT count(*) FROM users")) == 1
            raise RuntimeError("second operation failed")
    assert await connection.scalar(text("SELECT count(*) FROM users")) == 0


async def test_rate_limit(anonymous, monkeypatch):
    monkeypatch.setattr("src.core.rate_limit.monotonic", lambda: 90)
    monkeypatch.setattr(settings, "auth_limit_per_minute", 1)
    monkeypatch.setattr(settings, "rate_limit_per_minute", 3)
    url = f"{AUTH}/refresh"
    data = {"refresh_token": "bad"}
    assert (await anonymous.post(url, json=data)).status_code == 401
    rejected = await anonymous.post(url, json=data)
    assert rejected.status_code == 429
    assert rejected.headers["Retry-After"] == "30"
    assert (await anonymous.get(f"{AUTH}/me")).status_code == 401
    assert (await anonymous.get(f"{AUTH}/me")).status_code == 429
    assert (await anonymous.get("/health")).status_code == 200
    monkeypatch.setattr("src.core.rate_limit.monotonic", lambda: 120)
    assert (await anonymous.get(f"{AUTH}/me")).status_code == 401


async def test_refresh_rotation_and_logout(client):
    async def login():
        res = await client.post(
            f"{AUTH}/login",
            data={"username": "admin@gdgoc-dut.dev", "password": "admin-test-password"},
        )
        return res.json()

    original = await login()
    url = f"{AUTH}/refresh"
    payload = {"refresh_token": original["refresh_token"]}
    assert (
        await client.get(
            f"{AUTH}/me", headers={"Authorization": "Bearer " + payload["refresh_token"]}
        )
    ).status_code == 401
    assert (
        await client.post(url, json={"refresh_token": original["access_token"]})
    ).status_code == 401
    result = await client.post(url, json=payload)
    assert result.status_code == 200
    pair = result.json()
    assert pair["access_token"] != original["access_token"]
    assert pair["refresh_token"] != original["refresh_token"]
    assert (
        await client.get(f"{AUTH}/me", headers={"Authorization": "Bearer " + pair["access_token"]})
    ).status_code == 200
    assert (await client.post(url, json=payload)).status_code == 401
    assert (
        await client.post(url, json={"refresh_token": pair["refresh_token"]})
    ).status_code == 401
    other = {"refresh_token": (await login())["refresh_token"]}
    assert (await client.post(f"{AUTH}/logout", json=other)).status_code == 204
    assert (await client.post(url, json=other)).status_code == 401
