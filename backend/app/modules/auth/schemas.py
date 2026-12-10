from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

UserRole = Literal["student", "teacher"]


class RegisterRequest(BaseModel):
    """Payload to register a student or teacher account."""

    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    role: UserRole = "student"


class LoginRequest(BaseModel):
    """Payload to authenticate an existing account."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserPublicDTO(BaseModel):
    """Public user representation omitting password_hash."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    full_name: str
    role: UserRole
    created_at: datetime


class TokenResponse(BaseModel):
    """JWT access token paired with the authenticated public user profile."""

    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105
    user: UserPublicDTO
