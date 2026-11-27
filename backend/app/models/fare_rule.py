"""Fare rule model — pricing logic per route, operator and vehicle type."""

from datetime import datetime, timezone
from sqlalchemy import Integer, String, Float, DateTime, Boolean, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class FareRule(Base):
    __tablename__ = "fare_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    route_id: Mapped[int] = mapped_column(ForeignKey("routes.id"), nullable=False)
    transport_type: Mapped[str] = mapped_column(String(20), nullable=False)  # bus, cab, train
    vehicle_class: Mapped[str] = mapped_column(String(50), nullable=False)   # AC, Sleeper, Sedan, 3A, etc.
    rate_per_km: Mapped[float] = mapped_column(Float, nullable=False)
    base_fare: Mapped[float] = mapped_column(Float, default=0.0)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    route = relationship("Route", back_populates="fare_rules")
