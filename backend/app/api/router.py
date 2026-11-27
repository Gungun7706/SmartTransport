"""
Central API router — Phase 3: combines health, auth, transport, bookings,
admin dashboard, and WebSocket tracking endpoints.
"""

from fastapi import APIRouter

from app.api.health import router as health_router
from app.api.auth import router as auth_router
from app.api.transport import router as transport_router
from app.api.bookings import router as bookings_router
from app.api.admin import router as admin_router
from app.api.tracking import router as tracking_router
from app.api.multimodal import router as multimodal_router
from app.api.providers import router as providers_router

api_router = APIRouter(prefix="/api")

api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(transport_router)
api_router.include_router(bookings_router)
api_router.include_router(admin_router)
api_router.include_router(tracking_router)
api_router.include_router(multimodal_router)
api_router.include_router(providers_router)
