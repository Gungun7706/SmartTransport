"""
Mock transport generator — server-side version of the Phase 1 frontend
data generation. All data is FABRICATED for demonstration only.

⚠️  DEMO DATA: Operator names, prices, schedules, seat counts, ratings
    and amenities are simulated. No real operator inventory is connected.
"""

import random
import math

# ── Demo operator pools ──
BUS_OPERATORS = [
    "Shree Travels", "National Express", "Comfort Cruiser", "Highway King",
    "Sunrise Roadways", "VRL Travels", "Blue Line Bus", "City Connect",
    "Metro Volvo", "Elite Coach", "Speed Star", "Green Line",
    "Royal Cruiser", "Golden Express", "Prime Movers", "Trust Roadlines",
]
BUS_TYPES = ["AC", "Non-AC", "Sleeper", "Volvo"]
BUS_AMENITIES = ["WiFi", "Charging Point", "Blanket", "Water Bottle", "Reading Light", "Snacks"]

CAB_OPERATORS = [
    "Metro Cabs", "QuickRide", "CityGo Cabs", "Highway Wheels",
    "Prime Taxi", "Urban Drive", "SafeRide Cabs", "GoFast Taxi",
]
CAB_TYPES = [
    {"name": "Mini", "seats": 4, "base_rate": 9},
    {"name": "Sedan", "seats": 4, "base_rate": 13},
    {"name": "SUV", "seats": 6, "base_rate": 18},
]

TRAIN_OPERATORS = [
    "Rajdhani Express", "Shatabdi Express", "Duronto Express",
    "Garib Rath", "Jan Shatabdi", "Humsafar Express",
    "Tejas Express", "Vande Bharat", "Superfast Express",
]
TRAIN_CLASSES = ["SL", "3A", "2A", "1A", "CC"]


def _pick(arr):
    return random.choice(arr)


def _rate(vtype: str, transport: str) -> float:
    """Rate per km for fare computation."""
    rates = {
        "bus": {"Sleeper": (1.4, 2.2), "Volvo": (1.6, 2.5), "AC": (1.0, 1.8), "Non-AC": (0.7, 1.2)},
        "train": {"1A": (3.0, 4.5), "2A": (1.8, 2.8), "3A": (1.2, 1.8), "CC": (1.5, 2.2), "SL": (0.5, 0.9)},
    }
    if transport in rates and vtype in rates[transport]:
        lo, hi = rates[transport][vtype]
        return round(random.uniform(lo, hi), 2)
    return round(random.uniform(0.8, 1.5), 2)


def generate_demo_buses(distance_km: float, count: int = 0) -> list[dict]:
    if count == 0:
        count = random.randint(15, 50) if distance_km > 30 else random.randint(3, 10)
    results = []
    for i in range(count):
        vtype = _pick(BUS_TYPES)
        rate = _rate(vtype, "bus")
        fare = round(rate * distance_km)
        avg_speed = random.randint(50, 70) if vtype == "Volvo" else random.randint(35, 55)
        dur_hrs = max(1, round(distance_km / avg_speed))
        dep_h, dep_m = random.randint(0, 23), random.choice([0, 15, 30, 45])
        arr_h = (dep_h + dur_hrs) % 24
        seats = random.randint(0, 42)
        results.append({
            "id": f"BUS{1000 + i}",
            "transport_type": "bus",
            "operator_name": _pick(BUS_OPERATORS),
            "vehicle_class": vtype,
            "departure_time": f"{dep_h:02d}:{dep_m:02d}",
            "arrival_time": f"{arr_h:02d}:{dep_m:02d}",
            "duration_display": f"{dur_hrs}h",
            "duration_min": dur_hrs * 60,
            "fare": fare,
            "seats_available": seats,
            "rating": round(random.uniform(3.6, 4.9), 1),
            "amenities": list(set(random.choices(BUS_AMENITIES, k=3))),
            "is_demo": True,
        })
    return results


def generate_demo_cabs(distance_km: float, count: int = 0) -> list[dict]:
    if count == 0:
        count = random.randint(6, 14)
    results = []
    for i in range(count):
        ctype = _pick(CAB_TYPES)
        fare = round(ctype["base_rate"] * distance_km)
        dur_min = round((distance_km / random.randint(35, 60)) * 60)
        results.append({
            "id": f"CAB{2000 + i}",
            "transport_type": "cab",
            "operator_name": _pick(CAB_OPERATORS),
            "vehicle_class": ctype["name"],
            "departure_time": None,
            "arrival_time": None,
            "duration_display": f"{dur_min // 60}h {dur_min % 60}m" if dur_min >= 60 else f"{dur_min}m",
            "duration_min": dur_min,
            "fare": fare,
            "seats_available": ctype["seats"],
            "rating": round(random.uniform(3.9, 5.0), 1),
            "amenities": ["AC"],
            "is_demo": True,
        })
    return results


def generate_demo_trains(distance_km: float, count: int = 0) -> list[dict]:
    if count == 0:
        count = random.randint(5, 15) if distance_km > 50 else random.randint(1, 5)
    results = []
    for i in range(count):
        cls = _pick(TRAIN_CLASSES)
        rate = _rate(cls, "train")
        fare = round(rate * distance_km)
        avg_speed = random.randint(50, 85)
        dur_hrs = max(1, round(distance_km / avg_speed))
        dep_h = random.randint(0, 23)
        dep_m = random.choice([0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55])
        arr_h = (dep_h + dur_hrs) % 24
        seats = random.randint(0, 120)
        results.append({
            "id": f"TRN{3000 + i}",
            "transport_type": "train",
            "operator_name": _pick(TRAIN_OPERATORS),
            "vehicle_class": cls,
            "departure_time": f"{dep_h:02d}:{dep_m:02d}",
            "arrival_time": f"{arr_h:02d}:{dep_m:02d}",
            "duration_display": f"{dur_hrs}h",
            "duration_min": dur_hrs * 60,
            "fare": fare,
            "seats_available": seats,
            "rating": round(random.uniform(3.8, 4.8), 1),
            "amenities": [],
            "is_demo": True,
        })
    return results


def sort_options(options: list[dict], sort_by: str) -> list[dict]:
    """
    Deterministic sorting algorithm (same as Phase 1 frontend):
    - cheapest:  price ASC, duration_min ASC
    - fastest:   duration_min ASC, price ASC
    - balanced:  0.5×norm(price) + 0.5×norm(duration), price ASC tie-break
    """
    if len(options) < 2:
        return options

    if sort_by == "cheapest":
        return sorted(options, key=lambda o: (o["fare"], o["duration_min"]))
    elif sort_by == "fastest":
        return sorted(options, key=lambda o: (o["duration_min"], o["fare"]))
    else:
        # balanced
        prices = [o["fare"] for o in options]
        durs = [o["duration_min"] for o in options]
        min_p, max_p = min(prices), max(prices)
        min_d, max_d = min(durs), max(durs)
        range_p = max_p - min_p or 1
        range_d = max_d - min_d or 1
        for o in options:
            o["_score"] = 0.5 * ((o["fare"] - min_p) / range_p) + 0.5 * ((o["duration_min"] - min_d) / range_d)
        result = sorted(options, key=lambda o: (o["_score"], o["fare"]))
        for o in result:
            o.pop("_score", None)
        return result


def compute_fare_server_side(
    transport_type: str, vehicle_class: str, distance_km: float
) -> float:
    """
    Server-side fare computation — the canonical source of truth.
    Frontend-supplied fares are NEVER trusted.
    """
    rate = _rate(vehicle_class, transport_type)
    if transport_type == "cab":
        # Cab uses base_rate lookup
        for ct in CAB_TYPES:
            if ct["name"] == vehicle_class:
                return round(ct["base_rate"] * distance_km)
        return round(rate * distance_km)
    return round(rate * distance_km)
