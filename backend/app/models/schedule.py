"""Schedule model — departure/arrival times for specific routes and operators."""

from datetime import datetime, timezone
from sqlalchemy import Integer, String, DateTime, Boolean, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Schedule(Base):
    __tablename__ = "schedules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    route_id: Mapped[int] = mapped_column(ForeignKey("routes.id"), nullable=False)
    operator_id: Mapped[int] = mapped_column(ForeignKey("operators.id"), nullable=False)
    departure_time: Mapped[str] = mapped_column(String(10), nullable=False)  # "06:30"
    arrival_time: Mapped[str] = mapped_column(String(10), nullable=False)    # "12:45"
    duration_display: Mapped[str] = mapped_column(String(20), nullable=False)  # "6h 15m"
    seats_total: Mapped[int] = mapped_column(Integer, default=40)
    seats_available: Mapped[int] = mapped_column(Integer, default=40)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    route = relationship("Route", back_populates="schedules")
    operator = relationship("Operator", back_populates="schedules")
