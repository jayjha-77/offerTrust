from uuid import UUID

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.core.permissions import DbSession
from app.models.enums import (
    AccountStatus,
    MembershipStatus,
    ProfileVisibility,
    UserRole,
)
from app.models.organization import Organization, OrganizationMember
from app.models.profile import CandidateProfile, RecruiterProfile
from app.models.user import User, UserRoleAssignment
from app.schemas.directory import DirectoryOrganization, DirectoryPerson
from app.services.profile_media import signed_profile_image_url

router = APIRouter(prefix="/directory", tags=["directory"])

_DEMO_EMAIL_DOMAIN = "@demo.offertrust.invalid"


@router.get("/people", response_model=list[DirectoryPerson])
def list_people(
    db: DbSession,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=40, ge=1, le=100),
):
    people: list[DirectoryPerson] = []
    candidates = db.execute(
        select(CandidateProfile, User)
        .join(User, User.id == CandidateProfile.user_id)
        .join(UserRoleAssignment, UserRoleAssignment.user_id == User.id)
        .where(
            UserRoleAssignment.role == UserRole.CANDIDATE,
            User.account_status == AccountStatus.ACTIVE,
            User.email_verified.is_(True),
            CandidateProfile.profile_visibility == ProfileVisibility.PUBLIC,
        )
    ).all()
    for profile, user in candidates:
        people.append(
            DirectoryPerson(
                user_id=user.id,
                full_name=profile.full_name,
                role=UserRole.CANDIDATE.value,
                headline=profile.headline,
                location=profile.location,
                college_name=profile.college_name,
                interests=profile.interests,
                languages=profile.languages,
                tool_stack=profile.tool_stack,
                avatar_url=signed_profile_image_url(profile.avatar_storage_key),
                is_demo=user.email.endswith(_DEMO_EMAIL_DOMAIN),
            )
        )

    recruiters = db.execute(
        select(RecruiterProfile, User)
        .join(User, User.id == RecruiterProfile.user_id)
        .join(UserRoleAssignment, UserRoleAssignment.user_id == User.id)
        .where(
            UserRoleAssignment.role == UserRole.RECRUITER,
            User.account_status == AccountStatus.ACTIVE,
            User.email_verified.is_(True),
            RecruiterProfile.profile_visibility == ProfileVisibility.PUBLIC,
        )
    ).all()
    recruiter_ids = [user.id for _, user in recruiters]
    organizations_by_user: dict[UUID, str] = {}
    if recruiter_ids:
        memberships = db.execute(
            select(OrganizationMember.user_id, Organization.display_name)
            .join(Organization, Organization.id == OrganizationMember.organization_id)
            .where(
                OrganizationMember.user_id.in_(recruiter_ids),
                OrganizationMember.membership_status == MembershipStatus.ACTIVE,
            )
            .order_by(Organization.display_name)
        ).all()
        for user_id, display_name in memberships:
            organizations_by_user.setdefault(user_id, display_name)

    for profile, user in recruiters:
        people.append(
            DirectoryPerson(
                user_id=user.id,
                full_name=profile.full_name,
                role=UserRole.RECRUITER.value,
                headline=profile.designation or profile.professional_summary,
                languages=profile.languages,
                tool_stack=profile.tool_stack,
                organization=organizations_by_user.get(user.id),
                location=profile.location,
                avatar_url=signed_profile_image_url(profile.avatar_storage_key),
                is_demo=user.email.endswith(_DEMO_EMAIL_DOMAIN),
            )
        )

    people.sort(key=lambda person: (person.full_name.casefold(), person.role))
    return people[skip : skip + limit]


@router.get("/organizations", response_model=list[DirectoryOrganization])
def list_directory_organizations(
    db: DbSession,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=40, ge=1, le=100),
):
    organizations = db.scalars(
        select(Organization)
        .where(Organization.is_blacklisted.is_(False))
        .order_by(Organization.display_name)
        .offset(skip)
        .limit(limit)
    ).all()
    return [
        DirectoryOrganization(
            id=organization.id,
            display_name=organization.display_name,
            industry=organization.industry,
            description=organization.description,
            country=organization.country,
            verification_status=organization.verification_status.value,
            logo_url=signed_profile_image_url(organization.logo_storage_key),
            is_demo=bool(
                organization.official_email_domain
                and organization.official_email_domain.endswith(".demo.offertrust.invalid")
            ),
        )
        for organization in organizations
    ]
