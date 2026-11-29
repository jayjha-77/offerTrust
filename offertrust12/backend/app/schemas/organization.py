"""Pydantic v2 schemas for organizations."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class OrganizationCreate(BaseModel):
    legal_name: str = Field(min_length=2, max_length=255)
    display_name: str = Field(min_length=2, max_length=255)
    website: str | None = Field(default=None, max_length=255)
    official_email_domain: str | None = Field(default=None, max_length=255)
    cin: str | None = Field(default=None, max_length=30)
    gstin: str | None = Field(default=None, max_length=30)
    address: str | None = None
    industry: str | None = Field(default=None, max_length=100)
    description: str | None = None
    country: str | None = Field(default=None, max_length=100)


class OrganizationUpdate(BaseModel):
    display_name: str | None = Field(default=None, max_length=255)
    website: str | None = Field(default=None, max_length=255)
    official_email_domain: str | None = Field(default=None, max_length=255)
    address: str | None = None
    industry: str | None = Field(default=None, max_length=100)
    description: str | None = None
    country: str | None = Field(default=None, max_length=100)


class OrganizationResponse(BaseModel):
    id: UUID
    legal_name: str
    display_name: str
    website: str | None
    official_email_domain: str | None
    cin: str | None
    gstin: str | None
    address: str | None
    industry: str | None
    description: str | None
    country: str | None
    verification_status: str
    is_blacklisted: bool
    logo_url: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PublicOrganizationProfile(BaseModel):
    id: UUID
    display_name: str
    website: str | None
    address: str | None = None
    industry: str | None
    description: str | None
    country: str | None
    verification_status: str
    logo_url: str | None = None


class AddMemberRequest(BaseModel):
    user_id: UUID
    organization_role: str = Field(pattern="^(owner|org_admin|recruiter)$")


class MemberResponse(BaseModel):
    id: UUID
    organization_id: UUID
    user_id: UUID
    organization_role: str
    membership_status: str
    joined_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}
