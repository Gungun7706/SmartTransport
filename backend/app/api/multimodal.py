"""
Multimodal Journey Planning API — Phase 4.

Combines transport modes (cab, train, bus), validates connections,
and ranks feasible journeys with transparent multi-objective recommendations.
"""

import logging
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Header
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.core.security import decode_token
from app.models.user import User
from app.schemas.multimodal import (
    MultimodalSearchRequest,
    MultimodalSearchResponse,
    MultimodalItinerary,
)
from app.services.multimodal import plan_multimodal_journeys, TRANSIT_HUBS
from app.services.recommendation import rank_and_score_itineraries

logger = logging.getLogger("smarttransport.multimodal")
router = APIRouter(prefix="/multimodal", tags=["Multimodal Journey Planning"])


async def get_optional_user(
    authorization: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
) -> Optional[User]:
    """Extract user if valid Bearer token provided, otherwise return None."""
    if not authorization or not authorization.startswith("Bearer "):
        return None
    token = authorization.split(" ")[1]
    try:
        payload = decode_token(token)
        user_id = payload.get("sub")
        if user_id:
            stmt = select(User).where(User.id == int(user_id))
            return (await db.execute(stmt)).scalar_one_or_none()
    except Exception:
        pass
    return None


@router.post(
    "/plan",
    response_model=MultimodalSearchResponse,
    summary="Plan and recommend multimodal journey itineraries",
)
async def plan_journey(
    req: MultimodalSearchRequest,
    user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Search and combine transport legs (direct and multimodal transfer options).
    Ranks candidates by cost, duration, transfers, and user preferences.
    Explicitly flags infeasible connections and missing connection data.
    """
    # 1. Generate itineraries
    raw_itineraries = await plan_multimodal_journeys(
        origin=req.origin,
        destination=req.destination,
        travel_date=req.travel_date,
        passengers=req.passengers,
        preferred_modes=req.preferred_modes,
        max_transfers=req.max_transfers,
    )

    if not raw_itineraries:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No feasible travel routes discovered between {req.origin} and {req.destination}.",
        )

    # 2. Score and rank via recommendation engine
    ranked, basis = await rank_and_score_itineraries(
        itineraries=raw_itineraries,
        priority=req.priority,
        user=user,
        db=db,
    )

    direct_count = sum(1 for i in ranked if i.transfers_count == 0)
    multimodal_count = sum(1 for i in ranked if i.transfers_count > 0)

    logger.info(
        "Planned journeys: %s → %s (%d direct, %d multimodal). Basis: %s",
        req.origin, req.destination, direct_count, multimodal_count, basis,
    )

    return MultimodalSearchResponse(
        origin=req.origin,
        destination=req.destination,
        travel_date=req.travel_date,
        passengers=req.passengers,
        direct_options_count=direct_count,
        multimodal_options_count=multimodal_count,
        recommendation_basis=basis,
        itineraries=ranked,
    )


@router.get(
    "/hubs",
    summary="Get verified regional transit interchange hubs",
)
async def get_transit_hubs():
    """List regional transit transfer points and connection hubs."""
    hub_list = []
    for (orig, dest), hubs in TRANSIT_HUBS.items():
        hub_list.append({
            "corridor": f"{orig.title()} ↔ {dest.title()}",
            "transfer_hubs": hubs,
            "min_transfer_buffer_min": 20,
        })
    return {"corridors": hub_list, "total": len(hub_list)}
