"""
Admin API — Role-based dashboard for managing test operators, inventory,
schedules, fares, and bookings.

All endpoints require admin role authorization.
"""

import logging
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, update

from app.core.database import get_db
from app.core.security import get_admin_user
from app.models.user import User
from app.models.booking import Booking
from app.models.payment import Payment
from app.models.operator import Operator
from app.models.vehicle import Vehicle
from app.models.route import Route
from app.models.schedule import Schedule
from app.models.fare_rule import FareRule
from app.models.notification import Notification

from pydantic import BaseModel, Field
from datetime import datetime

logger = logging.getLogger("smarttransport.admin")
router = APIRouter(prefix="/admin", tags=["Admin"])


# ── Admin Schemas ──

class AdminStats(BaseModel):
    total_users: int
    total_bookings: int
    total_revenue: float
    pending_bookings: int
    confirmed_bookings: int
    cancelled_bookings: int
    total_payments: int
    paid_payments: int
    refunded_payments: int
    total_operators: int
    total_routes: int
    total_notifications: int


class OperatorCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    transport_type: str = Field(min_length=1, max_length=20)
    rating: str | None = None


class OperatorResponse(BaseModel):
    id: int
    name: str
    transport_type: str
    rating: str | None
    is_demo: bool
    created_at: datetime
    model_config = {"from_attributes": True}


class FareRuleCreate(BaseModel):
    route_id: int
    transport_type: str
    vehicle_class: str
    rate_per_km: float
    base_fare: float = 0.0


class FareRuleResponse(BaseModel):
    id: int
    route_id: int
    transport_type: str
    vehicle_class: str
    rate_per_km: float
    base_fare: float
    is_demo: bool
    model_config = {"from_attributes": True}


class BookingAdminResponse(BaseModel):
    id: int
    booking_ref: str
    user_email: str
    origin: str
    destination: str
    transport_type: str
    operator_name: str
    fare: float
    passengers: int
    travel_date: str
    status: str
    payment_status: str
    is_demo: bool
    created_at: datetime


class UserAdminResponse(BaseModel):
    id: int
    email: str
    full_name: str
    phone: str | None
    role: str
    is_active: bool
    booking_count: int
    created_at: datetime


class RouteResponse(BaseModel):
    id: int
    origin: str
    destination: str
    distance_km: float
    duration_min: int
    model_config = {"from_attributes": True}


class ScheduleCreate(BaseModel):
    operator_id: int
    route_id: int
    departure_time: str
    arrival_time: str
    days_of_week: str = "Mon,Tue,Wed,Thu,Fri,Sat,Sun"


# ── Dashboard Stats ──

@router.get("/stats", response_model=AdminStats, summary="Admin dashboard statistics")
async def get_admin_stats(
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    """Get aggregate dashboard statistics for admin overview."""
    # Users
    total_users = (await db.execute(select(func.count(User.id)))).scalar() or 0

    # Bookings
    total_bookings = (await db.execute(select(func.count(Booking.id)))).scalar() or 0
    pending_bookings = (await db.execute(
        select(func.count(Booking.id)).where(Booking.status == "pending")
    )).scalar() or 0
    confirmed_bookings = (await db.execute(
        select(func.count(Booking.id)).where(Booking.status == "confirmed")
    )).scalar() or 0
    cancelled_bookings = (await db.execute(
        select(func.count(Booking.id)).where(Booking.status == "cancelled")
    )).scalar() or 0

    # Revenue (from confirmed/paid bookings)
    total_revenue = (await db.execute(
        select(func.coalesce(func.sum(Booking.fare), 0.0)).where(
            Booking.payment_status == "paid"
        )
    )).scalar() or 0.0

    # Payments
    total_payments = (await db.execute(select(func.count(Payment.id)))).scalar() or 0
    paid_payments = (await db.execute(
        select(func.count(Payment.id)).where(Payment.status == "paid")
    )).scalar() or 0
    refunded_payments = (await db.execute(
        select(func.count(Payment.id)).where(Payment.status == "refunded")
    )).scalar() or 0

    # Operators & Routes
    total_operators = (await db.execute(select(func.count(Operator.id)))).scalar() or 0
    total_routes = (await db.execute(select(func.count(Route.id)))).scalar() or 0

    # Notifications
    total_notifications = (await db.execute(select(func.count(Notification.id)))).scalar() or 0

    return AdminStats(
        total_users=total_users,
        total_bookings=total_bookings,
        total_revenue=round(total_revenue, 2),
        pending_bookings=pending_bookings,
        confirmed_bookings=confirmed_bookings,
        cancelled_bookings=cancelled_bookings,
        total_payments=total_payments,
        paid_payments=paid_payments,
        refunded_payments=refunded_payments,
        total_operators=total_operators,
        total_routes=total_routes,
        total_notifications=total_notifications,
    )


# ── Users Management ──

@router.get("/users", summary="List all users")
async def list_users(
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    stmt = select(User).order_by(User.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(stmt)
    users = result.scalars().all()

    user_list = []
    for u in users:
        booking_count = (await db.execute(
            select(func.count(Booking.id)).where(Booking.user_id == u.id)
        )).scalar() or 0

        user_list.append(UserAdminResponse(
            id=u.id, email=u.email, full_name=u.full_name, phone=u.phone,
            role=u.role, is_active=u.is_active, booking_count=booking_count,
            created_at=u.created_at,
        ))

    return {"users": user_list, "total": len(user_list)}


@router.patch("/users/{user_id}/role", summary="Update user role")
async def update_user_role(
    user_id: int,
    role: str = Query(..., pattern="^(user|admin)$"),
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user.role = role
    await db.flush()
    await db.refresh(user)
    logger.info("Admin %s changed user %s role to %s", admin.email, user.email, role)
    return {"message": f"User {user.email} role updated to {role}", "role": role}


# ── Bookings Management ──

@router.get("/bookings", summary="List all bookings (admin view)")
async def list_all_bookings(
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
    status_filter: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    stmt = select(Booking).order_by(Booking.created_at.desc())
    if status_filter:
        stmt = stmt.where(Booking.status == status_filter)
    stmt = stmt.limit(limit).offset(offset)

    result = await db.execute(stmt)
    bookings = result.scalars().all()

    booking_list = []
    for b in bookings:
        user = (await db.execute(select(User).where(User.id == b.user_id))).scalar_one_or_none()
        booking_list.append(BookingAdminResponse(
            id=b.id, booking_ref=b.booking_ref,
            user_email=user.email if user else "unknown",
            origin=b.origin, destination=b.destination,
            transport_type=b.transport_type, operator_name=b.operator_name,
            fare=b.fare, passengers=b.passengers, travel_date=b.travel_date,
            status=b.status, payment_status=b.payment_status,
            is_demo=b.is_demo, created_at=b.created_at,
        ))

    total = (await db.execute(select(func.count(Booking.id)))).scalar() or 0
    return {"bookings": booking_list, "total": total}


@router.patch("/bookings/{booking_ref}/status", summary="Update booking status (admin)")
async def admin_update_booking_status(
    booking_ref: str,
    new_status: str = Query(..., pattern="^(pending|confirmed|cancelled|completed)$"),
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    booking = (await db.execute(
        select(Booking).where(Booking.booking_ref == booking_ref)
    )).scalar_one_or_none()

    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    old_status = booking.status
    booking.status = new_status
    if new_status == "completed":
        from datetime import timezone
        booking.completed_at = datetime.now(timezone.utc)
    elif new_status == "cancelled":
        from datetime import timezone
        booking.cancelled_at = datetime.now(timezone.utc)

    await db.flush()
    await db.refresh(booking)
    logger.info(
        "Admin %s updated booking %s status: %s → %s",
        admin.email, booking_ref, old_status, new_status,
    )
    return {"message": f"Booking {booking_ref} status updated to {new_status}"}


# ── Operators Management ──

@router.get("/operators", summary="List all operators")
async def list_operators(
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Operator).order_by(Operator.created_at.desc()))
    operators = result.scalars().all()
    return {"operators": [OperatorResponse.model_validate(o) for o in operators]}


@router.post("/operators", response_model=OperatorResponse, status_code=201, summary="Create operator")
async def create_operator(
    data: OperatorCreate,
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    op = Operator(
        name=data.name, transport_type=data.transport_type,
        rating=data.rating, is_demo=True,
    )
    db.add(op)
    await db.flush()
    await db.refresh(op)
    logger.info("Admin %s created operator: %s", admin.email, data.name)
    return OperatorResponse.model_validate(op)


@router.delete("/operators/{operator_id}", summary="Delete operator")
async def delete_operator(
    operator_id: int,
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    op = (await db.execute(select(Operator).where(Operator.id == operator_id))).scalar_one_or_none()
    if not op:
        raise HTTPException(status_code=404, detail="Operator not found")
    await db.delete(op)
    await db.flush()
    logger.info("Admin %s deleted operator: %s", admin.email, op.name)
    return {"message": f"Operator {op.name} deleted"}


# ── Routes Management ──

@router.get("/routes", summary="List all routes")
async def list_routes(
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Route))
    routes = result.scalars().all()
    return {"routes": [RouteResponse.model_validate(r) for r in routes]}


# ── Fare Rules ──

@router.get("/fare-rules", summary="List all fare rules")
async def list_fare_rules(
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(FareRule))
    rules = result.scalars().all()
    return {"fare_rules": [FareRuleResponse.model_validate(r) for r in rules]}


@router.post("/fare-rules", response_model=FareRuleResponse, status_code=201, summary="Create fare rule")
async def create_fare_rule(
    data: FareRuleCreate,
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    route = (await db.execute(select(Route).where(Route.id == data.route_id))).scalar_one_or_none()
    if not route:
        raise HTTPException(status_code=404, detail="Route not found")

    rule = FareRule(
        route_id=data.route_id, transport_type=data.transport_type,
        vehicle_class=data.vehicle_class, rate_per_km=data.rate_per_km,
        base_fare=data.base_fare, is_demo=True,
    )
    db.add(rule)
    await db.flush()
    await db.refresh(rule)
    logger.info("Admin %s created fare rule: %s/%s on route %d", admin.email, data.transport_type, data.vehicle_class, data.route_id)
    return FareRuleResponse.model_validate(rule)


@router.delete("/fare-rules/{rule_id}", summary="Delete fare rule")
async def delete_fare_rule(
    rule_id: int,
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    rule = (await db.execute(select(FareRule).where(FareRule.id == rule_id))).scalar_one_or_none()
    if not rule:
        raise HTTPException(status_code=404, detail="Fare rule not found")
    await db.delete(rule)
    await db.flush()
    return {"message": f"Fare rule {rule_id} deleted"}


# ── Notifications Log ──

@router.get("/notifications", summary="View all notifications (dev mode log)")
async def list_notifications(
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
    limit: int = Query(50, ge=1, le=200),
):
    result = await db.execute(
        select(Notification).order_by(Notification.created_at.desc()).limit(limit)
    )
    notifications = result.scalars().all()

    return {"notifications": [{
        "id": n.id,
        "booking_id": n.booking_id,
        "user_id": n.user_id,
        "type": n.notification_type,
        "channel": n.channel,
        "recipient": n.recipient,
        "subject": n.subject,
        "status": n.status,
        "is_dev_mode": n.is_dev_mode,
        "created_at": n.created_at.isoformat() if n.created_at else None,
    } for n in notifications], "total": len(notifications)}


# ── Detailed Analytics (Phase 4) ──

@router.get("/analytics/detailed", summary="Comprehensive analytics for booking volumes, cancellations, route popularity, and payment totals")
async def get_detailed_analytics(
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Phase 4 Admin Analytics:
    - Booking volume totals and status breakdown
    - Cancellation rates and recorded reasons
    - Route popularity rankings with passenger counts and revenue
    - Recorded payment totals, refunds, net revenue, and average booking value
    - Transport mode distribution (% bus, cab, train)
    - Live vs Demo inventory breakdown
    """
    # 1. Total bookings & status
    total_bookings = (await db.execute(select(func.count(Booking.id)))).scalar() or 0
    confirmed = (await db.execute(select(func.count(Booking.id)).where(Booking.status == "confirmed"))).scalar() or 0
    pending = (await db.execute(select(func.count(Booking.id)).where(Booking.status == "pending"))).scalar() or 0
    cancelled = (await db.execute(select(func.count(Booking.id)).where(Booking.status == "cancelled"))).scalar() or 0
    completed = (await db.execute(select(func.count(Booking.id)).where(Booking.status == "completed"))).scalar() or 0

    cancellation_rate = round((cancelled / total_bookings * 100), 1) if total_bookings > 0 else 0.0

    # 2. Cancellation reasons breakdown
    cancel_stmt = (
        select(Booking.cancellation_reason, func.count(Booking.id).label("cnt"))
        .where(Booking.status == "cancelled")
        .group_by(Booking.cancellation_reason)
        .order_by(func.count(Booking.id).desc())
        .limit(10)
    )
    cancel_reasons_rows = (await db.execute(cancel_stmt)).all()
    cancellation_reasons = [
        {"reason": r[0] or "Unspecified", "count": r[1]} for r in cancel_reasons_rows
    ]

    # 3. Route popularity (origin → destination)
    route_stmt = (
        select(
            Booking.origin,
            Booking.destination,
            func.count(Booking.id).label("booking_count"),
            func.coalesce(func.sum(Booking.passengers), 0).label("total_passengers"),
            func.coalesce(func.sum(Booking.fare), 0.0).label("total_fare"),
        )
        .group_by(Booking.origin, Booking.destination)
        .order_by(func.count(Booking.id).desc())
        .limit(10)
    )
    route_rows = (await db.execute(route_stmt)).all()
    route_popularity = [
        {
            "origin": r[0],
            "destination": r[1],
            "corridor": f"{r[0]} → {r[1]}",
            "bookings": r[2],
            "passengers": r[3],
            "revenue": round(float(r[4]), 2),
        }
        for r in route_rows
    ]

    # 4. Mode share distribution
    mode_stmt = (
        select(
            Booking.transport_type,
            func.count(Booking.id).label("cnt"),
            func.coalesce(func.sum(Booking.fare), 0.0).label("rev"),
        )
        .group_by(Booking.transport_type)
        .order_by(func.count(Booking.id).desc())
    )
    mode_rows = (await db.execute(mode_stmt)).all()
    mode_distribution = [
        {
            "mode": r[0],
            "count": r[1],
            "percentage": round((r[1] / total_bookings * 100), 1) if total_bookings > 0 else 0.0,
            "revenue": round(float(r[2]), 2),
        }
        for r in mode_rows
    ]

    # 5. Financial payment totals
    total_paid_rev = (await db.execute(
        select(func.coalesce(func.sum(Booking.fare), 0.0)).where(Booking.payment_status == "paid")
    )).scalar() or 0.0

    total_refunded_rev = (await db.execute(
        select(func.coalesce(func.sum(Payment.amount), 0.0)).where(Payment.status == "refunded")
    )).scalar() or 0.0

    net_revenue = round(total_paid_rev - total_refunded_rev, 2)
    avg_booking_val = round(total_paid_rev / confirmed, 2) if confirmed > 0 else 0.0

    # 6. Demo vs Live inventory ratio
    demo_count = (await db.execute(select(func.count(Booking.id)).where(Booking.is_demo == True))).scalar() or 0
    live_count = (await db.execute(select(func.count(Booking.id)).where(Booking.is_demo == False))).scalar() or 0

    return {
        "booking_summary": {
            "total": total_bookings,
            "confirmed": confirmed,
            "pending": pending,
            "cancelled": cancelled,
            "completed": completed,
            "cancellation_rate_percent": cancellation_rate,
            "conversion_rate_percent": round((confirmed / total_bookings * 100), 1) if total_bookings > 0 else 0.0,
        },
        "revenue_metrics": {
            "gross_revenue": round(total_paid_rev, 2),
            "refunded_revenue": round(total_refunded_rev, 2),
            "net_revenue": net_revenue,
            "average_booking_value": avg_booking_val,
            "currency": "INR",
        },
        "cancellation_analysis": {
            "cancellation_rate_percent": cancellation_rate,
            "top_reasons": cancellation_reasons,
        },
        "route_popularity": route_popularity,
        "transport_mode_share": mode_distribution,
        "inventory_composition": {
            "demo_bookings": demo_count,
            "live_bookings": live_count,
            "demo_percentage": round((demo_count / total_bookings * 100), 1) if total_bookings > 0 else 100.0,
        },
    }

