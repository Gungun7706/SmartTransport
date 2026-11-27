"""
SmartTransport Phase 4 — Transparent Recommendation Engine.

Ranks multimodal itineraries based on multi-objective optimization:
- Cost (Fare)
- Duration (Elapsed time including transfer layovers)
- Transfer count (Friction penalty)
- Environmental impact (Carbon CO2)
- User Personalization (when sufficient profile/booking history exists)

Falls back to a documented rule-based baseline when < 2 historical bookings exist.
Infeasible connections are strictly penalized and placed at the bottom with explicit warnings.
"""

import logging
from typing import List, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.schemas.multimodal import MultimodalItinerary
from app.models.user import User
from app.models.booking import Booking

logger = logging.getLogger("smarttransport.recommendation")


async def rank_and_score_itineraries(
    itineraries: List[MultimodalItinerary],
    priority: str = "balanced",
    user: User | None = None,
    db: AsyncSession | None = None,
) -> Tuple[List[MultimodalItinerary], str]:
    """
    Score and rank a list of multimodal itineraries.
    Returns (ranked_itineraries, recommendation_basis).
    """
    if not itineraries:
        return ([], "No candidate itineraries available.")

    # 1. Determine user personalization eligibility
    recommendation_basis = "Rule-based baseline (balanced cost, duration, and transfer efficiency)"
    personalized_mode: str | None = None
    user_booking_count = 0

    if user and db:
        # Check booking history count
        stmt = select(func.count(Booking.id)).where(Booking.user_id == user.id)
        user_booking_count = (await db.execute(stmt)).scalar() or 0

        # Also check profile explicit travel_priority
        if user.travel_priority and priority == "balanced":
            priority = user.travel_priority

        if user_booking_count >= 2:
            # Query user's most frequently booked transport mode
            mode_stmt = (
                select(Booking.transport_type, func.count(Booking.id).label("cnt"))
                .where(Booking.user_id == user.id)
                .group_by(Booking.transport_type)
                .order_by(func.count(Booking.id).desc())
                .limit(1)
            )
            top_mode_res = (await db.execute(mode_stmt)).first()
            if top_mode_res:
                personalized_mode = top_mode_res[0].lower()
                recommendation_basis = (
                    f"Personalized based on {user_booking_count} previous journeys "
                    f"(detected preference for {personalized_mode.upper()} & {priority.replace('_', ' ')} priority)"
                )
        elif user.preferred_transport:
            personalized_mode = user.preferred_transport.lower()
            recommendation_basis = (
                f"Personalized based on saved user profile preference: {personalized_mode.upper()}"
            )

    # 2. Extract ranges for normalization (only across feasible options)
    feasible = [itin for itin in itineraries if itin.is_feasible]
    if not feasible:
        for itin in itineraries:
            itin.score = 0.0
            itin.explanation = "Infeasible connection: transfer time buffer violated."
        return (itineraries, "All connections marked infeasible due to timetable constraints.")

    fares = [i.total_fare for i in feasible]
    durations = [i.total_duration_min for i in feasible]
    transfers = [i.transfers_count for i in feasible]
    carbons = [i.carbon_kg for i in feasible]

    min_f, max_f = min(fares), max(fares)
    min_d, max_d = min(durations), max(durations)
    max_t = max(transfers) or 1
    min_c, max_c = min(carbons), max(carbons)

    range_f = max_f - min_f or 1.0
    range_d = max_d - min_d or 1.0
    range_c = max_c - min_c or 1.0

    # 3. Weights configuration by priority
    # Objective weights sum to 1.0 (Lower cost/duration/transfers/carbon is better)
    if priority == "cheapest":
        w_fare, w_dur, w_trans, w_co2 = 0.60, 0.20, 0.10, 0.10
    elif priority == "fastest":
        w_fare, w_dur, w_trans, w_co2 = 0.20, 0.60, 0.10, 0.10
    elif priority == "fewest_transfers":
        w_fare, w_dur, w_trans, w_co2 = 0.25, 0.25, 0.40, 0.10
    elif priority == "eco":
        w_fare, w_dur, w_trans, w_co2 = 0.20, 0.20, 0.10, 0.50
    else:  # balanced
        w_fare, w_dur, w_trans, w_co2 = 0.35, 0.35, 0.20, 0.10

    # 4. Compute composite scores (0 to 100, where 100 is optimal)
    for itin in itineraries:
        if not itin.is_feasible:
            itin.score = 0.0
            itin.explanation = itin.feasibility_note
            continue

        norm_fare = (itin.total_fare - min_f) / range_f          # 0 = best, 1 = worst
        norm_dur = (itin.total_duration_min - min_d) / range_d   # 0 = best, 1 = worst
        norm_trans = itin.transfers_count / max_t                 # 0 = best, 1 = worst
        norm_co2 = (itin.carbon_kg - min_c) / range_c            # 0 = best, 1 = worst

        cost_penalty = (
            w_fare * norm_fare +
            w_dur * norm_dur +
            w_trans * norm_trans +
            w_co2 * norm_co2
        )
        base_score = round(max(0.0, 100.0 - (cost_penalty * 80.0)), 1)

        # Personalization affinity bonus
        personalization_bonus = 0.0
        if personalized_mode:
            has_preferred_mode = any(
                leg.transport_type.lower() == personalized_mode for leg in itin.legs
            )
            if has_preferred_mode:
                personalization_bonus = 8.0
                base_score = min(100.0, base_score + personalization_bonus)

        itin.score = base_score

        # Generate transparent explanation
        explanations = []
        if itin.total_fare == min_f:
            explanations.append(f"Lowest fare option at ₹{itin.total_fare:.0f}")
        if itin.total_duration_min == min_d:
            explanations.append(f"Fastest route ({itin.total_duration_min} mins)")
        if itin.transfers_count == 0:
            explanations.append("Direct journey with 0 transfers")
        if itin.carbon_kg == min_c:
            explanations.append(f"Lowest emissions ({itin.carbon_kg:.1f}kg CO2)")
        if personalization_bonus > 0:
            explanations.append(f"Matches your affinity for {personalized_mode.capitalize()}")

        if not explanations:
            explanations.append(
                f"Balanced option: {itin.transfers_count} transfer(s), ₹{itin.total_fare:.0f}, {itin.total_duration_min}m"
            )

        itin.explanation = " • ".join(explanations)

    # 5. Sort: feasible options first by score descending, infeasible options last
    ranked = sorted(
        itineraries,
        key=lambda i: (1 if i.is_feasible else 0, i.score),
        reverse=True,
    )

    # Assign top tags
    if ranked and ranked[0].is_feasible:
        ranked[0].recommendation_tag = (
            "Recommended for You" if personalized_mode else "Top Recommendation"
        )

    return (ranked, recommendation_basis)
