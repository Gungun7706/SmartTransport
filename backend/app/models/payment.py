"""Payment model — tracks payment orders, webhook events, and refund states.

⚠️  TEST MODE ONLY: No real payment gateway is connected.
All payment processing is simulated for demonstration.
"""

from datetime import datetime, timezone
from sqlalchemy import Integer, String, Float, DateTime, ForeignKey, Text, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    payment_id: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey("bookings.id"), nullable=False)
    
    # Amount
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    
    # Status: pending → paid → refunded / failed
    status: Mapped[str] = mapped_column(String(20), default="pending")
    
    # Gateway details (simulated)
    gateway: Mapped[str] = mapped_column(String(30), default="test_gateway")
    gateway_order_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    gateway_payment_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    gateway_signature: Mapped[str | None] = mapped_column(String(200), nullable=True)
    
    # Refund info
    refund_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    refund_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    refund_reason: Mapped[str | None] = mapped_column(String(200), nullable=True)
    
    # Webhook tracking
    webhook_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    webhook_payload: Mapped[str | None] = mapped_column(Text, nullable=True)
    
    # Idempotency key to prevent duplicate payments
    idempotency_key: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, onupdate=lambda: datetime.now(timezone.utc)
    )
    
    # Relationships
    booking = relationship("Booking", back_populates="payment")
