"""
Driver location simulator — generates simulated driver position updates.

⚠️  SIMULATED DATA: No real drivers are connected. All location updates
are fabricated for demonstration purposes. This module generates a sequence
of GPS coordinates along a route to simulate a driver in transit.
"""

import math
import random
import logging
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.driver_location import DriverLocation
from app.models.booking import Booking

logger = logging.getLogger("smarttransport.driver_sim")

# Demo driver names (clearly labeled as simulated)
DEMO_DRIVERS = [
    {"name": "Rajesh K. [SIM]", "phone": "+91 98XXX XXXXX", "vehicle": "DL-01-AB-1234"},
    {"name": "Amit S. [SIM]", "phone": "+91 97XXX XXXXX", "vehicle": "MH-02-CD-5678"},
    {"name": "Priya M. [SIM]", "phone": "+91 96XXX XXXXX", "vehicle": "KA-03-EF-9012"},
    {"name": "Suresh R. [SIM]", "phone": "+91 95XXX XXXXX", "vehicle": "TN-04-GH-3456"},
    {"name": "Deepak P. [SIM]", "phone": "+91 94XXX XXXXX", "vehicle": "UP-05-IJ-7890"},
]


def _interpolate_point(lat1: float, lon1: float, lat2: float, lon2: float, fraction: float):
    """Linearly interpolate between two points."""
    return (
        lat1 + (lat2 - lat1) * fraction,
        lon1 + (lon2 - lon1) * fraction,
    )


def _calculate_heading(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate bearing from point 1 to point 2 in degrees."""
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    angle = math.degrees(math.atan2(dlon, dlat))
    return (angle + 360) % 360


def generate_route_points(
    origin_lat: float, origin_lon: float,
    dest_lat: float, dest_lon: float,
    num_points: int = 20,
) -> list[dict]:
    """
    Generate a list of simulated GPS points along a route.
    Adds slight random jitter to make the path look realistic.
    """
    points = []
    for i in range(num_points + 1):
        fraction = i / num_points
        lat, lon = _interpolate_point(origin_lat, origin_lon, dest_lat, dest_lon, fraction)
        
        # Add slight random jitter (within ~100m)
        lat += random.uniform(-0.001, 0.001)
        lon += random.uniform(-0.001, 0.001)
        
        # Calculate heading to next point
        if i < num_points:
            next_lat, next_lon = _interpolate_point(
                origin_lat, origin_lon, dest_lat, dest_lon, (i + 1) / num_points
            )
            heading = _calculate_heading(lat, lon, next_lat, next_lon)
        else:
            heading = 0.0
        
        # Simulate speed (40-80 km/h with variation)
        speed = random.uniform(30.0, 80.0) if i < num_points else 0.0
        
        # Determine status based on progress
        if fraction < 0.05:
            status = "en_route"  # heading to pickup
        elif fraction < 0.95:
            status = "in_transit"
        elif fraction < 1.0:
            status = "arriving"
        else:
            status = "completed"
        
        points.append({
            "latitude": round(lat, 6),
            "longitude": round(lon, 6),
            "heading": round(heading, 1),
            "speed_kmh": round(speed, 1),
            "status": status,
            "progress": round(fraction * 100, 1),
        })
    
    return points


async def create_driver_session(
    db: AsyncSession, booking: Booking,
    origin_lat: float, origin_lon: float,
    dest_lat: float, dest_lon: float,
) -> dict:
    """
    Initialize a simulated driver session for a booking.
    Returns the driver info and initial location.
    """
    driver = random.choice(DEMO_DRIVERS)
    
    # Create initial position (slightly offset from origin — driver is "en route")
    initial_lat = origin_lat + random.uniform(-0.01, 0.01)
    initial_lon = origin_lon + random.uniform(-0.01, 0.01)
    
    location = DriverLocation(
        booking_id=booking.id,
        driver_name=driver["name"],
        driver_phone=driver["phone"],
        vehicle_number=driver["vehicle"],
        latitude=initial_lat,
        longitude=initial_lon,
        heading=_calculate_heading(initial_lat, initial_lon, origin_lat, origin_lon),
        speed_kmh=random.uniform(25.0, 50.0),
        status="en_route",
        is_simulated=True,
    )
    db.add(location)
    await db.flush()
    await db.refresh(location)
    
    logger.info(
        "🚗 [SIM] Driver session started: %s → booking %s",
        driver["name"], booking.booking_ref,
    )
    
    return {
        "driver_name": driver["name"],
        "driver_phone": driver["phone"],
        "vehicle_number": driver["vehicle"],
        "is_simulated": True,
        "initial_location": {
            "latitude": initial_lat,
            "longitude": initial_lon,
            "heading": location.heading,
            "speed_kmh": location.speed_kmh,
            "status": "en_route",
        },
    }


async def update_driver_position(
    db: AsyncSession, booking: Booking,
    latitude: float, longitude: float,
    heading: float, speed_kmh: float,
    status: str = "in_transit",
    driver_name: str = "Driver [SIM]",
) -> DriverLocation:
    """Record a new driver position update."""
    location = DriverLocation(
        booking_id=booking.id,
        driver_name=driver_name,
        latitude=latitude,
        longitude=longitude,
        heading=heading,
        speed_kmh=speed_kmh,
        status=status,
        is_simulated=True,
    )
    db.add(location)
    await db.flush()
    await db.refresh(location)
    return location
