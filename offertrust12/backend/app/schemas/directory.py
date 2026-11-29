from uuid import UUID

from pydantic import BaseModel, Field


class DirectoryPerson(BaseModel):
    user_id: UUID
    full_name: str
    role: str
    headline: str | None = None
    location: str | None = None
    college_name: str | None = None
    interests: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    tool_stack: list[str] = Field(default_factory=list)
    organization: str | None = None
    avatar_url: str | None = None
    is_demo: bool


class DirectoryOrganization(BaseModel):
    id: UUID
    display_name: str
    industry: str | None
    description: str | None
    country: str | None
    verification_status: str
    logo_url: str | None = None
    is_demo: bool
