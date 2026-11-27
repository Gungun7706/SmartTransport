"""
SmartTransport Phase 4 — Multimodal Schemas.

Pydantic schemas for multimodal journeys, legs, transfer points,
recommendation scores, and search requests.
"""

from typing import List, Optional
from pydantic import BaseModel, Field


class JourneyLeg(BaseModel):
    leg_index: int = Field(ge=1, description="Leg sequence index")
    transport_type: str = Field(description="bus, cab, train")
    operator_name: str
    vehicle_class: str
    origin: str
    destination: str
    departure_time: Optional[str] = None
    arrival_time: Optional[str] = None
    duration_min: int = Field(ge=1)
    distance_km: float = Field(ge=0.1)
    fare: float = Field(ge=0.0)
    transfer_wait_min: int = Field(default=0, ge=0, description="Transfer buffer before leg")
    is_demo: bool = True


class MultimodalItinerary(BaseModel):
    itinerary_id: str
    origin: str
    destination: str
    travel_date: str
    legs: List[JourneyLeg]
    total_duration_min: int = Field(ge=1)
    total_distance_km: float = Field(ge=0.1)
    total_fare: float = Field(ge=0.0)
    transfers_count: int = Field(ge=0)
    transfer_points: List[str] = Field(default_factory=list)
    carbon_kg: float = Field(ge=0.0, description="Estimated CO2 emissions in kg")
    is_feasible: bool = True
    feasibility_note: str = "Direct or verified feasible transfer window"
    recommendation_tag: Optional[str] = None  # "Best Value", "Fastest", "Eco-Friendly", "Recommended"
    score: float = Field(default=0.0, ge=0.0, le=100.0)
    explanation: str = ""


class MultimodalSearchRequest(BaseModel):
    origin: str = Field(min_length=2, max_length=100)
    destination: str = Field(min_length=2, max_length=100)
    travel_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    passengers: int = Field(default=1, ge=1, le=10)
    priority: str = Field(default="balanced", description="balanced, cheapest, fastest, fewest_transfers, eco")
    preferred_modes: Optional[List[str]] = Field(default=None, description="Optional filter of modes, e.g. ['train', 'cab']")
    max_transfers: int = Field(default=2, ge=0, le=3)


class MultimodalSearchResponse(BaseModel):
    origin: str
    destination: str
    travel_date: str
    passengers: int
    direct_options_count: int
    multimodal_options_count: int
    recommendation_basis: str
    itineraries: List[MultimodalItinerary]
