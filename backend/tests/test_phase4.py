"""
SmartTransport Phase 4 — Unit and Integration Tests.

Validates:
1. Multimodal journey planning (direct + multi-leg itineraries).
2. Explicit infeasible connection handling & timetable validation.
3. Transparent recommendation engine (weights, multi-objective scoring).
4. Personalized recommendations vs documented rule-based baseline.
5. Provider adapter interfaces, sandbox health reports, and registry status.
6. Detailed admin analytics (booking volumes, route popularity, revenue, mode share).
7. Security headers and input validation.
8. User travel preference updates and persistence.
"""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.user import User
from app.models.booking import Booking
from app.models.payment import Payment
from app.core.security import hash_password, create_access_token
from app.services.multimodal import plan_multimodal_journeys
from app.services.recommendation import rank_and_score_itineraries
from app.services.providers.registry import provider_registry


# Helper to create admin user and token
async def create_admin(session: AsyncSession) -> tuple[User, str]:
    admin = User(
        email="phase4_admin@smarttransport.com",
        password_hash=hash_password("Admin@12345"),
        full_name="Phase4 Admin",
        phone="+91 99999 11111",
        role="admin",
        is_active=True,
    )
    session.add(admin)
    await session.flush()
    await session.refresh(admin)
    token = create_access_token({"sub": str(admin.id), "email": admin.email})
    return admin, token


# Helper to create regular user and token
async def create_user(session: AsyncSession, email: str = "traveler4@test.com") -> tuple[User, str]:
    user = User(
        email=email,
        password_hash=hash_password("Pass@12345"),
        full_name="Phase4 Traveler",
        phone="+91 98765 00000",
        role="user",
        is_active=True,
    )
    session.add(user)
    await session.flush()
    await session.refresh(user)
    token = create_access_token({"sub": str(user.id), "email": user.email})
    return user, token


@pytest.mark.asyncio
async def test_multimodal_journey_planning():
    """Verify journey planner produces direct options and multimodal combinations."""
    itineraries = await plan_multimodal_journeys(
        origin="Delhi",
        destination="Jaipur",
        travel_date="2026-11-20",
        passengers=1,
        max_transfers=2,
    )

    assert len(itineraries) >= 3
    # Check for direct options
    direct_opts = [i for i in itineraries if i.transfers_count == 0]
    assert len(direct_opts) >= 2  # Train, Bus, Cab

    # Check for multimodal combinations
    multimodal_opts = [i for i in itineraries if i.transfers_count >= 1]
    assert len(multimodal_opts) >= 1

    # Check legs of first multimodal option
    first_mm = multimodal_opts[0]
    assert len(first_mm.legs) >= 2
    assert first_mm.legs[0].leg_index == 1
    assert first_mm.legs[1].leg_index == 2
    assert first_mm.total_duration_min > 0
    assert first_mm.carbon_kg > 0.0


@pytest.mark.asyncio
async def test_multimodal_infeasible_connection_handling():
    """Verify that tight/impossible connections are explicitly flagged as infeasible."""
    itineraries = await plan_multimodal_journeys(
        origin="Delhi",
        destination="Agra",
        travel_date="2026-11-20",
        passengers=1,
        max_transfers=2,
    )

    infeasible = [i for i in itineraries if not i.is_feasible]
    assert len(infeasible) >= 1
    bad = infeasible[0]
    assert "Infeasible" in bad.feasibility_note
    assert bad.score == 0.0


@pytest.mark.asyncio
async def test_recommendation_ranking_priorities():
    """Test recommendation engine ranking under different priorities (cheapest vs fastest)."""
    itineraries = await plan_multimodal_journeys(
        origin="Delhi",
        destination="Jaipur",
        travel_date="2026-11-20",
        passengers=1,
    )

    # Rank by cheapest
    ranked_cheap, _ = await rank_and_score_itineraries(itineraries, priority="cheapest")
    feasible_cheap = [i for i in ranked_cheap if i.is_feasible]
    # Top ranked should have high value score
    assert feasible_cheap[0].score >= feasible_cheap[-1].score

    # Rank by fastest
    ranked_fast, _ = await rank_and_score_itineraries(itineraries, priority="fastest")
    feasible_fast = [i for i in ranked_fast if i.is_feasible]
    assert feasible_fast[0].score >= feasible_fast[-1].score


@pytest.mark.asyncio
async def test_recommendation_personalization_vs_baseline(test_session: AsyncSession):
    """Test fallback to baseline with 0 bookings, and personalized mode boost with >= 2 bookings."""
    user, _ = await create_user(test_session, "frequent_rider@test.com")

    itineraries = await plan_multimodal_journeys(
        origin="Delhi",
        destination="Jaipur",
        travel_date="2026-11-20",
    )

    # 1. Zero bookings -> Rule-based baseline
    _, basis_zero = await rank_and_score_itineraries(
        itineraries, priority="balanced", user=user, db=test_session
    )
    assert "Rule-based baseline" in basis_zero

    # 2. Add 2 past train bookings
    b1 = Booking(
        booking_ref="ST-TEST-P1", user_id=user.id, origin="Delhi", destination="Jaipur",
        distance_km=280.0, transport_type="train", operator_name="Vande Bharat",
        vehicle_class="CC", fare=450.0, passengers=1, travel_date="2026-10-01",
        status="confirmed", payment_status="paid", is_demo=True,
    )
    b2 = Booking(
        booking_ref="ST-TEST-P2", user_id=user.id, origin="Delhi", destination="Agra",
        distance_km=233.0, transport_type="train", operator_name="Shatabdi",
        vehicle_class="CC", fare=380.0, passengers=1, travel_date="2026-10-05",
        status="confirmed", payment_status="paid", is_demo=True,
    )
    test_session.add_all([b1, b2])
    await test_session.commit()

    # 3. >= 2 bookings -> Personalized recommendation
    ranked_p, basis_p = await rank_and_score_itineraries(
        itineraries, priority="balanced", user=user, db=test_session
    )
    assert "Personalized based on 2 previous journeys" in basis_p
    assert "TRAIN" in basis_p


@pytest.mark.asyncio
async def test_provider_adapters_and_registry():
    """Verify registry queries all provider adapters and returns structured health."""
    health_list = await provider_registry.get_all_provider_health()
    assert len(health_list) >= 5

    categories = [h.category for h in health_list]
    assert "routing" in categories
    assert "transit_rail" in categories
    assert "transit_bus" in categories
    assert "ride_hail" in categories
    assert "payment" in categories

    # Verify routing is live production
    routing_h = next(h for h in health_list if h.category == "routing")
    assert routing_h.is_live_production is True
    assert routing_h.status == "operational"

    # Verify IRCTC sandbox status is clearly stated
    rail_h = next(h for h in health_list if h.category == "transit_rail")
    assert "sandbox" in rail_h.status
    assert "IRCTC_B2B_TOKEN" in rail_h.requires_credentials


@pytest.mark.asyncio
async def test_provider_status_api_endpoint(client: AsyncClient):
    """Test GET /api/providers/status API."""
    resp = await client.get("/api/providers/status")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) >= 5
    provider_ids = [p["provider_id"] for p in data]
    assert "osrm_nominatim" in provider_ids
    assert "irctc_rail" in provider_ids
    assert "redbus_transit" in provider_ids


@pytest.mark.asyncio
async def test_multimodal_api_endpoint(client: AsyncClient):
    """Test POST /api/multimodal/plan API."""
    payload = {
        "origin": "Delhi",
        "destination": "Jaipur",
        "travel_date": "2026-11-25",
        "passengers": 2,
        "priority": "balanced",
        "max_transfers": 2,
    }
    resp = await client.post("/api/multimodal/plan", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["origin"] == "Delhi"
    assert data["destination"] == "Jaipur"
    assert data["passengers"] == 2
    assert len(data["itineraries"]) >= 3
    assert "recommendation_basis" in data

    # Test GET /api/multimodal/hubs
    hubs_resp = await client.get("/api/multimodal/hubs")
    assert hubs_resp.status_code == 200
    assert hubs_resp.json()["total"] > 0


@pytest.mark.asyncio
async def test_detailed_admin_analytics_endpoint(client: AsyncClient, test_session: AsyncSession):
    """Test GET /api/admin/analytics/detailed with admin and forbidden non-admin."""
    # Non-admin
    user, user_token = await create_user(test_session, "regular_analytics@test.com")
    resp_unauth = await client.get(
        "/api/admin/analytics/detailed",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert resp_unauth.status_code == 403

    # Admin
    admin, admin_token = await create_admin(test_session)

    # Seed a couple of test bookings with payment
    bk1 = Booking(
        booking_ref="ST-ANL-1", user_id=user.id, origin="Delhi", destination="Jaipur",
        distance_km=280.0, transport_type="train", operator_name="Vande Bharat",
        vehicle_class="CC", fare=500.0, passengers=1, travel_date="2026-11-01",
        status="confirmed", payment_status="paid", is_demo=True,
    )
    bk2 = Booking(
        booking_ref="ST-ANL-2", user_id=user.id, origin="Delhi", destination="Agra",
        distance_km=233.0, transport_type="bus", operator_name="National Express",
        vehicle_class="AC", fare=300.0, passengers=1, travel_date="2026-11-02",
        status="cancelled", payment_status="refunded", cancellation_reason="Change of plans",
        is_demo=True,
    )
    test_session.add_all([bk1, bk2])
    await test_session.commit()

    resp = await client.get(
        "/api/admin/analytics/detailed",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    data = resp.json()

    assert "booking_summary" in data
    assert data["booking_summary"]["total"] >= 2
    assert "revenue_metrics" in data
    assert "cancellation_analysis" in data
    assert "route_popularity" in data
    assert "transport_mode_share" in data
    assert "inventory_composition" in data


@pytest.mark.asyncio
async def test_security_headers_middleware(client: AsyncClient):
    """Verify security headers are attached to responses."""
    resp = await client.get("/api/health")
    assert resp.status_code == 200
    headers = resp.headers
    assert headers.get("X-Content-Type-Options") == "nosniff"
    assert headers.get("X-Frame-Options") == "SAMEORIGIN"
    assert headers.get("X-XSS-Protection") == "1; mode=block"
    assert headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"


@pytest.mark.asyncio
async def test_user_travel_preferences_profile(client: AsyncClient, test_session: AsyncSession):
    """Verify user can update and retrieve travel preferences."""
    user, token = await create_user(test_session, "pref_traveler@test.com")

    # Update profile with preferences
    update_payload = {
        "full_name": "Frequent Commuter",
        "preferred_transport": "train",
        "travel_priority": "cheapest",
        "max_transfers": 1,
    }
    put_resp = await client.put(
        "/api/auth/me",
        json=update_payload,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert put_resp.status_code == 200
    data = put_resp.json()
    assert data["preferred_transport"] == "train"
    assert data["travel_priority"] == "cheapest"
    assert data["max_transfers"] == 1

    # Fetch profile
    get_resp = await client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert get_resp.status_code == 200
    assert get_resp.json()["preferred_transport"] == "train"
