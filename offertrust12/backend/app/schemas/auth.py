"""Pydantic v2 schemas for authentication endpoints."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator


class EmailRequest(BaseModel):
    email: EmailStr

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value


class RegisterRequest(EmailRequest):
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=150)
    role: str = Field(default="candidate", pattern="^(candidate|recruiter)$")


class LoginRequest(EmailRequest):
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds


class RefreshResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class EmailVerifyRequest(BaseModel):
    token: str


class PasswordResetInitRequest(EmailRequest):
    pass

class PasswordResetCompleteRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class PasswordChangeRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class MeResponse(BaseModel):
    id: UUID
    email: str
    full_name: str | None
    roles: list[str]
    email_verified: bool
    account_status: str
    is_blacklisted: bool
    created_at: datetime
    dev_verification_link: str | None = None

    model_config = {"from_attributes": True}
