"""Organization routes: create, read, update, member management."""
from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import APIRouter, File, Query, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import utc_now
from app.core.exceptions import AuthorizationError, ConflictError, NotFoundError
from app.core.permissions import ActiveUser, DbSession, RecruiterUser
from app.models.enums import AccountStatus, MembershipStatus, OrganizationRole, UserRole
from app.models.organization import Organization, OrganizationMember
from app.models.user import User
from app.schemas.directory import DirectoryOrganization
from app.schemas.organization import (
    AddMemberRequest,
    MemberResponse,
    OrganizationCreate,
    OrganizationResponse,
    OrganizationUpdate,
    PublicOrganizationProfile,
)
from app.services.profile_media import (
    MAX_PROFILE_IMAGE_SIZE_BYTES,
    signed_profile_image_url,
    store_profile_image,
    validate_profile_image,
)
from app.storage.adapter import storage

router = APIRouter(prefix="/organizations", tags=["organizations"])


@router.post("", response_model=OrganizationResponse, status_code=201)
def create_organization(req: OrganizationCreate, user: RecruiterUser, db: DbSession):
    org = Organization(**req.model_dump())
    db.add(org)
    db.flush()
    # creator becomes owner
    db.add(
        OrganizationMember(
            organization_id=org.id,
            user_id=user.id,
            organization_role=OrganizationRole.OWNER,
            membership_status=MembershipStatus.ACTIVE,
            joined_at=utc_now(),
        )
    )
    db.commit()
    db.refresh(org)
    return org


@router.get("", response_model=list[DirectoryOrganization])
def list_organizations(
    db: DbSession,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
):
    orgs = db.scalars(
        select(Organization)
        .where(Organization.is_blacklisted.is_(False))
        .order_by(Organization.display_name)
        .offset(skip)
        .limit(limit)
    ).all()
    return [
        DirectoryOrganization(
            id=org.id,
            display_name=org.display_name,
            industry=org.industry,
            description=org.description,
            country=org.country,
            verification_status=org.verification_status.value,
            logo_url=signed_profile_image_url(org.logo_storage_key),
            is_demo=bool(
                org.official_email_domain
                and org.official_email_domain.endswith(".demo.offertrust.invalid")
            ),
        )
        for org in orgs
    ]


@router.get("/mine", response_model=list[OrganizationResponse])
def list_my_organizations(user: RecruiterUser, db: DbSession):
    organizations = db.scalars(
        select(Organization)
        .join(OrganizationMember)
        .where(
            OrganizationMember.user_id == user.id,
            OrganizationMember.membership_status == MembershipStatus.ACTIVE,
            OrganizationMember.organization_role.in_(
                [OrganizationRole.OWNER, OrganizationRole.ORG_ADMIN]
            ),
        )
        .order_by(Organization.display_name)
    ).all()
    return [
        OrganizationResponse.model_validate(org).model_copy(
            update={"logo_url": signed_profile_image_url(org.logo_storage_key)}
        )
        for org in organizations
    ]


@router.get("/{org_id}/public", response_model=PublicOrganizationProfile)
def get_public_organization(org_id: UUID, db: DbSession):
    org = db.scalar(
        select(Organization).where(
            Organization.id == org_id,
            Organization.is_blacklisted.is_(False),
        )
    )
    if not org:
        raise NotFoundError("Organization not found.")
    return PublicOrganizationProfile(
        id=org.id,
        display_name=org.display_name,
        website=org.website,
        address=org.address,
        industry=org.industry,
        description=org.description,
        country=org.country,
        verification_status=org.verification_status.value,
        logo_url=signed_profile_image_url(org.logo_storage_key),
    )


@router.get("/{org_id}", response_model=OrganizationResponse)
def get_organization(org_id: UUID, user: ActiveUser, db: DbSession):
    org = db.get(Organization, org_id)
    if not org:
        raise NotFoundError("Organization not found.")
    _require_org_admin(org, user, db)
    return org


@router.patch("/{org_id}", response_model=OrganizationResponse)
def update_organization(org_id: UUID, req: OrganizationUpdate, user: ActiveUser, db: DbSession):
    org = db.get(Organization, org_id)
    if not org:
        raise NotFoundError("Organization not found.")
    _require_org_admin(org, user, db)
    for field, value in req.model_dump(exclude_none=True).items():
        setattr(org, field, value)
    db.commit()
    db.refresh(org)
    return org


@router.get("/{org_id}/members", response_model=list[MemberResponse])
def list_members(org_id: UUID, user: ActiveUser, db: DbSession):
    org = db.get(Organization, org_id)
    if not org:
        raise NotFoundError("Organization not found.")
    _require_org_admin(org, user, db)
    members = db.scalars(
        select(OrganizationMember).where(OrganizationMember.organization_id == org_id)
    ).all()
    return members


@router.post("/{org_id}/members", response_model=MemberResponse, status_code=201)
def add_member(org_id: UUID, req: AddMemberRequest, user: ActiveUser, db: DbSession):
    org = db.get(Organization, org_id)
    if not org:
        raise NotFoundError("Organization not found.")
    _require_org_admin(org, user, db)
    existing = db.scalar(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == org_id,
            OrganizationMember.user_id == req.user_id,
        )
    )
    if existing:
        raise ConflictError("User is already a member of this organization.")
    target_user = db.get(User, req.user_id)
    if not target_user:
        raise NotFoundError("User not found.")
    if (
        target_user.account_status != AccountStatus.ACTIVE
        or UserRole.RECRUITER not in {assignment.role for assignment in target_user.roles}
    ):
        raise AuthorizationError("Only active recruiter accounts can join an organization.")
    role = OrganizationRole(req.organization_role.upper())
    member = OrganizationMember(
        organization_id=org_id,
        user_id=req.user_id,
        organization_role=role,
        membership_status=MembershipStatus.ACTIVE,
        authorized_by=user.id,
        joined_at=utc_now(),
    )
    db.add(member)
    db.commit()
    db.refresh(member)
    return member


@router.post("/{org_id}/logo", status_code=201)
async def upload_organization_logo(
    org_id: UUID,
    user: ActiveUser,
    db: DbSession,
    file: UploadFile = File(...),
):
    org = db.get(Organization, org_id)
    if not org:
        raise NotFoundError("Organization not found.")
    _require_org_admin(org, user, db)
    content = await file.read(MAX_PROFILE_IMAGE_SIZE_BYTES + 1)
    mime_type = (file.content_type or "").lower()
    extension = validate_profile_image(content, mime_type)
    storage_key = f"organizations/{org.id}/{uuid4()}{extension}"
    store_profile_image(storage_key, content, mime_type)
    old_key = org.logo_storage_key
    org.logo_storage_key = storage_key
    db.commit()
    db.refresh(org)
    if old_key:
        storage().delete(old_key)
    return {"logo_url": signed_profile_image_url(org.logo_storage_key)}


@router.delete("/{org_id}/logo", status_code=204)
def delete_organization_logo(org_id: UUID, user: ActiveUser, db: DbSession):
    org = db.get(Organization, org_id)
    if not org:
        raise NotFoundError("Organization not found.")
    _require_org_admin(org, user, db)
    old_key = org.logo_storage_key
    org.logo_storage_key = None
    db.commit()
    if old_key:
        storage().delete(old_key)


def _require_org_admin(org: Organization, user: User, db: Session) -> None:
    from app.models.enums import UserRole
    admin_roles = {r.role for r in user.roles}
    if UserRole.ADMIN in admin_roles:
        return
    membership = db.scalar(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == org.id,
            OrganizationMember.user_id == user.id,
            OrganizationMember.organization_role.in_([OrganizationRole.OWNER, OrganizationRole.ORG_ADMIN]),
            OrganizationMember.membership_status == MembershipStatus.ACTIVE,
        )
    )
    if not membership:
        raise AuthorizationError("You do not have admin access to this organization.")
