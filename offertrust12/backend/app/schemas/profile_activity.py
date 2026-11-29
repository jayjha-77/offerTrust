from __future__ import annotations

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator


class UserPreferencesUpdate(BaseModel):
    theme: Literal["light", "dark", "system"] = "system"
    email_updates: bool = True
    network_updates: bool = True


class UserPreferencesResponse(UserPreferencesUpdate):
    user_id: UUID
    updated_at: datetime | None = None


class ProfessionalUpdateMetadata(BaseModel):
    company: str | None = Field(default=None, max_length=200)
    company_location: str | None = Field(default=None, max_length=200)
    start_date: date | None = None
    end_date: date | None = None
    field_of_work: str | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def dates_are_ordered(self) -> ProfessionalUpdateMetadata:
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        return self


class ProfileUpdateCreate(BaseModel):
    content: str = Field(min_length=1, max_length=3000)
    update_type: Literal["general", "career", "project", "learning", "internship", "quick"] = "general"
    metadata: ProfessionalUpdateMetadata | None = None

    @field_validator("content")
    @classmethod
    def normalize_content(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Update content cannot be blank.")
        return normalized

    @model_validator(mode="after")
    def internship_details_are_required(self) -> ProfileUpdateCreate:
        if self.update_type == "internship":
            details = self.metadata
            if not details or not all((
                details.company,
                details.company_location,
                details.start_date,
                details.field_of_work,
            )):
                raise ValueError(
                    "Internship updates require a company, location, start date, and field of work."
                )
        return self


class ProfileUpdateResponse(BaseModel):
    id: UUID
    author_id: UUID
    author_name: str
    role: Literal["candidate", "recruiter"]
    content: str
    update_type: str
    metadata: ProfessionalUpdateMetadata = Field(default_factory=ProfessionalUpdateMetadata)
    verification_status: str
    media_url: str | None = None
    media_type: str | None = None
    avatar_url: str | None = None
    created_at: datetime


class FollowSummaryResponse(BaseModel):
    followers_count: int
    following_count: int
    is_following: bool
    is_self: bool


class ProfileConnectionResponse(BaseModel):
    user_id: UUID
    full_name: str
    role: Literal["candidate", "recruiter"]
    avatar_url: str | None = None
    followed_at: datetime

