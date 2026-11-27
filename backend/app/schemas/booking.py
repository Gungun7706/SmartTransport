"""Pydantic schemas for bookings — Phase 3 lifecycle."""

from datetime import datetime
from pydantic import BaseModel, Field


class BookingCreate(BaseModel):
    """
    Frontend sends the option_id from the search results.
    The server re-computes the fare from its own data — never trusts
    the frontend-supplied price.
    """
    origin: str = Field(min_length=1, max_length=200)
    destination: str = Field(min_length=1, max_length=200)
    travel_date: str = Field(min_length=10, max_length=10)
    return_date: str | None = None
    passengers: int = Field(ge=1, le=10, default=1)
    transport_type: str = Field(min_length=1, max_length=20)
    operator_name: str = Field(min_length=1, max_length=200)
    vehicle_class: str = Field(min_length=1, max_length=50)
    departure_time: str | None = None
    arrival_time: str | None = None
    duration_display: str | None = None
    # Idempotency key for preventing duplicate submissions
    idempotency_key: str | None = None


class BookingCancelRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class BookingResponse(BaseModel):
    id: int
    booking_ref: str
    origin: str
    destination: str
    distance_km: float
    transport_type: str
    operator_name: str
    vehicle_class: str
    departure_time: str | None
    arrival_time: str | None
    duration_display: str | None
    fare: float
    passengers: int
    travel_date: str
    return_date: str | None
    status: str
    payment_status: str = "unpaid"
    is_demo: bool
    cancellation_reason: str | None = None
    cancelled_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime
    # Payment info (if exists)
    payment_id: str | None = None

    model_config = {"from_attributes": True}


class BookingListResponse(BaseModel):
    bookings: list[BookingResponse]
    total: int


class PaymentOrderCreate(BaseModel):
    """Server creates the payment order — client confirms receipt after gateway redirect."""
    booking_ref: str
    idempotency_key: str | None = None


class PaymentOrderResponse(BaseModel):
    payment_id: str
    booking_ref: str
    amount: float
    currency: str
    status: str
    gateway: str
    gateway_order_id: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class PaymentWebhookPayload(BaseModel):
    """Simulated webhook payload from test payment gateway."""
    payment_id: str
    gateway_order_id: str
    gateway_payment_id: str
    gateway_signature: str
    status: str  # paid, failed
    amount: float


class PaymentVerifyRequest(BaseModel):
    """Client sends back the gateway payment details for server verification."""
    payment_id: str
    gateway_payment_id: str
    gateway_signature: str

