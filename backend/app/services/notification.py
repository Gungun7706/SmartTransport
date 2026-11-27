"""
Notification service — sends booking confirmations, cancellations, and payment alerts.

⚠️  DEVELOPMENT MODE: Notifications are logged to console/file instead
of being sent via a real email/SMS provider. This provides clear
dev-mode behavior while demonstrating the notification pipeline.
"""

import logging
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Notification
from app.models.booking import Booking
from app.models.user import User

logger = logging.getLogger("smarttransport.notifications")


async def send_booking_confirmation(
    db: AsyncSession, booking: Booking, user: User
) -> Notification:
    """Send a booking confirmation notification (dev mode: logged only)."""
    subject = f"Booking Confirmed — {booking.booking_ref}"
    body = f"""Dear {user.full_name},

Your booking has been confirmed!

📋 Booking Reference: {booking.booking_ref}
🗺️  Route: {booking.origin} → {booking.destination}
🚐 Transport: {booking.operator_name} ({booking.vehicle_class})
📅 Date: {booking.travel_date}
👥 Passengers: {booking.passengers}
💰 Fare: ₹{booking.fare:.2f}

Status: {booking.status.upper()}
Payment: {booking.payment_status.upper()}

⚠️  This is a DEMO notification. No real email was sent.

Thank you for choosing SmartTransport!
"""

    notification = Notification(
        booking_id=booking.id,
        user_id=user.id,
        notification_type="booking_confirmed",
        channel="email",
        recipient=user.email,
        subject=subject,
        body=body,
        status="sent",  # In dev mode, mark as sent immediately
        is_dev_mode=True,
        sent_at=datetime.now(timezone.utc),
    )
    db.add(notification)
    await db.flush()

    logger.info(
        "📧 [DEV] Booking confirmation sent to %s for %s",
        user.email, booking.booking_ref,
    )
    logger.debug("Subject: %s\n%s", subject, body)

    return notification


async def send_booking_cancellation(
    db: AsyncSession, booking: Booking, user: User
) -> Notification:
    """Send a booking cancellation notification (dev mode: logged only)."""
    subject = f"Booking Cancelled — {booking.booking_ref}"
    body = f"""Dear {user.full_name},

Your booking has been cancelled.

📋 Booking Reference: {booking.booking_ref}
🗺️  Route: {booking.origin} → {booking.destination}
📅 Date: {booking.travel_date}
❌ Reason: {booking.cancellation_reason or 'No reason provided'}

{f'💰 Refund of ₹{booking.fare:.2f} will be processed.' if booking.payment_status == 'paid' else ''}

⚠️  This is a DEMO notification. No real email was sent.

If you have questions, contact SmartTransport support.
"""

    notification = Notification(
        booking_id=booking.id,
        user_id=user.id,
        notification_type="booking_cancelled",
        channel="email",
        recipient=user.email,
        subject=subject,
        body=body,
        status="sent",
        is_dev_mode=True,
        sent_at=datetime.now(timezone.utc),
    )
    db.add(notification)
    await db.flush()

    logger.info(
        "📧 [DEV] Cancellation notification sent to %s for %s",
        user.email, booking.booking_ref,
    )

    return notification


async def send_payment_confirmation(
    db: AsyncSession, booking: Booking, user: User, amount: float
) -> Notification:
    """Send a payment confirmation notification (dev mode: logged only)."""
    subject = f"Payment Received — {booking.booking_ref}"
    body = f"""Dear {user.full_name},

Payment received successfully!

📋 Booking: {booking.booking_ref}
💳 Amount: ₹{amount:.2f}
✅ Payment Status: PAID

Your booking is now fully confirmed.

⚠️  This is a DEMO notification. No real payment or email was processed.
"""

    notification = Notification(
        booking_id=booking.id,
        user_id=user.id,
        notification_type="payment_received",
        channel="email",
        recipient=user.email,
        subject=subject,
        body=body,
        status="sent",
        is_dev_mode=True,
        sent_at=datetime.now(timezone.utc),
    )
    db.add(notification)
    await db.flush()

    logger.info(
        "📧 [DEV] Payment confirmation sent to %s for %s — ₹%.2f",
        user.email, booking.booking_ref, amount,
    )

    return notification


async def send_refund_notification(
    db: AsyncSession, booking: Booking, user: User, refund_amount: float
) -> Notification:
    """Send a refund notification (dev mode: logged only)."""
    subject = f"Refund Processed — {booking.booking_ref}"
    body = f"""Dear {user.full_name},

A refund has been processed for your cancelled booking.

📋 Booking: {booking.booking_ref}
💰 Refund Amount: ₹{refund_amount:.2f}
📅 Refund will appear in 5-7 business days (simulated).

⚠️  This is a DEMO notification. No real refund or email was processed.
"""

    notification = Notification(
        booking_id=booking.id,
        user_id=user.id,
        notification_type="payment_refunded",
        channel="email",
        recipient=user.email,
        subject=subject,
        body=body,
        status="sent",
        is_dev_mode=True,
        sent_at=datetime.now(timezone.utc),
    )
    db.add(notification)
    await db.flush()

    logger.info(
        "📧 [DEV] Refund notification sent to %s for %s — ₹%.2f",
        user.email, booking.booking_ref, refund_amount,
    )

    return notification
