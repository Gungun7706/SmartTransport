"""Operator model — transport service providers (bus companies, cab fleets, railways)."""

from datetime import datetime, timezone
from sqlalchemy import Integer, String, DateTime, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Operator(Base):
    __tablename__ = "operators"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    transport_type: Mapped[str] = mapped_column(String(20), nullable=False)  # bus, cab, train
    rating: Mapped[str | None] = mapped_column(String(5), nullable=True)  # e.g. "4.5"
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    vehicles = relationship("Vehicle", back_populates="operator", lazy="selectin")
    schedules = relationship("Schedule", back_populates="operator", lazy="selectin")
