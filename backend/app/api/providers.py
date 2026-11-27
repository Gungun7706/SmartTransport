"""
Provider Status and Integration API — Phase 4.

Provides live visibility into third-party provider adapters,
credential configuration status, latency, and sandbox modes.
"""

from fastapi import APIRouter, Depends
from typing import List

from app.services.providers.registry import provider_registry
from app.services.providers.base import ProviderHealth

router = APIRouter(prefix="/providers", tags=["External Providers & Adapters"])


@router.get(
    "/status",
    response_model=List[ProviderHealth],
    summary="Get operational status of all external transport and service providers",
)
async def get_providers_status():
    """
    Returns the real-time operational status, latency, and credential
    requirements for all integrated provider adapters.
    """
    return await provider_registry.get_all_provider_health()
