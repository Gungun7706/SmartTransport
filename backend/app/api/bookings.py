"""
Bookings router — Phase 3: Full booking lifecycle.

Lifecycle: pending → confirmed → completed / cancelled
Payment:   unpaid → pending → paid → refunded / failed

Features:
- Duplicate submission prevention via idempotency keys
- Server-side fare computation (never trust frontend prices)
- Cancellation with reason tracking and auto-refund
- Booking status transitions with validation
- Notification dispatch on booking events
"""

import uuid
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.booking import Booking
from app.models.payment import Payment
from app.schemas.booking import (
    BookingCreate,
    BookingResponse,
    BookingListResponse,
    BookingCancelRequest,
    PaymentOrderCreate,
    PaymentOrderResponse,
    PaymentVerifyRequest,
)
from app.services.routing import estimate_route
from app.services.transport import compute_fare_server_side
from app.services.payment import (
    create_payment_order,
    process_test_payment,
    process_refund,
)
from app.services.notification import (
    send_booking_confirmation,
    send_booking_cancellation,
    send_payment_confirmation,
    send_refund_notification,
)
from app.api.transport import _fallback_route

logger = logging.getLogger("smarttransport.bookings")
router = APIRouter(prefix="/bookings", tags=["Bookings"])


def _booking_to_response(booking: Booking) -> BookingResponse:
    """Convert a Booking ORM instance to a BookingResponse, including payment info."""
    data = {
        "id": booking.id,
        "booking_ref": booking.booking_ref,
        "origin": booking.origin,
        "destination": booking.destination,
        "distance_km": booking.distance_km,
        "transport_type": booking.transport_type,
        "operator_name": booking.operator_name,
        "vehicle_class": booking.vehicle_class,
        "departure_time": booking.departure_time,
        "arrival_time": booking.arrival_time,
        "duration_display": booking.duration_display,
        "fare": booking.fare,
        "passengers": booking.passengers,
        "travel_date": booking.travel_date,
        "return_date": booking.return_date,
        "status": booking.status,
        "payment_status": booking.payment_status,
        "is_demo": booking.is_demo,
        "cancellation_reason": booking.cancellation_reason,
        "cancelled_at": booking.cancelled_at,
        "completed_at": booking.completed_at,
        "created_at": booking.created_at,
        "payment_id": booking.payment.payment_id if booking.payment else None,
    }
    return BookingResponse(**data)


@router.post(
    "",
    response_model=BookingResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new transport booking",
)
async def create_booking(
    data: BookingCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Create a new booking associated with the authenticated user.
    Server computes the authoritative fare from verified distance and fare rules.
    Supports idempotency key to prevent duplicate submissions.
    """
    # 0. Check idempotency key for duplicate prevention
    if data.idempotency_key:
        stmt = select(Booking).where(
            Booking.booking_ref.like(f"ST-%"),
            Booking.user_id == current_user.id,
            Booking.notes.contains(f"idem:{data.idempotency_key}"),
        )
        existing = (await db.execute(stmt)).scalar_one_or_none()
        if existing:
            logger.info(
                "Duplicate booking blocked by idempotency key: %s → %s",
                data.idempotency_key, existing.booking_ref,
            )
            return _booking_to_response(existing)

    # 1. Validate travel date
    try:
        travel_dt = datetime.strptime(data.travel_date, "%Y-%m-%d")
        if travel_dt.date() < datetime.now(timezone.utc).date():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Travel date cannot be in the past",
            )
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid travel date format. Use YYYY-MM-DD",
        )

    if data.return_date:
        try:
            return_dt = datetime.strptime(data.return_date, "%Y-%m-%d")
            if return_dt.date() < travel_dt.date():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Return date must be after departure date",
                )
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid return date format. Use YYYY-MM-DD",
            )

    # 2. Resolve distance
    route = await estimate_route(data.origin, data.destination)
    if not route:
        route = _fallback_route(data.origin, data.destination)

    distance_km = route["distance_km"]

    # 3. Compute canonical server-side fare
    unit_fare = compute_fare_server_side(
        transport_type=data.transport_type.lower(),
        vehicle_class=data.vehicle_class,
        distance_km=distance_km,
    )
    total_fare = round(unit_fare * data.passengers, 2)
    if data.return_date:
        total_fare = round(total_fare * 2, 2)

    # 4. Generate unique booking reference
    booking_ref = f"ST-{uuid.uuid4().hex[:8].upper()}"

    # 5. Store idempotency key in notes if provided
    notes = None
    if data.idempotency_key:
        notes = f"idem:{data.idempotency_key}"

    booking = Booking(
        booking_ref=booking_ref,
        user_id=current_user.id,
        origin=data.origin.strip(),
        destination=data.destination.strip(),
        distance_km=distance_km,
        transport_type=data.transport_type.lower(),
        operator_name=data.operator_name.strip(),
        vehicle_class=data.vehicle_class.strip(),
        departure_time=data.departure_time,
        arrival_time=data.arrival_time,
        duration_display=data.duration_display or route.get("duration_display", "Direct"),
        fare=total_fare,
        passengers=data.passengers,
        travel_date=data.travel_date,
        return_date=data.return_date,
        status="pending",  # Phase 3: starts as pending
        payment_status="unpaid",
        is_demo=True,
        notes=notes,
    )

    db.add(booking)
    await db.flush()
    await db.refresh(booking)

    logger.info(
        "Booking created: ref=%s user=%s type=%s fare=₹%.2f status=pending",
        booking.booking_ref,
        current_user.email,
        booking.transport_type,
        booking.fare,
    )

    return _booking_to_response(booking)


@router.get(
    "",
    response_model=BookingListResponse,
    summary="List all bookings for current user",
)
async def list_user_bookings(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Retrieve all bookings made by the authenticated user, ordered newest first.
    """
    stmt = (
        select(Booking)
        .where(Booking.user_id == current_user.id)
        .order_by(Booking.created_at.desc())
    )
    result = await db.execute(stmt)
    bookings = result.scalars().all()

    return BookingListResponse(
        bookings=[_booking_to_response(b) for b in bookings],
        total=len(bookings),
    )


@router.get(
    "/{booking_ref}",
    response_model=BookingResponse,
    summary="Get details of a specific booking",
)
async def get_booking_details(
    booking_ref: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Retrieve details for a single booking belonging to the authenticated user.
    """
    stmt = select(Booking).where(
        Booking.booking_ref == booking_ref,
        Booking.user_id == current_user.id,
    )
    result = await db.execute(stmt)
    booking = result.scalar_one_or_none()

    if not booking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found or access denied",
        )

    return _booking_to_response(booking)


@router.patch(
    "/{booking_ref}/cancel",
    response_model=BookingResponse,
    summary="Cancel a booking",
)
async def cancel_booking(
    booking_ref: str,
    cancel_data: BookingCancelRequest = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Cancel an existing booking with optional reason.
    Automatically processes refund if payment was made.
    """
    stmt = select(Booking).where(
        Booking.booking_ref == booking_ref,
        Booking.user_id == current_user.id,
    )
    result = await db.execute(stmt)
    booking = result.scalar_one_or_none()

    if not booking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found or access denied",
        )

    if booking.status == "cancelled":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Booking is already cancelled",
        )

    if booking.status == "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot cancel a completed booking",
        )

    # Update booking status
    booking.status = "cancelled"
    booking.cancelled_at = datetime.now(timezone.utc)
    if cancel_data and cancel_data.reason:
        booking.cancellation_reason = cancel_data.reason

    # Auto-refund if payment was made
    if booking.payment_status == "paid" and booking.payment:
        try:
            await process_refund(
                db, booking.payment,
                reason=booking.cancellation_reason or "Booking cancelled by user"
            )
            # Send refund notification
            await send_refund_notification(db, booking, current_user, booking.fare)
        except Exception as e:
            logger.error("Refund processing failed for %s: %s", booking_ref, e)

    # Send cancellation notification
    await send_booking_cancellation(db, booking, current_user)

    await db.flush()
    await db.refresh(booking)

    logger.info(
        "Booking cancelled: ref=%s user=%s reason=%s",
        booking_ref, current_user.email, booking.cancellation_reason,
    )
    return _booking_to_response(booking)


# ── Payment Endpoints ──

@router.post(
    "/{booking_ref}/pay",
    response_model=PaymentOrderResponse,
    summary="Create payment order for a booking",
)
async def create_booking_payment(
    booking_ref: str,
    pay_data: PaymentOrderCreate = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Create a server-side payment order for a booking.
    Returns the payment details for the client to process via the (test) gateway.
    """
    stmt = select(Booking).where(
        Booking.booking_ref == booking_ref,
        Booking.user_id == current_user.id,
    )
    result = await db.execute(stmt)
    booking = result.scalar_one_or_none()

    if not booking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found or access denied",
        )

    if booking.status == "cancelled":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot pay for a cancelled booking",
        )

    if booking.payment_status == "paid":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Booking is already paid",
        )

    idempotency_key = pay_data.idempotency_key if pay_data else None
    payment = await create_payment_order(db, booking, idempotency_key)

    return PaymentOrderResponse(
        payment_id=payment.payment_id,
        booking_ref=booking.booking_ref,
        amount=payment.amount,
        currency=payment.currency,
        status=payment.status,
        gateway=payment.gateway,
        gateway_order_id=payment.gateway_order_id,
        created_at=payment.created_at,
    )


@router.post(
    "/{booking_ref}/pay/verify",
    response_model=BookingResponse,
    summary="Verify payment and confirm booking (test mode)",
)
async def verify_payment(
    booking_ref: str,
    verify_data: PaymentVerifyRequest = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Verify payment completion and confirm the booking.
    In test mode, this simulates successful payment processing.
    
    ⚠️  Never trust frontend payment-success — server always verifies.
    """
    stmt = select(Booking).where(
        Booking.booking_ref == booking_ref,
        Booking.user_id == current_user.id,
    )
    result = await db.execute(stmt)
    booking = result.scalar_one_or_none()

    if not booking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found or access denied",
        )

    if booking.payment_status == "paid":
        return _booking_to_response(booking)

    # Find the payment record
    stmt = select(Payment).where(
        Payment.booking_id == booking.id,
        Payment.status == "pending",
    )
    payment = (await db.execute(stmt)).scalar_one_or_none()

    if not payment:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No pending payment found for this booking. Create a payment order first.",
        )

    # Process the test payment (simulate success)
    payment = await process_test_payment(db, payment, simulate_success=True)

    # Send notifications
    await send_payment_confirmation(db, booking, current_user, payment.amount)
    await send_booking_confirmation(db, booking, current_user)

    await db.flush()
    await db.refresh(booking)

    return _booking_to_response(booking)


@router.post(
    "/{booking_ref}/quick-confirm",
    response_model=BookingResponse,
    summary="Quick confirm booking with simulated payment (test mode)",
)
async def quick_confirm_booking(
    booking_ref: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    One-step booking confirmation: creates payment order, simulates payment,
    and confirms booking. Useful for demo/test flows.
    """
    stmt = select(Booking).where(
        Booking.booking_ref == booking_ref,
        Booking.user_id == current_user.id,
    )
    result = await db.execute(stmt)
    booking = result.scalar_one_or_none()

    if not booking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found or access denied",
        )

    if booking.status == "confirmed" and booking.payment_status == "paid":
        return _booking_to_response(booking)

    if booking.status == "cancelled":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot confirm a cancelled booking",
        )

    # Create payment order
    payment = await create_payment_order(db, booking)
    # Simulate payment success
    payment = await process_test_payment(db, payment, simulate_success=True)

    # Send notifications
    await send_payment_confirmation(db, booking, current_user, payment.amount)
    await send_booking_confirmation(db, booking, current_user)

    await db.flush()
    await db.refresh(booking)

    logger.info(
        "Quick-confirmed booking: ref=%s user=%s", booking.booking_ref, current_user.email
    )

    return _booking_to_response(booking)
