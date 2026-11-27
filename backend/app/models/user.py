"""User model — registration, authentication, profile."""

from datetime import datetime, timezone
from sqlalchemy import Integer, String, DateTime, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # Roles: user, admin
    role: Mapped[str] = mapped_column(String(20), default="user")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    # User Travel Preferences (Phase 4 personalization)
    preferred_transport: Mapped[str | None] = mapped_column(String(50), nullable=True, default=None)
    travel_priority: Mapped[str | None] = mapped_column(String(50), nullable=True, default="balanced")
    max_transfers: Mapped[int | None] = mapped_column(Integer, nullable=True, default=2)

    # Relationships
    bookings = relationship("Booking", back_populates="user", lazy="selectin")
    notifications = relationship("Notification", back_populates="user", lazy="selectin")

