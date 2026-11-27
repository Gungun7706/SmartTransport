"""
Transport router: route estimation and multi-modal transport search.
"""

from fastapi import APIRouter, HTTPException, Query, status
import logging

from app.schemas.transport import (
    RouteEstimateResponse,
    TransportSearchRequest,
    TransportSearchResponse,
    TransportOption,
)
from app.services.routing import estimate_route
from app.services.transport import (
    generate_demo_buses,
    generate_demo_cabs,
    generate_demo_trains,
    sort_options,
)

logger = logging.getLogger("smarttransport.transport")
router = APIRouter(prefix="/transport", tags=["Transport"])


# Fallback coordinate lookup for resilience if external OSRM/Nominatim is slow or unreachable
CITY_COORDINATES = {
    "delhi": (28.6139, 77.2090),
    "mumbai": (19.0760, 72.8777),
    "bangalore": (12.9716, 77.5946),
    "bengaluru": (12.9716, 77.5946),
    "chennai": (13.0827, 80.2707),
    "kolkata": (22.5726, 88.3639),
    "hyderabad": (17.3850, 78.4867),
    "pune": (18.5204, 73.8567),
    "ahmedabad": (23.0225, 72.5714),
    "jaipur": (26.9124, 75.7873),
    "chandigarh": (30.7333, 76.7794),
    "lucknow": (26.8467, 80.9462),
    "agra": (27.1767, 78.0081),
    "goa": (15.2993, 74.1240),
}


def _fallback_route(origin: str, destination: str) -> dict:
    import math

    o_clean = origin.lower().strip()
    d_clean = destination.lower().strip()
    o_coord = CITY_COORDINATES.get(o_clean, (28.6139, 77.2090))
    d_coord = CITY_COORDINATES.get(d_clean, (26.9124, 75.7873))

    lat1, lon1 = math.radians(o_coord[0]), math.radians(o_coord[1])
    lat2, lon2 = math.radians(d_coord[0]), math.radians(d_coord[1])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    )
    c = 2 * math.asin(math.sqrt(a))
    dist = round(6371 * c * 1.25, 1)  # approx road factor
    if dist < 10:
        dist = 280.0
    duration_min = round(dist * 1.1)

    return {
        "origin": origin,
        "destination": destination,
        "distance_km": dist,
        "duration_min": duration_min,
        "origin_lat": o_coord[0],
        "origin_lon": o_coord[1],
        "dest_lat": d_coord[0],
        "dest_lon": d_coord[1],
    }


@router.get(
    "/estimate",
    response_model=RouteEstimateResponse,
    summary="Estimate distance and driving duration between two cities",
)
async def get_route_estimate(
    origin: str = Query(..., min_length=1, max_length=200),
    destination: str = Query(..., min_length=1, max_length=200),
):
    """
    Get geocoded coordinates, distance in km and driving duration in minutes.
    Falls back gracefully if public geocoding services are rate-limited.
    """
    route = await estimate_route(origin, destination)
    if not route:
        logger.warning(
            "External route service unavailable for %s -> %s, using fallback",
            origin,
            destination,
        )
        route = _fallback_route(origin, destination)

    return RouteEstimateResponse(**route)


@router.post(
    "/search",
    response_model=TransportSearchResponse,
    summary="Search multi-modal transport options (cab, bus, train)",
)
async def search_transport(data: TransportSearchRequest):
    """
    Search available transport options across bus, cab, and train categories.
    Computes server-side fares and sorts options according to selected criteria.
    """
    # 1. Route estimate
    route = await estimate_route(data.origin, data.destination)
    if not route:
        route = _fallback_route(data.origin, data.destination)

    distance_km = route["distance_km"]

    # 2. Generate options for requested transport types
    raw_options: list[dict] = []
    types = [t.lower() for t in data.transport_types]

    if "bus" in types:
        raw_options.extend(generate_demo_buses(distance_km))
    if "cab" in types:
        raw_options.extend(generate_demo_cabs(distance_km))
    if "train" in types:
        raw_options.extend(generate_demo_trains(distance_km))

    # 3. Sort options
    sorted_raw = sort_options(raw_options, data.sort_by)

    # 4. Convert to Pydantic models
    options = [
        TransportOption(
            id=o["id"],
            transport_type=o["transport_type"],
            operator_name=o["operator_name"],
            vehicle_class=o["vehicle_class"],
            departure_time=o.get("departure_time"),
            arrival_time=o.get("arrival_time"),
            duration_display=o["duration_display"],
            duration_min=o["duration_min"],
            fare=float(o["fare"]),
            seats_available=o.get("seats_available"),
            rating=float(o["rating"]) if o.get("rating") is not None else None,
            amenities=o.get("amenities", []),
            is_demo=o.get("is_demo", True),
        )
        for o in sorted_raw
    ]

    return TransportSearchResponse(
        route=RouteEstimateResponse(**route),
        options=options,
        total_count=len(options),
        is_demo_data=True,
        sort_by=data.sort_by,
    )
