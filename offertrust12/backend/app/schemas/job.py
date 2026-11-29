"""Pydantic v2 schemas for jobs."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class JobCreate(BaseModel):
    organization_id: UUID
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(min_length=10)
    employment_type: str = Field(pattern="^(full_time|part_time|internship|contract|freelance)$")
    location: str | None = Field(default=None, max_length=150)
    remote_allowed: bool = False
    salary_min: Decimal | None = Field(default=None, ge=0)
    salary_max: Decimal | None = Field(default=None, ge=0)
    currency: str = Field(default="INR", max_length=10)
    experience_min: int | None = Field(default=None, ge=0)
    experience_max: int | None = Field(default=None, ge=0)
    application_deadline: date | None = None
    skill_ids: list[UUID] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def salary_range_valid(self) -> JobCreate:
        if self.salary_min is not None and self.salary_max is not None:
            if self.salary_min > self.salary_max:
                raise ValueError("salary_min must be <= salary_max")
        return self


class JobUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    description: str | None = None
    location: str | None = Field(default=None, max_length=150)
    remote_allowed: bool | None = None
    salary_min: Decimal | None = Field(default=None, ge=0)
    salary_max: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, max_length=10)
    experience_min: int | None = Field(default=None, ge=0)
    experience_max: int | None = Field(default=None, ge=0)
    application_deadline: date | None = None


class JobResponse(BaseModel):
    id: UUID
    organization_id: UUID
    created_by: UUID
    title: str
    description: str
    employment_type: str
    location: str | None
    remote_allowed: bool
    salary_min: Decimal | None
    salary_max: Decimal | None
    currency: str
    status: str
    experience_min: int | None
    experience_max: int | None
    application_deadline: date | None
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class JobListResponse(BaseModel):
    items: list[JobResponse]
    total: int
    page: int
    page_size: int


class MatchResult(BaseModel):
    job_id: UUID
    candidate_id: UUID
    score: Decimal
    matched_skills: list[str]
    missing_skills: list[str]
