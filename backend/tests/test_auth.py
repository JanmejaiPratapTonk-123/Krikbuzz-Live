import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_endpoint(client: AsyncClient):
    res = await client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_signup_always_creates_fan_and_ignores_role(client: AsyncClient):
    res = await client.post(
        "/api/auth/signup",
        json={
            "email": "FanUser@Example.COM ",
            "password": "StrongPassword123",
            "name": " Virat Fan ",
            "role": "admin",
        },
    )
    assert res.status_code == 201
    data = res.json()
    assert "token" in data
    assert data["user"]["email"] == "fanuser@example.com"
    assert data["user"]["name"] == "Virat Fan"
    assert data["user"]["role"] == "fan"


@pytest.mark.asyncio
async def test_duplicate_signup_rejected(client: AsyncClient):
    payload = {
        "email": "dup@example.com",
        "password": "Password123",
        "name": "First User",
    }
    r1 = await client.post("/api/auth/signup", json=payload)
    assert r1.status_code == 201

    r2 = await client.post("/api/auth/signup", json=payload)
    assert r2.status_code == 409


@pytest.mark.asyncio
async def test_login_success_and_invalid_password(client: AsyncClient):
    await client.post(
        "/api/auth/signup",
        json={
            "email": "rohit@example.com",
            "password": "HitmanPassword99",
            "name": "Rohit",
        },
    )

    bad = await client.post(
        "/api/auth/login",
        json={"email": "rohit@example.com", "password": "WrongPassword"},
    )
    assert bad.status_code == 401

    ok = await client.post(
        "/api/auth/login",
        json={"email": "rohit@example.com", "password": "HitmanPassword99"},
    )
    assert ok.status_code == 200
    body = ok.json()
    assert body["user"]["role"] == "fan"

    me = await client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {body['token']}"},
    )
    assert me.status_code == 200
    assert me.json()["email"] == "rohit@example.com"


@pytest.mark.asyncio
async def test_auth_me_requires_valid_bearer_token(client: AsyncClient):
    no_auth = await client.get("/api/auth/me")
    assert no_auth.status_code == 401

    bad_auth = await client.get(
        "/api/auth/me", headers={"Authorization": "Bearer not.a.jwt"}
    )
    assert bad_auth.status_code == 401
