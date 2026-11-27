"""Tests for authentication and user profile endpoints."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_register_success(client: AsyncClient):
    payload = {
        "email": "traveler@example.com",
        "password": "Password123!",
        "full_name": "Jane Traveler",
        "phone": "+91 91234 56789",
    }
    resp = await client.post("/api/auth/register", json=payload)
    assert resp.status_code == 201
    data = resp.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == "traveler@example.com"
    assert data["user"]["full_name"] == "Jane Traveler"


@pytest.mark.asyncio
async def test_register_duplicate_email(client: AsyncClient):
    payload = {
        "email": "duplicate@example.com",
        "password": "Password123!",
        "full_name": "First User",
    }
    resp1 = await client.post("/api/auth/register", json=payload)
    assert resp1.status_code == 201

    resp2 = await client.post("/api/auth/register", json=payload)
    assert resp2.status_code == 400
    assert "already exists" in resp2.json()["detail"].lower()


@pytest.mark.asyncio
async def test_register_validation_error(client: AsyncClient):
    # Password too short (< 8 chars)
    payload = {
        "email": "short@example.com",
        "password": "short",
        "full_name": "Short Password",
    }
    resp = await client.post("/api/auth/register", json=payload)
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_login_success(client: AsyncClient):
    # Register first
    await client.post(
        "/api/auth/register",
        json={
            "email": "login_test@example.com",
            "password": "SecretPassword123",
            "full_name": "Login Tester",
        },
    )

    # Login
    resp = await client.post(
        "/api/auth/login",
        json={"email": "login_test@example.com", "password": "SecretPassword123"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert data["user"]["email"] == "login_test@example.com"


@pytest.mark.asyncio
async def test_login_bad_credentials(client: AsyncClient):
    resp = await client.post(
        "/api/auth/login",
        json={"email": "nonexistent@example.com", "password": "wrongpassword"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_get_current_user_profile(client: AsyncClient):
    # Register & get token
    reg_resp = await client.post(
        "/api/auth/register",
        json={
            "email": "profile_test@example.com",
            "password": "Password123!",
            "full_name": "Profile User",
            "phone": "+91 99999 88888",
        },
    )
    token = reg_resp.json()["access_token"]

    # Request /me with token
    resp = await client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["email"] == "profile_test@example.com"
    assert data["full_name"] == "Profile User"

    # Request /me without token -> 401
    unauth_resp = await client.get("/api/auth/me")
    assert unauth_resp.status_code == 401


@pytest.mark.asyncio
async def test_update_profile(client: AsyncClient):
    reg_resp = await client.post(
        "/api/auth/register",
        json={
            "email": "update_test@example.com",
            "password": "Password123!",
            "full_name": "Original Name",
        },
    )
    token = reg_resp.json()["access_token"]

    resp = await client.put(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
        json={"full_name": "Updated Name", "phone": "+91 11223 34455"},
    )
    assert resp.status_code == 200
    assert resp.json()["full_name"] == "Updated Name"
    assert resp.json()["phone"] == "+91 11223 34455"
