"""Pydantic schemas for user registration, login, profile."""

from datetime import datetime
from pydantic import BaseModel, Field

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


# ── Registration ──
class UserRegister(BaseModel):
    email: str = Field(min_length=5, max_length=255, pattern=EMAIL_PATTERN)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=150)
    phone: str | None = Field(default=None, max_length=20)


# ── Login ──
class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255, pattern=EMAIL_PATTERN)
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UserProfile"


# ── Profile ──
class UserProfile(BaseModel):
    id: int
    email: str
    full_name: str
    phone: str | None
    role: str = "user"
    is_active: bool
    preferred_transport: str | None = None
    travel_priority: str | None = "balanced"
    max_transfers: int | None = 2
    created_at: datetime

    model_config = {"from_attributes": True}


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=150)
    phone: str | None = Field(default=None, max_length=20)
    preferred_transport: str | None = Field(default=None, max_length=50)
    travel_priority: str | None = Field(default=None, max_length=50)
    max_transfers: int | None = Field(default=None, ge=0, le=5)


# Resolve forward ref
TokenResponse.model_rebuild()
