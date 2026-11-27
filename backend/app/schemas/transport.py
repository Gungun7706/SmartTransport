"""Pydantic schemas for transport search and route estimates."""

from pydantic import BaseModel, Field


class RouteEstimateRequest(BaseModel):
    origin: str = Field(min_length=1, max_length=200)
    destination: str = Field(min_length=1, max_length=200)


class RouteEstimateResponse(BaseModel):
    origin: str
    destination: str
    distance_km: float
    duration_min: int
    origin_lat: float | None = None
    origin_lon: float | None = None
    dest_lat: float | None = None
    dest_lon: float | None = None


class TransportSearchRequest(BaseModel):
    origin: str = Field(min_length=1, max_length=200)
    destination: str = Field(min_length=1, max_length=200)
    travel_date: str = Field(min_length=10, max_length=10)  # YYYY-MM-DD
    passengers: int = Field(ge=1, le=10, default=1)
    transport_types: list[str] = Field(default=["bus", "cab", "train"])
    sort_by: str = Field(default="balanced")  # cheapest, fastest, balanced


class TransportOption(BaseModel):
    id: str
    transport_type: str
    operator_name: str
    vehicle_class: str
    departure_time: str | None = None
    arrival_time: str | None = None
    duration_display: str
    duration_min: int
    fare: float
    seats_available: int | None = None
    rating: float | None = None
    amenities: list[str] = []
    is_demo: bool = True

    model_config = {"from_attributes": True}


class TransportSearchResponse(BaseModel):
    route: RouteEstimateResponse
    options: list[TransportOption]
    total_count: int
    is_demo_data: bool = True
    sort_by: str
