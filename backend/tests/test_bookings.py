"""Tests for booking creation, database persistence, and lifecycle."""

import pytest
from httpx import AsyncClient


async def _get_auth_token(client: AsyncClient, email: str = "booker@example.com") -> str:
    resp = await client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "Password123!",
            "full_name": "Booking Tester",
        },
    )
    return resp.json()["access_token"]


@pytest.mark.asyncio
async def test_create_booking_unauthenticated(client: AsyncClient):
    payload = {
        "origin": "Delhi",
        "destination": "Jaipur",
        "travel_date": "2026-11-20",
        "passengers": 1,
        "transport_type": "bus",
        "operator_name": "Shree Travels",
        "vehicle_class": "Volvo",
    }
    resp = await client.post("/api/bookings", json=payload)
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_create_booking_persists_in_database(client: AsyncClient):
    token = await _get_auth_token(client, "persist@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    payload = {
        "origin": "Delhi",
        "destination": "Jaipur",
        "travel_date": "2026-11-25",
        "passengers": 2,
        "transport_type": "bus",
        "operator_name": "National Express",
        "vehicle_class": "AC",
        "departure_time": "08:00",
        "arrival_time": "14:00",
        "duration_display": "6h 00m",
    }
    resp = await client.post("/api/bookings", json=payload, headers=headers)
    assert resp.status_code == 201
    booking = resp.json()

    assert booking["booking_ref"].startswith("ST-")
    assert booking["origin"] == "Delhi"
    assert booking["destination"] == "Jaipur"
    assert booking["status"] == "pending"
    assert booking["payment_status"] == "unpaid"
    assert booking["fare"] > 0
    assert booking["is_demo"] is True

    # Quick confirm with simulated payment
    confirm_resp = await client.post(f"/api/bookings/{booking['booking_ref']}/quick-confirm", headers=headers)
    assert confirm_resp.status_code == 200
    confirmed = confirm_resp.json()
    assert confirmed["status"] == "confirmed"
    assert confirmed["payment_status"] == "paid"

    # Verify booking is persisted in database by fetching user's booking history
    history_resp = await client.get("/api/bookings", headers=headers)
    assert history_resp.status_code == 200
    history = history_resp.json()
    assert history["total"] >= 1
    refs = [b["booking_ref"] for b in history["bookings"]]
    assert booking["booking_ref"] in refs


@pytest.mark.asyncio
async def test_get_and_cancel_booking(client: AsyncClient):
    token = await _get_auth_token(client, "canceller@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    create_resp = await client.post(
        "/api/bookings",
        headers=headers,
        json={
            "origin": "Mumbai",
            "destination": "Pune",
            "travel_date": "2026-11-28",
            "passengers": 1,
            "transport_type": "cab",
            "operator_name": "Metro Cabs",
            "vehicle_class": "Sedan",
        },
    )
    assert create_resp.status_code == 201
    b_ref = create_resp.json()["booking_ref"]

    # Fetch booking detail
    detail_resp = await client.get(f"/api/bookings/{b_ref}", headers=headers)
    assert detail_resp.status_code == 200
    assert detail_resp.json()["booking_ref"] == b_ref
    assert detail_resp.json()["status"] == "pending"

    # Cancel booking
    cancel_resp = await client.patch(
        f"/api/bookings/{b_ref}/cancel",
        headers=headers,
        json={"reason": "Change of plans"},
    )
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "cancelled"
    assert cancel_resp.json()["cancellation_reason"] == "Change of plans"

    # Cancelling again -> 400
    cancel_again = await client.patch(f"/api/bookings/{b_ref}/cancel", headers=headers)
    assert cancel_again.status_code == 400

