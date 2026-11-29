"""Pydantic v2 schemas for offers."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class OfferCreate(BaseModel):
    candidate_id: UUID
    organization_id: UUID
    offer_number: str = Field(min_length=1, max_length=80)
    job_title: str = Field(min_length=1, max_length=200)
    job_id: UUID | None = None
    currency: str = Field(default="INR", max_length=10)
    ctc: Decimal = Field(ge=0)
    fixed_compensation: Decimal = Field(ge=0)
    variable_compensation: Decimal = Field(default=Decimal(0), ge=0)
    bonus: Decimal | None = Field(default=None, ge=0)
    equity_value: Decimal | None = Field(default=None, ge=0)
    issue_date: date | None = None
    expiry_date: date | None = None

    @model_validator(mode="after")
    def comp_breakdown_valid(self) -> OfferCreate:
        if self.fixed_compensation + self.variable_compensation > self.ctc:
            raise ValueError("fixed_compensation + variable_compensation must not exceed ctc")
        if self.expiry_date and self.issue_date and self.expiry_date < self.issue_date:
            raise ValueError("expiry_date must be on or after issue_date")
        return self


class OfferUpdate(BaseModel):
    employment_status: str | None = Field(
        default=None,
        pattern="^(offered|accepted|declined|withdrawn|joined)$",
    )


class OfferResponse(BaseModel):
    id: UUID
    candidate_id: UUID
    organization_id: UUID
    created_by: UUID
    offer_number: str
    job_title: str
    job_id: UUID | None
    currency: str
    ctc: Decimal
    fixed_compensation: Decimal
    variable_compensation: Decimal
    bonus: Decimal | None
    equity_value: Decimal | None
    issue_date: date | None
    expiry_date: date | None
    verification_status: str
    employment_status: str
    is_duplicate_flagged: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CompensationResponse(BaseModel):
    offer_id: UUID
    ctc: Decimal | None = None
    fixed_compensation: Decimal | None = None
    variable_compensation: Decimal | None = None
    bonus: Decimal | None = None
    equity_value: Decimal | None = None
    currency: str | None = None
    consented_fields: list[str]
