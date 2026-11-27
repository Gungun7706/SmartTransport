"""Tests for transport estimation and multi-modal search."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_route_estimate(client: AsyncClient):
    resp = await client.get("/api/transport/estimate?origin=Delhi&destination=Jaipur")
    assert resp.status_code == 200
    data = resp.json()
    assert data["origin"] == "Delhi"
    assert data["destination"] == "Jaipur"
    assert data["distance_km"] > 0
    assert data["duration_min"] > 0


@pytest.mark.asyncio
async def test_transport_search_balanced(client: AsyncClient):
    payload = {
        "origin": "Delhi",
        "destination": "Jaipur",
        "travel_date": "2026-11-20",
        "passengers": 2,
        "transport_types": ["bus", "cab", "train"],
        "sort_by": "balanced",
    }
    resp = await client.post("/api/transport/search", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert "route" in data
    assert data["route"]["distance_km"] > 0
    assert len(data["options"]) > 0
    assert data["is_demo_data"] is True

    # Check option structure
    first = data["options"][0]
    assert "id" in first
    assert "transport_type" in first
    assert "operator_name" in first
    assert "fare" in first
    assert first["fare"] > 0


@pytest.mark.asyncio
async def test_transport_search_sort_cheapest(client: AsyncClient):
    payload = {
        "origin": "Mumbai",
        "destination": "Pune",
        "travel_date": "2026-11-20",
        "passengers": 1,
        "transport_types": ["bus", "train"],
        "sort_by": "cheapest",
    }
    resp = await client.post("/api/transport/search", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    fares = [o["fare"] for o in data["options"]]
    assert fares == sorted(fares)


@pytest.mark.asyncio
async def test_transport_search_sort_fastest(client: AsyncClient):
    payload = {
        "origin": "Delhi",
        "destination": "Agra",
        "travel_date": "2026-11-20",
        "passengers": 1,
        "transport_types": ["cab", "train"],
        "sort_by": "fastest",
    }
    resp = await client.post("/api/transport/search", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    durs = [o["duration_min"] for o in data["options"]]
    assert durs == sorted(durs)


@pytest.mark.asyncio
async def test_transport_search_validation_error(client: AsyncClient):
    # Invalid passenger count (< 1)
    payload = {
        "origin": "Delhi",
        "destination": "Jaipur",
        "travel_date": "2026-11-20",
        "passengers": 0,
    }
    resp = await client.post("/api/transport/search", json=payload)
    assert resp.status_code == 422
