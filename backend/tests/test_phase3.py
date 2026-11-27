"""
Tests for Phase 3 features:
- Booking lifecycle (pending → confirmed → cancelled)
- Payment order creation, verification, and refund
- Idempotency key duplicate prevention
- Development notification logging
- Admin dashboard endpoints & role-based access control
- Driver simulator route generation
"""

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Notification
from app.models.payment import Payment
from app.models.user import User
from app.services.driver_simulator import generate_route_points, DEMO_DRIVERS


async def _register_user(client: AsyncClient, email: str) -> dict:
    resp = await client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "Password123!",
            "full_name": "Test User",
        },
    )
    return resp.json()


@pytest.mark.asyncio
async def test_idempotency_duplicate_prevention(client: AsyncClient):
    """Submitting the same idempotency key should return the existing booking, not create a duplicate."""
    user = await _register_user(client, "idem@example.com")
    headers = {"Authorization": f"Bearer {user['access_token']}"}

    payload = {
        "origin": "Delhi",
        "destination": "Agra",
        "travel_date": "2026-12-01",
        "passengers": 1,
        "transport_type": "cab",
        "operator_name": "Metro Cabs",
        "vehicle_class": "Sedan",
        "idempotency_key": "unique-idem-key-12345",
    }

    resp1 = await client.post("/api/bookings", json=payload, headers=headers)
    assert resp1.status_code == 201
    b1 = resp1.json()

    # Submit exact same request with same idempotency key
    resp2 = await client.post("/api/bookings", json=payload, headers=headers)
    assert resp2.status_code == 201
    b2 = resp2.json()

    assert b1["booking_ref"] == b2["booking_ref"]
    assert b1["id"] == b2["id"]


@pytest.mark.asyncio
async def test_payment_order_and_verify_lifecycle(client: AsyncClient, test_session: AsyncSession):
    """Test full payment lifecycle: create booking → pay order → verify → confirm."""
    user = await _register_user(client, "paylife@example.com")
    headers = {"Authorization": f"Bearer {user['access_token']}"}

    # 1. Create booking (starts as pending, unpaid)
    resp = await client.post(
        "/api/bookings",
        json={
            "origin": "Delhi",
            "destination": "Jaipur",
            "travel_date": "2026-12-05",
            "passengers": 1,
            "transport_type": "bus",
            "operator_name": "Shree Travels",
            "vehicle_class": "Volvo",
        },
        headers=headers,
    )
    assert resp.status_code == 201
    booking = resp.json()
    b_ref = booking["booking_ref"]
    assert booking["status"] == "pending"
    assert booking["payment_status"] == "unpaid"

    # 2. Create payment order
    pay_order_resp = await client.post(f"/api/bookings/{b_ref}/pay", headers=headers)
    assert pay_order_resp.status_code == 200
    pay_order = pay_order_resp.json()
    assert pay_order["status"] == "pending"
    assert pay_order["gateway"] == "test_gateway"
    assert pay_order["amount"] == booking["fare"]

    # 3. Verify payment (simulated test mode)
    verify_resp = await client.post(f"/api/bookings/{b_ref}/pay/verify", headers=headers)
    assert verify_resp.status_code == 200
    confirmed = verify_resp.json()
    assert confirmed["status"] == "confirmed"
    assert confirmed["payment_status"] == "paid"

    # 4. Check notifications were recorded in DB
    notifs = (await test_session.execute(
        select(Notification).where(Notification.user_id == user["user"]["id"])
    )).scalars().all()
    assert len(notifs) >= 1
    types = [n.notification_type for n in notifs]
    assert "booking_confirmed" in types or "payment_confirmed" in types


@pytest.mark.asyncio
async def test_refund_on_cancellation(client: AsyncClient):
    """Cancelling a paid booking should trigger an automated refund."""
    user = await _register_user(client, "refund@example.com")
    headers = {"Authorization": f"Bearer {user['access_token']}"}

    # Create & quick-confirm
    resp = await client.post(
        "/api/bookings",
        json={
            "origin": "Mumbai",
            "destination": "Pune",
            "travel_date": "2026-12-10",
            "passengers": 1,
            "transport_type": "cab",
            "operator_name": "CityGo Cabs",
            "vehicle_class": "Hatchback",
        },
        headers=headers,
    )
    b_ref = resp.json()["booking_ref"]
    await client.post(f"/api/bookings/{b_ref}/quick-confirm", headers=headers)

    # Cancel the confirmed/paid booking
    cancel_resp = await client.patch(
        f"/api/bookings/{b_ref}/cancel",
        headers=headers,
        json={"reason": "Trip postponed"},
    )
    assert cancel_resp.status_code == 200
    cancelled = cancel_resp.json()
    assert cancelled["status"] == "cancelled"
    assert cancelled["payment_status"] == "refunded"
    assert cancelled["cancellation_reason"] == "Trip postponed"


@pytest.mark.asyncio
async def test_admin_authorization_and_endpoints(client: AsyncClient, test_session: AsyncSession):
    """Admin endpoints require admin role; regular users get 403."""
    user = await _register_user(client, "regular@example.com")
    admin_data = await _register_user(client, "superadmin@example.com")

    # Elevate admin user in test session
    admin_user = (await test_session.execute(
        select(User).where(User.email == "superadmin@example.com")
    )).scalar_one()
    admin_user.role = "admin"
    await test_session.flush()

    user_headers = {"Authorization": f"Bearer {user['access_token']}"}
    admin_headers = {"Authorization": f"Bearer {admin_data['access_token']}"}

    # 1. Regular user gets 403 Forbidden
    resp = await client.get("/api/admin/stats", headers=user_headers)
    assert resp.status_code == 403

    # 2. Admin gets 200 OK with statistics
    resp = await client.get("/api/admin/stats", headers=admin_headers)
    assert resp.status_code == 200
    stats = resp.json()
    assert "total_users" in stats
    assert "total_bookings" in stats
    assert "total_revenue" in stats

    # 3. Admin list bookings
    resp = await client.get("/api/admin/bookings", headers=admin_headers)
    assert resp.status_code == 200
    assert "bookings" in resp.json()

    # 4. Admin create and delete operator
    op_resp = await client.post(
        "/api/admin/operators",
        headers=admin_headers,
        json={"name": "Test Express Fleet", "transport_type": "bus", "rating": "4.9"},
    )
    assert op_resp.status_code == 201
    op_id = op_resp.json()["id"]

    del_resp = await client.delete(f"/api/admin/operators/{op_id}", headers=admin_headers)
    assert del_resp.status_code == 200

    # 5. Admin notifications log
    notif_resp = await client.get("/api/admin/notifications", headers=admin_headers)
    assert notif_resp.status_code == 200
    assert "notifications" in notif_resp.json()


def test_driver_simulator_points():
    """Verify driver simulator generates proper waypoints."""
    points = generate_route_points(28.6139, 77.2090, 26.9124, 75.7873, num_points=15)
    assert len(points) == 16  # num_points + 1 inclusive
    assert points[0]["progress"] == 0.0
    assert points[-1]["progress"] == 100.0
    assert points[0]["status"] == "en_route"
    assert points[-1]["status"] == "completed"
    assert len(DEMO_DRIVERS) > 0
