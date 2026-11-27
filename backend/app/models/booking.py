"""Booking model — persistent booking records in database.

Lifecycle: pending → confirmed → completed / cancelled
Payment:   pending → paid → refunded / failed
"""

from datetime import datetime, timezone
from sqlalchemy import Integer, String, Float, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Booking(Base):
    __tablename__ = "bookings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    booking_ref: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)

    # Route info
    origin: Mapped[str] = mapped_column(String(200), nullable=False)
    destination: Mapped[str] = mapped_column(String(200), nullable=False)
    distance_km: Mapped[float] = mapped_column(Float, nullable=False)

    # Transport info
    transport_type: Mapped[str] = mapped_column(String(20), nullable=False)  # bus, cab, train
    operator_name: Mapped[str] = mapped_column(String(200), nullable=False)
    vehicle_class: Mapped[str] = mapped_column(String(50), nullable=False)
    departure_time: Mapped[str | None] = mapped_column(String(10), nullable=True)
    arrival_time: Mapped[str | None] = mapped_column(String(10), nullable=True)
    duration_display: Mapped[str | None] = mapped_column(String(20), nullable=True)

    # Fare (computed server-side, never trusted from frontend)
    fare: Mapped[float] = mapped_column(Float, nullable=False)
    passengers: Mapped[int] = mapped_column(Integer, default=1)

    # Travel date
    travel_date: Mapped[str] = mapped_column(String(12), nullable=False)
    return_date: Mapped[str | None] = mapped_column(String(12), nullable=True)

    # Booking status: pending, confirmed, cancelled, completed
    status: Mapped[str] = mapped_column(String(20), default="pending")
    # Payment status: unpaid, pending, paid, refunded, failed
    payment_status: Mapped[str] = mapped_column(String(20), default="unpaid")

    is_demo: Mapped[bool] = mapped_column(
        default=True,
        doc="True for demo/mock inventory bookings; false for verified live inventory"
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Cancellation tracking
    cancellation_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Completion tracking
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, onupdate=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    user = relationship("User", back_populates="bookings")
    payment = relationship("Payment", back_populates="booking", uselist=False, lazy="selectin")
    notifications = relationship("Notification", back_populates="booking", lazy="selectin")
    driver_locations = relationship("DriverLocation", back_populates="booking", lazy="selectin")
