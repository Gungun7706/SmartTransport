"""
Authentication router: user registration, login, and profile management.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import logging

from app.core.database import get_db
from app.core.security import hash_password, verify_password, create_access_token, get_current_user
from app.models.user import User
from app.schemas.user import UserRegister, LoginRequest, TokenResponse, UserProfile, UserUpdate

logger = logging.getLogger("smarttransport.auth")
router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
)
async def register(
    data: UserRegister,
    db: AsyncSession = Depends(get_db),
):
    """
    Register a new user account with email, password, full name and phone number.
    Returns JWT access token and user profile.
    """
    # Check duplicate email
    existing = await db.execute(select(User).where(User.email == data.email.lower()))
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An account with this email already exists",
        )

    # Hash password & create user
    user = User(
        email=data.email.lower(),
        password_hash=hash_password(data.password),
        full_name=data.full_name.strip(),
        phone=data.phone.strip() if data.phone else None,
        is_active=True,
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)

    token = create_access_token({"sub": str(user.id), "email": user.email})
    logger.info("New user registered successfully: id=%s email=%s", user.id, user.email)

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        user=UserProfile.model_validate(user),
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="User login with email and password",
)
async def login(
    creds: LoginRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Authenticate user with email and password. Returns JWT access token.
    """
    stmt = select(User).where(User.email == creds.email.lower())
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()

    if not user or not verify_password(creds.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is deactivated",
        )

    token = create_access_token({"sub": str(user.id), "email": user.email})
    logger.info("User logged in: id=%s email=%s", user.id, user.email)

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        user=UserProfile.model_validate(user),
    )


@router.get(
    "/me",
    response_model=UserProfile,
    summary="Get current authenticated user profile",
)
async def get_me(
    current_user: User = Depends(get_current_user),
):
    """
    Return the profile of the currently logged-in user.
    """
    return UserProfile.model_validate(current_user)


@router.put(
    "/me",
    response_model=UserProfile,
    summary="Update current user profile",
)
async def update_me(
    updates: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Update profile details for the authenticated user.
    """
    if updates.full_name is not None:
        current_user.full_name = updates.full_name.strip()
    if updates.phone is not None:
        current_user.phone = updates.phone.strip()
    if updates.preferred_transport is not None:
        current_user.preferred_transport = updates.preferred_transport.strip()
    if updates.travel_priority is not None:
        current_user.travel_priority = updates.travel_priority.strip()
    if updates.max_transfers is not None:
        current_user.max_transfers = updates.max_transfers

    await db.flush()
    await db.refresh(current_user)
    return UserProfile.model_validate(current_user)
