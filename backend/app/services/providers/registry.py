"""
SmartTransport Phase 4 — Provider Registry.

Manages all third-party transport, routing, and payment adapters.
Provides centralized health tracking, adapter resolution, and status queries.
"""

import logging
from typing import Dict, Any

from app.services.providers.base import (
    BaseRoutingProvider,
    BaseTransportProvider,
    BaseTrackingProvider,
    BasePaymentProvider,
    ProviderHealth,
)
from app.services.providers.adapters import (
    OSRMRoutingAdapter,
    IRCTCRailAdapter,
    RedBusTransitAdapter,
    CabFleetAdapter,
    RazorpayPaymentAdapter,
)

logger = logging.getLogger("smarttransport.registry")


class ProviderRegistry:
    """Central singleton registry of all external service adapters."""

    def __init__(self):
        # Register default adapters
        self.routing: BaseRoutingProvider = OSRMRoutingAdapter()
        self.rail: BaseTransportProvider = IRCTCRailAdapter()
        self.bus: BaseTransportProvider = RedBusTransitAdapter()
        self.cab: BaseTransportProvider = CabFleetAdapter()
        self.payment: BasePaymentProvider = RazorpayPaymentAdapter()

    async def get_all_provider_health(self) -> list[ProviderHealth]:
        """Query and return the operational health of all registered provider adapters."""
        providers = [self.routing, self.rail, self.bus, self.cab, self.payment]
        health_reports = []
        for p in providers:
            try:
                h = await p.get_health()
                health_reports.append(h)
            except Exception as exc:
                logger.error("Failed to check provider %s health: %s", getattr(p, "name", str(p)), exc)
        return health_reports

    def get_transport_provider(self, transport_type: str) -> BaseTransportProvider | None:
        tt = transport_type.lower()
        if tt == "train":
            return self.rail
        elif tt == "bus":
            return self.bus
        elif tt == "cab":
            return self.cab
        return None


# Global registry instance
provider_registry = ProviderRegistry()
