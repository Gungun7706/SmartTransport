"""Notification model — booking confirmation, cancellation, and payment notifications.

⚠️  DEV MODE: Notifications are logged to console/file rather than sent via
real email/SMS provider. Clear development-mode behavior.
"""

from datetime import datetime, timezone
from sqlalchemy import Integer, String, DateTime, Boolean, Text, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    booking_id: Mapped[int | None] = mapped_column(ForeignKey("bookings.id"), nullable=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    
    # Notification type: booking_confirmed, booking_cancelled, payment_received, payment_refunded
    notification_type: Mapped[str] = mapped_column(String(50), nullable=False)
    
    # Channel: email, sms, in_app
    channel: Mapped[str] = mapped_column(String(20), default="email")
    
    # Recipient info
    recipient: Mapped[str] = mapped_column(String(255), nullable=False)
    subject: Mapped[str | None] = mapped_column(String(255), nullable=True)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    
    # Status: queued → sent → failed
    status: Mapped[str] = mapped_column(String(20), default="queued")
    is_dev_mode: Mapped[bool] = mapped_column(Boolean, default=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    
    # Relationships
    booking = relationship("Booking", back_populates="notifications")
    user = relationship("User", back_populates="notifications")
