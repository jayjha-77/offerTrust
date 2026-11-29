"""Pydantic v2 schemas for user profiles."""
from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.enums import ProfileVisibility


class WorkExperienceEntry(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    company: str = Field(min_length=1, max_length=150)
    location: str | None = Field(default=None, max_length=150)
    start_date: date | None = None
    end_date: date | None = None
    description: str | None = Field(default=None, max_length=1500)

    @model_validator(mode="after")
    def dates_are_ordered(self) -> WorkExperienceEntry:
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        return self


class FeaturedProjectEntry(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1500)
    url: str | None = Field(default=None, max_length=255)
    technologies: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("technologies")
    @classmethod
    def normalize_technologies(cls, values: list[str]) -> list[str]:
        normalized = [value.strip() for value in values if value.strip()]
        if len(normalized) != len(set(normalized)):
            raise ValueError("Project technologies must be unique.")
        return normalized


class CandidateProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=150)
    headline: str | None = Field(default=None, max_length=200)
    college_name: str | None = Field(default=None, max_length=200)
    graduation_year: int | None = Field(default=None, ge=1950, le=2100)
    location: str | None = Field(default=None, max_length=150)
    bio: str | None = Field(default=None, max_length=4000)
    experience_years: int | None = Field(default=None, ge=0, le=70)
    current_company: str | None = Field(default=None, max_length=200)
    languages: list[str] | None = Field(default=None, max_length=30)
    tool_stack: list[str] | None = Field(default=None, max_length=50)
    work_experience: list[WorkExperienceEntry] | None = Field(default=None, max_length=20)
    projects: list[FeaturedProjectEntry] | None = Field(default=None, max_length=20)
    preferred_roles: list[str] | None = Field(default=None, max_length=30)
    interests: list[str] | None = Field(default=None, max_length=50)
    github_url: str | None = Field(default=None, max_length=255)
    linkedin_url: str | None = Field(default=None, max_length=255)
    portfolio_url: str | None = Field(default=None, max_length=255)
    profile_visibility: ProfileVisibility | None = None

    @field_validator("languages", "tool_stack", "preferred_roles", "interests")
    @classmethod
    def normalize_lists(cls, values: list[str] | None) -> list[str] | None:
        if values is None:
            return None
        normalized = [value.strip() for value in values if value.strip()]
        if len(normalized) != len(set(normalized)):
            raise ValueError("List values must be unique.")
        return normalized


class CandidateProfileResponse(BaseModel):
    id: UUID
    user_id: UUID
    full_name: str
    headline: str | None
    college_name: str | None
    graduation_year: int | None
    location: str | None
    bio: str | None
    experience_years: int = 0
    current_company: str | None = None
    avatar_url: str | None = None
    languages: list[str] = Field(default_factory=list)
    tool_stack: list[str] = Field(default_factory=list)
    work_experience: list[WorkExperienceEntry] = Field(default_factory=list)
    projects: list[FeaturedProjectEntry] = Field(default_factory=list)
    preferred_roles: list
    interests: list
    github_url: str | None
    linkedin_url: str | None
    portfolio_url: str | None
    profile_visibility: ProfileVisibility
    identity_verification_status: str
    student_verification_status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class RecruiterProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=150)
    designation: str | None = Field(default=None, max_length=150)
    professional_summary: str | None = Field(default=None, max_length=4000)
    location: str | None = Field(default=None, max_length=150)
    languages: list[str] | None = Field(default=None, max_length=30)
    tool_stack: list[str] | None = Field(default=None, max_length=50)
    work_experience: list[WorkExperienceEntry] | None = Field(default=None, max_length=20)
    profile_visibility: ProfileVisibility | None = None

    @field_validator("languages", "tool_stack")
    @classmethod
    def normalize_lists(cls, values: list[str] | None) -> list[str] | None:
        if values is None:
            return None
        normalized = [value.strip() for value in values if value.strip()]
        if len(normalized) != len(set(normalized)):
            raise ValueError("List values must be unique.")
        return normalized


class RecruiterProfileResponse(BaseModel):
    id: UUID
    user_id: UUID
    full_name: str
    designation: str | None
    professional_summary: str | None
    location: str | None = None
    avatar_url: str | None = None
    languages: list[str] = Field(default_factory=list)
    tool_stack: list[str] = Field(default_factory=list)
    work_experience: list[WorkExperienceEntry] = Field(default_factory=list)
    profile_visibility: ProfileVisibility
    verification_status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PublicProfileResponse(BaseModel):
    user_id: UUID
    full_name: str
    role: str
    organization: str | None = None
    headline: str | None = None
    location: str | None = None
    bio: str | None = None
    avatar_url: str | None = None
    profile_visibility: ProfileVisibility
    experience_years: int = 0
    current_company: str | None = None
    college_name: str | None = None
    graduation_year: int | None = None
    languages: list[str] = Field(default_factory=list)
    tool_stack: list[str] = Field(default_factory=list)
    work_experience: list[WorkExperienceEntry] = Field(default_factory=list)
    projects: list[FeaturedProjectEntry] = Field(default_factory=list)
    interests: list[str] = Field(default_factory=list)
    preferred_roles: list[str] = Field(default_factory=list)
    github_url: str | None = None
    linkedin_url: str | None = None
    portfolio_url: str | None = None
