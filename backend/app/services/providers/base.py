"""
SmartTransport Phase 4 — Provider Adapter Interfaces.

Defines strict abstract contracts for all external transport, routing,
tracking, and payment providers. Any third-party API (IRCTC, RedBus,
Uber/Ola, Razorpay, OSRM) must implement these interfaces.
"""

from abc import ABC, abstractmethod
from typing import Any
from pydantic import BaseModel, Field
from datetime import datetime, timezone


class ProviderHealth(BaseModel):
    provider_id: str
    name: str
    category: str  # "routing", "transit_rail", "transit_bus", "ride_hail", "payment", "telemetry"
    status: str    # "operational", "sandbox_active", "degraded", "missing_credentials"
    is_live_production: bool = False
    requires_credentials: list[str] = Field(default_factory=list)
    latency_ms: float = 0.0
    last_checked: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    notes: str = ""


class BaseRoutingProvider(ABC):
    """Abstract interface for routing and geocoding providers."""

    @abstractmethod
    async def geocode(self, query: str) -> dict | None:
        """Geocode query string to {lat, lon, display}."""
        pass

    @abstractmethod
    async def get_route(self, from_coord: dict, to_coord: dict) -> dict | None:
        """Get distance_km and duration_min between two points."""
        pass

    @abstractmethod
    async def get_health(self) -> ProviderHealth:
        """Check provider connection health."""
        pass


class BaseTransportProvider(ABC):
    """Abstract interface for transport schedule & inventory providers."""

    @abstractmethod
    async def search_inventory(
        self, origin: str, destination: str, travel_date: str, passengers: int = 1
    ) -> list[dict]:
        """Search available trips/schedules for a given origin-destination pair."""
        pass

    @abstractmethod
    async def get_health(self) -> ProviderHealth:
        """Return provider status and credential readiness."""
        pass


class BaseTrackingProvider(ABC):
    """Abstract interface for live GPS tracking & vehicle telemetry."""

    @abstractmethod
    async def get_vehicle_location(self, tracking_id: str) -> dict | None:
        """Fetch latest coordinates, speed, heading, and status."""
        pass

    @abstractmethod
    async def get_health(self) -> ProviderHealth:
        """Check tracking provider health."""
        pass


class BasePaymentProvider(ABC):
    """Abstract interface for payment gateways."""

    @abstractmethod
    async def create_order(self, amount: float, currency: str, receipt: str) -> dict:
        """Create payment order with gateway."""
        pass

    @abstractmethod
    async def verify_signature(self, order_id: str, payment_id: str, signature: str) -> bool:
        """Verify webhook or callback signature."""
        pass

    @abstractmethod
    async def refund(self, payment_id: str, amount: float, reason: str = "") -> dict:
        """Initiate refund."""
        pass

    @abstractmethod
    async def get_health(self) -> ProviderHealth:
        """Check payment gateway health."""
        pass
