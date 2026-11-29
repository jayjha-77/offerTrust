from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class ApplicationCreate(BaseModel):
    cover_letter: str | None = Field(default=None, max_length=5000)


class ApplicationStatusUpdate(BaseModel):
    status: str = Field(pattern="^(under_review|shortlisted|selected|rejected|withdrawn)$")


class ApplicationResponse(BaseModel):
    id: UUID
    job_id: UUID
    candidate_id: UUID
    status: str
    cover_letter: str | None
    recruiter_notes: str | None
    submitted_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
