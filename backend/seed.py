"""
Database seed script for SmartTransport Phase 2.
Populates initial demo operators, vehicles, routes, schedules, fare rules,
and a default demo user (demo@smarttransport.com / Demo@12345).

All simulated entities have `is_demo=True` to maintain clear separation
between demo inventory and verified live inventory.
"""

import asyncio
import logging
from sqlalchemy import select

from app.core.database import AsyncSessionLocal, engine
from app.core.security import hash_password
from app.models.base import Base
import app.models  # Register all models
from app.models.user import User
from app.models.operator import Operator
from app.models.vehicle import Vehicle
from app.models.route import Route
from app.models.schedule import Schedule
from app.models.fare_rule import FareRule

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("smarttransport.seed")


async def seed():
    logger.info("Initializing database schema...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as session:
        # 1. Seed Demo User
        demo_user_email = "demo@smarttransport.com"
        existing_user = await session.execute(
            select(User).where(User.email == demo_user_email)
        )
        if not existing_user.scalar_one_or_none():
            demo_user = User(
                email=demo_user_email,
                password_hash=hash_password("Demo@12345"),
                full_name="Demo Traveler",
                phone="+91 98765 43210",
                role="user",
                is_active=True,
            )
            session.add(demo_user)
            logger.info("Created demo user: %s", demo_user_email)
        else:
            logger.info("Demo user already exists.")

        # 1b. Seed Admin User
        admin_email = "admin@smarttransport.com"
        existing_admin = await session.execute(
            select(User).where(User.email == admin_email)
        )
        if not existing_admin.scalar_one_or_none():
            admin_user = User(
                email=admin_email,
                password_hash=hash_password("Admin@12345"),
                full_name="Admin Manager",
                phone="+91 99999 00000",
                role="admin",
                is_active=True,
            )
            session.add(admin_user)
            logger.info("Created admin user: %s", admin_email)
        else:
            logger.info("Admin user already exists.")


        # 2. Seed Operators
        operators_data = [
            # Buses
            {"name": "Shree Travels", "transport_type": "bus", "rating": "4.6"},
            {"name": "National Express", "transport_type": "bus", "rating": "4.4"},
            {"name": "VRL Travels", "transport_type": "bus", "rating": "4.7"},
            {"name": "Metro Volvo", "transport_type": "bus", "rating": "4.5"},
            # Cabs
            {"name": "Metro Cabs", "transport_type": "cab", "rating": "4.8"},
            {"name": "QuickRide", "transport_type": "cab", "rating": "4.5"},
            {"name": "CityGo Cabs", "transport_type": "cab", "rating": "4.3"},
            # Trains
            {"name": "Rajdhani Express", "transport_type": "train", "rating": "4.9"},
            {"name": "Shatabdi Express", "transport_type": "train", "rating": "4.7"},
            {"name": "Vande Bharat Express", "transport_type": "train", "rating": "4.9"},
        ]

        operator_map = {}
        for op_info in operators_data:
            stmt = select(Operator).where(Operator.name == op_info["name"])
            existing_op = (await session.execute(stmt)).scalar_one_or_none()
            if not existing_op:
                op = Operator(
                    name=op_info["name"],
                    transport_type=op_info["transport_type"],
                    rating=op_info["rating"],
                    is_demo=True,
                )
                session.add(op)
                await session.flush()
                operator_map[op.name] = op
            else:
                operator_map[existing_op.name] = existing_op

        logger.info("Seeded %d operators.", len(operators_data))

        # 3. Seed Vehicles
        vehicles_data = [
            ("Shree Travels", "Volvo AC Sleeper", 36),
            ("Shree Travels", "AC Seater", 45),
            ("National Express", "Non-AC Sleeper", 40),
            ("VRL Travels", "Multi-Axle Volvo", 42),
            ("Metro Volvo", "AC Semi-Sleeper", 40),
            ("Metro Cabs", "Sedan", 4),
            ("Metro Cabs", "SUV", 6),
            ("QuickRide", "Mini", 4),
            ("QuickRide", "Sedan", 4),
            ("CityGo Cabs", "SUV", 6),
            ("Rajdhani Express", "3A", 64),
            ("Rajdhani Express", "2A", 48),
            ("Rajdhani Express", "1A", 24),
            ("Shatabdi Express", "CC", 78),
            ("Vande Bharat Express", "CC", 78),
            ("Vande Bharat Express", "EC", 52),
        ]

        for op_name, vtype, cap in vehicles_data:
            op = operator_map.get(op_name)
            if op:
                stmt = select(Vehicle).where(
                    Vehicle.operator_id == op.id,
                    Vehicle.vehicle_type == vtype,
                )
                if not (await session.execute(stmt)).scalar_one_or_none():
                    veh = Vehicle(
                        operator_id=op.id,
                        vehicle_type=vtype,
                        capacity=cap,
                        is_demo=True,
                    )
                    session.add(veh)

        logger.info("Seeded vehicles.")

        # 4. Seed Standard Popular Routes
        routes_data = [
            ("Delhi", "Jaipur", 280.0, 310, 28.6139, 77.2090, 26.9124, 75.7873),
            ("Delhi", "Agra", 233.0, 240, 28.6139, 77.2090, 27.1767, 78.0081),
            ("Delhi", "Chandigarh", 250.0, 270, 28.6139, 77.2090, 30.7333, 76.7794),
            ("Mumbai", "Pune", 150.0, 180, 19.0760, 72.8777, 18.5204, 73.8567),
            ("Bangalore", "Chennai", 346.0, 390, 12.9716, 77.5946, 13.0827, 80.2707),
        ]

        route_map = {}
        for origin, dest, dist, dur, olat, olon, dlat, dlon in routes_data:
            stmt = select(Route).where(Route.origin == origin, Route.destination == dest)
            existing_route = (await session.execute(stmt)).scalar_one_or_none()
            if not existing_route:
                rt = Route(
                    origin=origin,
                    destination=dest,
                    distance_km=dist,
                    duration_min=dur,
                    origin_lat=olat,
                    origin_lon=olon,
                    dest_lat=dlat,
                    dest_lon=dlon,
                )
                session.add(rt)
                await session.flush()
                route_map[f"{origin}-{dest}"] = rt
            else:
                route_map[f"{origin}-{dest}"] = existing_route

        logger.info("Seeded %d standard routes.", len(routes_data))

        # 5. Seed Fare Rules
        fare_rules = [
            ("bus", "Non-AC", 0.9, 50.0),
            ("bus", "AC", 1.4, 80.0),
            ("bus", "Sleeper", 1.8, 100.0),
            ("bus", "Volvo", 2.0, 120.0),
            ("cab", "Mini", 9.0, 50.0),
            ("cab", "Sedan", 13.0, 100.0),
            ("cab", "SUV", 18.0, 150.0),
            ("train", "SL", 0.6, 30.0),
            ("train", "3A", 1.4, 60.0),
            ("train", "2A", 2.2, 100.0),
            ("train", "1A", 3.5, 150.0),
            ("train", "CC", 1.8, 80.0),
        ]

        for r_key, rt in route_map.items():
            for ttype, vclass, rate, base in fare_rules:
                stmt = select(FareRule).where(
                    FareRule.route_id == rt.id,
                    FareRule.transport_type == ttype,
                    FareRule.vehicle_class == vclass,
                )
                if not (await session.execute(stmt)).scalar_one_or_none():
                    fr = FareRule(
                        route_id=rt.id,
                        transport_type=ttype,
                        vehicle_class=vclass,
                        rate_per_km=rate,
                        base_fare=base,
                        is_demo=True,
                    )
                    session.add(fr)

        logger.info("Seeded fare rules.")

        # Commit all changes
        await session.commit()
        logger.info("Database seeding complete!")


if __name__ == "__main__":
    asyncio.run(seed())
