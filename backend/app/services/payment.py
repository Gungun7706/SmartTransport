"""
Payment gateway service — TEST MODE ONLY.

⚠️  This is a SIMULATED payment gateway for demonstration.
No real payment processing occurs. No card details are stored.
All payment operations are simulated with test data.

Architecture:
- Server creates payment order → returns order_id to frontend
- Frontend "processes" payment (simulated) → returns gateway response
- Server verifies webhook/callback signature → updates booking status
- Never trust frontend payment-success message — always verify server-side
"""

import uuid
import hmac
import hashlib
import logging
import json
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.payment import Payment
from app.models.booking import Booking
from app.core.config import get_settings

logger = logging.getLogger("smarttransport.payments")
settings = get_settings()

# Test mode webhook secret (in production, this comes from the payment gateway)
WEBHOOK_SECRET = "test_webhook_secret_smarttransport_2026"


def generate_payment_id() -> str:
    """Generate a unique test payment ID."""
    return f"pay_test_{uuid.uuid4().hex[:16]}"


def generate_gateway_order_id() -> str:
    """Generate a simulated gateway order ID."""
    return f"order_test_{uuid.uuid4().hex[:12]}"


def generate_gateway_payment_id() -> str:
    """Generate a simulated gateway payment confirmation ID."""
    return f"gpay_test_{uuid.uuid4().hex[:12]}"


def generate_webhook_signature(payment_id: str, order_id: str, amount: float) -> str:
    """
    Generate a HMAC signature for webhook verification.
    In production, this would come from the payment gateway.
    """
    message = f"{payment_id}|{order_id}|{amount}"
    return hmac.new(
        WEBHOOK_SECRET.encode(), message.encode(), hashlib.sha256
    ).hexdigest()


def verify_webhook_signature(
    payment_id: str, order_id: str, amount: float, signature: str
) -> bool:
    """Verify that a webhook signature is authentic."""
    expected = generate_webhook_signature(payment_id, order_id, amount)
    return hmac.compare_digest(expected, signature)


async def create_payment_order(
    db: AsyncSession, booking: Booking, idempotency_key: str | None = None
) -> Payment:
    """
    Create a server-side payment order for a booking.
    Returns the payment record with gateway order ID.
    """
    # Check for existing payment with same idempotency key
    if idempotency_key:
        stmt = select(Payment).where(Payment.idempotency_key == idempotency_key)
        existing = (await db.execute(stmt)).scalar_one_or_none()
        if existing:
            logger.info(
                "Duplicate payment order blocked by idempotency key: %s", idempotency_key
            )
            return existing

    # Check for existing pending payment on this booking
    stmt = select(Payment).where(
        Payment.booking_id == booking.id,
        Payment.status == "pending",
    )
    existing_pending = (await db.execute(stmt)).scalar_one_or_none()
    if existing_pending:
        logger.info(
            "Reusing existing pending payment: %s for booking: %s",
            existing_pending.payment_id, booking.booking_ref,
        )
        return existing_pending

    payment = Payment(
        payment_id=generate_payment_id(),
        booking_id=booking.id,
        amount=booking.fare,
        currency="INR",
        status="pending",
        gateway="test_gateway",
        gateway_order_id=generate_gateway_order_id(),
        idempotency_key=idempotency_key,
    )
    db.add(payment)
    await db.flush()
    await db.refresh(payment)

    # Update booking payment status
    booking.payment_status = "pending"
    await db.flush()

    logger.info(
        "Payment order created: %s for booking %s amount ₹%.2f",
        payment.payment_id, booking.booking_ref, payment.amount,
    )
    return payment


async def process_test_payment(
    db: AsyncSession, payment: Payment, simulate_success: bool = True
) -> Payment:
    """
    Simulate payment processing in test mode.
    In production, this would be handled by gateway webhook.
    
    ⚠️  TEST MODE: Automatically generates a simulated payment result.
    """
    gateway_payment_id = generate_gateway_payment_id()
    
    if simulate_success:
        # Generate verification signature
        signature = generate_webhook_signature(
            payment.payment_id, payment.gateway_order_id, payment.amount
        )
        payment.status = "paid"
        payment.gateway_payment_id = gateway_payment_id
        payment.gateway_signature = signature
        payment.webhook_verified = True
        payment.webhook_payload = json.dumps({
            "event": "payment.captured",
            "payment_id": payment.payment_id,
            "gateway_payment_id": gateway_payment_id,
            "amount": payment.amount,
            "status": "paid",
            "test_mode": True,
        })

        # Update booking status
        booking = payment.booking
        booking.status = "confirmed"
        booking.payment_status = "paid"

        logger.info(
            "✅ TEST payment SUCCESS: %s → booking %s confirmed",
            payment.payment_id, booking.booking_ref,
        )
    else:
        payment.status = "failed"
        payment.gateway_payment_id = gateway_payment_id
        payment.webhook_payload = json.dumps({
            "event": "payment.failed",
            "payment_id": payment.payment_id,
            "gateway_payment_id": gateway_payment_id,
            "amount": payment.amount,
            "status": "failed",
            "test_mode": True,
        })

        # Update booking
        booking = payment.booking
        booking.payment_status = "failed"

        logger.info(
            "❌ TEST payment FAILED: %s → booking %s",
            payment.payment_id, booking.booking_ref,
        )

    payment.updated_at = datetime.now(timezone.utc)
    await db.flush()
    await db.refresh(payment)
    return payment


async def process_refund(
    db: AsyncSession, payment: Payment, reason: str = "Booking cancelled"
) -> Payment:
    """
    Process a refund for a paid payment.
    
    ⚠️  TEST MODE: No actual refund is processed.
    """
    if payment.status != "paid":
        raise ValueError(f"Cannot refund payment in status: {payment.status}")

    payment.status = "refunded"
    payment.refund_id = f"rfnd_test_{uuid.uuid4().hex[:12]}"
    payment.refund_amount = payment.amount
    payment.refund_reason = reason
    payment.updated_at = datetime.now(timezone.utc)

    # Update booking
    booking = payment.booking
    booking.payment_status = "refunded"

    await db.flush()
    await db.refresh(payment)

    logger.info(
        "💰 TEST refund processed: %s → ₹%.2f for booking %s (reason: %s)",
        payment.refund_id, payment.refund_amount, booking.booking_ref, reason,
    )
    return payment
