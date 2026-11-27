"""Vehicle model — buses, cabs, trains owned by operators."""

from datetime import datetime, timezone
from sqlalchemy import Integer, String, DateTime, Boolean, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Vehicle(Base):
    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    operator_id: Mapped[int] = mapped_column(ForeignKey("operators.id"), nullable=False)
    vehicle_type: Mapped[str] = mapped_column(String(50), nullable=False)  # AC, Non-AC, Sleeper, Volvo, Mini, Sedan, SUV, SL, 3A, etc.
    capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=40)
    amenities: Mapped[str | None] = mapped_column(String(500), nullable=True)  # JSON-encoded list
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    operator = relationship("Operator", back_populates="vehicles")
