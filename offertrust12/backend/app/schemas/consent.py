"""Pydantic v2 schemas for consent requests."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

ALLOWED_CONSENT_FIELDS = {
    "ctc", "fixed_compensation", "variable_compensation", "bonus", "equity_value", "currency"
}


class ConsentRequestCreate(BaseModel):
    offer_id: UUID
    requested_fields: list[str] = Field(min_length=1)
    purpose: str | None = None

    def validate_fields(self) -> None:
        invalid = set(self.requested_fields) - ALLOWED_CONSENT_FIELDS
        if invalid:
            raise ValueError(f"Invalid consent fields: {invalid}")


class ConsentRequestResponse(BaseModel):
    id: UUID
    offer_id: UUID
    candidate_id: UUID
    requester_id: UUID
    requested_fields: list
    purpose: str | None
    status: str
    created_at: datetime
    expires_at: datetime
    approved_at: datetime | None
    rejected_at: datetime | None
    revoked_at: datetime | None

    model_config = {"from_attributes": True}


class ConsentActionRequest(BaseModel):
    action: str = Field(pattern="^(approve|reject|revoke)$")
