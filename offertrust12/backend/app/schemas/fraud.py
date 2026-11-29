"""Pydantic v2 schemas for fraud reports, investigations, and appeals."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class FraudReportCreate(BaseModel):
    target_type: str = Field(pattern="^(candidate|recruiter|organization|offer|job)$")
    target_id: UUID
    reason: str = Field(min_length=5, max_length=255)
    description: str = Field(min_length=20)


class FraudReportResponse(BaseModel):
    id: UUID
    reporter_id: UUID
    target_type: str
    target_id: UUID
    reason: str
    description: str
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class InvestigationReviewRequest(BaseModel):
    decision: str = Field(pattern="^(no_action|warning|blacklist|suspend|revoke_verification)$")
    decision_reason: str = Field(min_length=10)


class AppealCreate(BaseModel):
    investigation_id: UUID
    explanation: str = Field(min_length=20)


class AppealResponse(BaseModel):
    id: UUID
    investigation_id: UUID
    appellant_id: UUID
    explanation: str
    status: str
    reviewed_by: UUID | None
    resolution_notes: str | None
    created_at: datetime
    reviewed_at: datetime | None

    model_config = {"from_attributes": True}
