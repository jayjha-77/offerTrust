"""Profile, profile-photo, and professional-update routes."""
from __future__ import annotations

from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, File, Query, UploadFile
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import (
    AuthorizationError,
    ConflictError,
    NotFoundError,
    ValidationDomainError,
)
from app.core.permissions import ActiveUser, DbSession, OptionalUser
from app.models.enums import (
    AccountStatus,
    MembershipStatus,
    ProfileVisibility,
    UserRole,
    VerificationStatus,
    VerificationSubjectType,
    VerificationType,
)
from app.models.organization import Organization, OrganizationMember
from app.models.profile import CandidateProfile, RecruiterProfile
from app.models.profile_activity import ProfileUpdate, UserFollow, UserPreference
from app.models.user import User
from app.models.verification import VerificationCase
from app.schemas.profile_activity import (
    FollowSummaryResponse,
    ProfileConnectionResponse,
    ProfileUpdateCreate,
    ProfileUpdateResponse,
)
from app.schemas.user import (
    CandidateProfileResponse,
    CandidateProfileUpdate,
    PublicProfileResponse,
    RecruiterProfileResponse,
    RecruiterProfileUpdate,
)
from app.services.profile_media import (
    MAX_PROFILE_IMAGE_SIZE_BYTES,
    MAX_UPDATE_VIDEO_SIZE_BYTES,
    signed_profile_image_url,
    store_profile_document,
    store_profile_image,
    validate_profile_document,
    validate_profile_image,
    validate_update_media,
)
from app.storage.adapter import storage

router = APIRouter(tags=["profiles"])


def _require_profile_visibility(
    owner_id: UUID,
    visibility: ProfileVisibility,
    viewer: User | None,
    recruiter_profile: RecruiterProfile | None,
) -> None:
    if viewer and viewer.id == owner_id:
        return
    if viewer and UserRole.ADMIN in {assignment.role for assignment in viewer.roles}:
        return
    if visibility == ProfileVisibility.PRIVATE:
        raise NotFoundError("Profile not found.")
    if visibility == ProfileVisibility.VERIFIED_ONLY:
        viewer_roles = {assignment.role for assignment in viewer.roles} if viewer else set()
        if (
            viewer is None
            or not viewer.email_verified
            or viewer.account_status != AccountStatus.ACTIVE
            or UserRole.RECRUITER not in viewer_roles
            or recruiter_profile is None
            or recruiter_profile.verification_status != VerificationStatus.VERIFIED
        ):
            raise NotFoundError("Profile not found.")


def _candidate_response(profile: CandidateProfile) -> CandidateProfileResponse:
    result = CandidateProfileResponse.model_validate(profile)
    return result.model_copy(
        update={"avatar_url": signed_profile_image_url(profile.avatar_storage_key)}
    )


def _recruiter_response(profile: RecruiterProfile) -> RecruiterProfileResponse:
    result = RecruiterProfileResponse.model_validate(profile)
    return result.model_copy(
        update={"avatar_url": signed_profile_image_url(profile.avatar_storage_key)}
    )


def _profile_for_user(user: User, db: Session):
    roles = {assignment.role for assignment in user.roles}
    if UserRole.CANDIDATE in roles:
        profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user.id))
        if profile:
            return UserRole.CANDIDATE, profile
    if UserRole.RECRUITER in roles:
        profile = db.scalar(select(RecruiterProfile).where(RecruiterProfile.user_id == user.id))
        if profile:
            return UserRole.RECRUITER, profile
    raise NotFoundError("Profile not found.")


def _require_available_account(user: User) -> None:
    if (
        user.account_status != AccountStatus.ACTIVE
        or not user.email_verified
        or user.is_blacklisted
    ):
        raise NotFoundError("Profile not found.")


def _viewer_recruiter_profile(viewer: User | None, db: Session):
    if not viewer or UserRole.RECRUITER not in {assignment.role for assignment in viewer.roles}:
        return None
    return db.scalar(select(RecruiterProfile).where(RecruiterProfile.user_id == viewer.id))


def _public_profile(
    user: User,
    role: UserRole,
    profile,
    organization: str | None = None,
) -> PublicProfileResponse:
    common = {
        "user_id": user.id,
        "full_name": profile.full_name,
        "role": role.value,
        "organization": organization,
        "location": profile.location,
        "avatar_url": signed_profile_image_url(profile.avatar_storage_key),
        "profile_visibility": profile.profile_visibility,
        "languages": profile.languages,
        "tool_stack": profile.tool_stack,
        "work_experience": profile.work_experience,
    }
    if role == UserRole.CANDIDATE:
        return PublicProfileResponse(
            **common,
            headline=profile.headline,
            bio=profile.bio,
            experience_years=profile.experience_years,
            current_company=profile.current_company,
            college_name=profile.college_name,
            graduation_year=profile.graduation_year,
            interests=profile.interests,
            preferred_roles=profile.preferred_roles,
            projects=profile.projects,
            github_url=profile.github_url,
            linkedin_url=profile.linkedin_url,
            portfolio_url=profile.portfolio_url,
        )
    return PublicProfileResponse(
        **common,
        headline=profile.designation,
        bio=profile.professional_summary,
    )


def _update_response(
    update: ProfileUpdate,
    user: User,
    role: UserRole,
    profile,
) -> ProfileUpdateResponse:
    return ProfileUpdateResponse(
        id=update.id,
        author_id=user.id,
        author_name=profile.full_name,
        role=role.value,
        content=update.content,
        update_type=update.update_type,
        metadata=update.metadata_json or {},
        verification_status=update.verification_status.value,
        media_url=storage().generate_download_url(
            update.media_storage_key,
            expires_in=600,
        )
        if update.media_storage_key
        else None,
        media_type=update.media_type,
        avatar_url=signed_profile_image_url(profile.avatar_storage_key),
        created_at=update.created_at,
    )


def _save_profile_fields(profile, data: dict) -> None:
    for field, value in data.items():
        if field == "profile_visibility" and value is not None:
            value = ProfileVisibility(value)
        setattr(profile, field, value)


@router.get("/profiles/me/candidate", response_model=CandidateProfileResponse)
def get_my_candidate_profile(user: ActiveUser, db: DbSession):
    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user.id))
    if not profile:
        raise NotFoundError("Candidate profile not found.")
    return _candidate_response(profile)


@router.patch("/profiles/me/candidate", response_model=CandidateProfileResponse)
def update_my_candidate_profile(req: CandidateProfileUpdate, user: ActiveUser, db: DbSession):
    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user.id))
    if not profile:
        raise NotFoundError("Candidate profile not found.")
    _save_profile_fields(profile, req.model_dump(exclude_unset=True, mode="json"))
    db.commit()
    db.refresh(profile)
    return _candidate_response(profile)


@router.get("/profiles/me/recruiter", response_model=RecruiterProfileResponse)
def get_my_recruiter_profile(user: ActiveUser, db: DbSession):
    profile = db.scalar(select(RecruiterProfile).where(RecruiterProfile.user_id == user.id))
    if not profile:
        raise NotFoundError("Recruiter profile not found.")
    return _recruiter_response(profile)


@router.patch("/profiles/me/recruiter", response_model=RecruiterProfileResponse)
def update_my_recruiter_profile(req: RecruiterProfileUpdate, user: ActiveUser, db: DbSession):
    profile = db.scalar(select(RecruiterProfile).where(RecruiterProfile.user_id == user.id))
    if not profile:
        raise NotFoundError("Recruiter profile not found.")
    _save_profile_fields(profile, req.model_dump(exclude_unset=True, mode="json"))
    db.commit()
    db.refresh(profile)
    return _recruiter_response(profile)


@router.get("/profiles/me/resume")
def get_my_resume(user: ActiveUser, db: DbSession):
    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user.id))
    if not profile:
        raise NotFoundError("Candidate profile not found.")
    return {
        "resume_url": storage().generate_download_url(
            profile.resume_storage_key,
            expires_in=600,
        )
        if profile.resume_storage_key
        else None
    }


@router.post("/profiles/me/resume", status_code=201)
async def upload_my_resume(
    user: ActiveUser,
    db: DbSession,
    file: UploadFile = File(...),
):
    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user.id))
    if not profile:
        raise NotFoundError("Candidate profile not found.")
    content = await file.read(settings.MAX_UPLOAD_SIZE_BYTES + 1)
    mime_type = (file.content_type or "").lower()
    extension = validate_profile_document(content, mime_type)
    storage_key = f"profiles/{user.id}/resume/{uuid4()}{extension}"
    store_profile_document(storage_key, content, mime_type)
    old_key = profile.resume_storage_key
    profile.resume_storage_key = storage_key
    db.commit()
    db.refresh(profile)
    if old_key:
        storage().delete(old_key)
    return {
        "resume_url": storage().generate_download_url(
            profile.resume_storage_key,
            expires_in=600,
        )
    }


@router.delete("/profiles/me/resume", status_code=204)
def delete_my_resume(user: ActiveUser, db: DbSession):
    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user.id))
    if not profile:
        raise NotFoundError("Candidate profile not found.")
    old_key = profile.resume_storage_key
    profile.resume_storage_key = None
    db.commit()
    if old_key:
        storage().delete(old_key)


@router.post("/profiles/me/photo", status_code=201)
async def upload_profile_photo(
    user: ActiveUser,
    db: DbSession,
    file: UploadFile = File(...),
):
    content = await file.read(MAX_PROFILE_IMAGE_SIZE_BYTES + 1)
    mime_type = (file.content_type or "").lower()
    extension = validate_profile_image(content, mime_type)
    role, profile = _profile_for_user(user, db)
    storage_key = f"profiles/{user.id}/{uuid4()}{extension}"
    store_profile_image(storage_key, content, mime_type)
    old_key = profile.avatar_storage_key
    profile.avatar_storage_key = storage_key
    db.commit()
    db.refresh(profile)
    if old_key:
        storage().delete(old_key)
    response = (
        _candidate_response(profile)
        if role == UserRole.CANDIDATE
        else _recruiter_response(profile)
    )
    return {"avatar_url": response.avatar_url}


@router.delete("/profiles/me/photo", status_code=204)
def delete_profile_photo(user: ActiveUser, db: DbSession):
    _, profile = _profile_for_user(user, db)
    old_key = profile.avatar_storage_key
    profile.avatar_storage_key = None
    db.commit()
    if old_key:
        storage().delete(old_key)


@router.get("/profiles/candidates/{user_id}", response_model=CandidateProfileResponse)
def get_candidate_profile(user_id: UUID, viewer: ActiveUser, db: DbSession):
    profile_owner = db.get(User, user_id)
    if profile_owner is None:
        raise NotFoundError("Candidate profile not found.")
    _require_available_account(profile_owner)
    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user_id))
    if not profile:
        raise NotFoundError("Candidate profile not found.")
    recruiter_profile = db.scalar(
        select(RecruiterProfile).where(RecruiterProfile.user_id == viewer.id)
    )
    _require_profile_visibility(
        profile.user_id,
        profile.profile_visibility,
        viewer,
        recruiter_profile,
    )
    return _candidate_response(profile)


@router.get("/profiles/{user_id}", response_model=PublicProfileResponse)
def get_public_profile(user_id: UUID, viewer: OptionalUser, db: DbSession):
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("Profile not found.")
    _require_available_account(user)
    role, profile = _profile_for_user(user, db)
    _require_profile_visibility(
        user.id,
        profile.profile_visibility,
        viewer,
        _viewer_recruiter_profile(viewer, db),
    )
    organization = None
    if role == UserRole.RECRUITER:
        organization = db.scalar(
            select(Organization.display_name)
            .join(OrganizationMember)
            .where(
                OrganizationMember.user_id == user.id,
                OrganizationMember.membership_status == MembershipStatus.ACTIVE,
                Organization.is_blacklisted.is_(False),
            )
            .order_by(Organization.display_name)
            .limit(1)
        )
    return _public_profile(user, role, profile, organization)


def _visible_profile(user_id: UUID, viewer: User | None, db: Session):
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("Profile not found.")
    _require_available_account(user)
    role, profile = _profile_for_user(user, db)
    _require_profile_visibility(
        user.id,
        profile.profile_visibility,
        viewer,
        _viewer_recruiter_profile(viewer, db),
    )
    return user, role, profile


def _follow_summary(
    user_id: UUID,
    viewer: User | None,
    db: Session,
) -> FollowSummaryResponse:
    follower_count = db.scalar(
        select(func.count()).select_from(UserFollow).where(UserFollow.followed_id == user_id)
    )
    following_count = db.scalar(
        select(func.count()).select_from(UserFollow).where(UserFollow.follower_id == user_id)
    )
    is_self = viewer is not None and viewer.id == user_id
    is_following = (
        not is_self
        and viewer is not None
        and db.get(UserFollow, (viewer.id, user_id)) is not None
    )
    return FollowSummaryResponse(
        followers_count=follower_count or 0,
        following_count=following_count or 0,
        is_following=is_following,
        is_self=is_self,
    )


def _list_connections(
    user_id: UUID,
    viewer: User | None,
    db: Session,
    *,
    followers: bool,
    skip: int,
    limit: int,
) -> list[ProfileConnectionResponse]:
    _visible_profile(user_id, viewer, db)
    connection_user_id = UserFollow.follower_id if followers else UserFollow.followed_id
    owner_column = UserFollow.followed_id if followers else UserFollow.follower_id
    rows = db.execute(
        select(User, CandidateProfile, RecruiterProfile, UserFollow.created_at)
        .join(User, User.id == connection_user_id)
        .outerjoin(CandidateProfile, CandidateProfile.user_id == User.id)
        .outerjoin(RecruiterProfile, RecruiterProfile.user_id == User.id)
        .where(owner_column == user_id)
        .order_by(desc(UserFollow.created_at))
        .offset(skip)
        .limit(limit)
    ).all()
    viewer_recruiter_profile = _viewer_recruiter_profile(viewer, db)
    connections = []
    for user, candidate_profile, recruiter_profile, followed_at in rows:
        if user is None or user.account_status != AccountStatus.ACTIVE or user.is_blacklisted:
            continue
        if candidate_profile:
            role, profile = UserRole.CANDIDATE, candidate_profile
        elif recruiter_profile:
            role, profile = UserRole.RECRUITER, recruiter_profile
        else:
            continue
        try:
            _require_available_account(user)
            _require_profile_visibility(
                user.id,
                profile.profile_visibility,
                viewer,
                viewer_recruiter_profile,
            )
        except NotFoundError:
            continue
        connections.append(
            ProfileConnectionResponse(
                user_id=user.id,
                full_name=profile.full_name,
                role=role.value,
                avatar_url=signed_profile_image_url(profile.avatar_storage_key),
                followed_at=followed_at,
            )
        )
    return connections


@router.get("/profiles/{user_id}/follow", response_model=FollowSummaryResponse)
def get_follow_summary(user_id: UUID, viewer: OptionalUser, db: DbSession):
    _visible_profile(user_id, viewer, db)
    return _follow_summary(user_id, viewer, db)


@router.post("/profiles/{user_id}/follow", response_model=FollowSummaryResponse)
def follow_profile(user_id: UUID, user: ActiveUser, db: DbSession):
    if user.id == user_id:
        raise ValidationDomainError("You cannot follow your own profile.")
    _visible_profile(user_id, user, db)
    follow = db.get(UserFollow, (user.id, user_id))
    if follow is None:
        db.add(UserFollow(follower_id=user.id, followed_id=user_id))
        db.commit()
    return _follow_summary(user_id, user, db)


@router.delete("/profiles/{user_id}/follow", response_model=FollowSummaryResponse)
def unfollow_profile(user_id: UUID, user: ActiveUser, db: DbSession):
    follow = db.get(UserFollow, (user.id, user_id))
    if follow is not None:
        db.delete(follow)
        db.commit()
    else:
        _visible_profile(user_id, user, db)
    return _follow_summary(user_id, user, db)


@router.get("/profiles/{user_id}/followers", response_model=list[ProfileConnectionResponse])
def list_profile_followers(
    user_id: UUID,
    viewer: OptionalUser,
    db: DbSession,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=50),
):
    return _list_connections(
        user_id,
        viewer,
        db,
        followers=True,
        skip=skip,
        limit=limit,
    )


@router.get("/profiles/{user_id}/following", response_model=list[ProfileConnectionResponse])
def list_profile_following(
    user_id: UUID,
    viewer: OptionalUser,
    db: DbSession,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=50),
):
    return _list_connections(
        user_id,
        viewer,
        db,
        followers=False,
        skip=skip,
        limit=limit,
    )


@router.get("/profiles/{user_id}/updates", response_model=list[ProfileUpdateResponse])
def list_profile_updates(
    user_id: UUID,
    viewer: OptionalUser,
    db: DbSession,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=50),
):
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("Profile not found.")
    _require_available_account(user)
    role, profile = _profile_for_user(user, db)
    _require_profile_visibility(
        user.id,
        profile.profile_visibility,
        viewer,
        _viewer_recruiter_profile(viewer, db),
    )
    updates = db.scalars(
        select(ProfileUpdate)
        .where(ProfileUpdate.author_id == user.id)
        .order_by(desc(ProfileUpdate.created_at))
        .offset(skip)
        .limit(limit)
    ).all()
    return [_update_response(update, user, role, profile) for update in updates]


@router.get("/profiles/updates/feed", response_model=list[ProfileUpdateResponse])
def list_updates_feed(
    viewer: OptionalUser,
    db: DbSession,
    scope: Literal["following", "public"] = Query(default="public"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=50),
):
    if viewer:
        preferences = db.get(UserPreference, viewer.id)
        if preferences and not preferences.network_updates:
            return []
    query = (
        select(ProfileUpdate, User, CandidateProfile, RecruiterProfile)
        .join(User, User.id == ProfileUpdate.author_id)
        .outerjoin(CandidateProfile, CandidateProfile.user_id == User.id)
        .outerjoin(RecruiterProfile, RecruiterProfile.user_id == User.id)
        .where(
            User.account_status == AccountStatus.ACTIVE,
            User.email_verified.is_(True),
            User.is_blacklisted.is_(False),
        )
    )
    if scope == "following":
        if viewer is None:
            return []
        followed_ids = db.scalars(
            select(UserFollow.followed_id).where(UserFollow.follower_id == viewer.id)
        ).all()
        query = query.where(ProfileUpdate.author_id.in_([viewer.id, *followed_ids]))
    rows = db.execute(
        query.order_by(desc(ProfileUpdate.created_at)).offset(skip).limit(limit)
    ).all()
    updates = []
    viewer_recruiter_profile = _viewer_recruiter_profile(viewer, db)
    for update, user, candidate_profile, recruiter_profile in rows:
        if candidate_profile:
            role, profile = UserRole.CANDIDATE, candidate_profile
        elif recruiter_profile:
            role, profile = UserRole.RECRUITER, recruiter_profile
        else:
            continue
        try:
            _require_profile_visibility(
                user.id,
                profile.profile_visibility,
                viewer,
                viewer_recruiter_profile,
            )
        except NotFoundError:
            continue
        updates.append(_update_response(update, user, role, profile))
    return updates


@router.post("/profiles/me/updates", response_model=ProfileUpdateResponse, status_code=201)
def create_profile_update(req: ProfileUpdateCreate, user: ActiveUser, db: DbSession):
    role, profile = _profile_for_user(user, db)
    update = ProfileUpdate(
        author_id=user.id,
        content=req.content,
        update_type=req.update_type,
        metadata_json=(
            req.metadata.model_dump(mode="json", exclude_none=True)
            if req.metadata
            else {}
        ),
    )
    db.add(update)
    db.commit()
    db.refresh(update)
    return _update_response(update, user, role, profile)


@router.post(
    "/profiles/me/updates/{update_id}/media",
    response_model=ProfileUpdateResponse,
    status_code=201,
)
async def upload_update_media(
    update_id: UUID,
    user: ActiveUser,
    db: DbSession,
    file: UploadFile = File(...),
):
    update = db.get(ProfileUpdate, update_id)
    if update is None:
        raise NotFoundError("Update not found.")
    if update.author_id != user.id:
        raise AuthorizationError("You can only add media to your own updates.")
    content = await file.read(MAX_UPDATE_VIDEO_SIZE_BYTES + 1)
    mime_type = (file.content_type or "").lower()
    extension = validate_update_media(content, mime_type)
    storage_key = f"profiles/{user.id}/updates/{update.id}/{uuid4()}{extension}"
    storage().put(storage_key, content, mime_type)
    old_key = update.media_storage_key
    update.media_storage_key = storage_key
    update.media_type = mime_type
    db.commit()
    db.refresh(update)
    if old_key:
        storage().delete(old_key)
    role, profile = _profile_for_user(user, db)
    return _update_response(update, user, role, profile)


@router.delete("/profiles/me/updates/{update_id}/media", status_code=204)
def delete_update_media(update_id: UUID, user: ActiveUser, db: DbSession):
    update = db.get(ProfileUpdate, update_id)
    if update is None:
        raise NotFoundError("Update not found.")
    if update.author_id != user.id:
        raise AuthorizationError("You can only remove media from your own updates.")
    old_key = update.media_storage_key
    update.media_storage_key = None
    update.media_type = None
    db.commit()
    if old_key:
        storage().delete(old_key)


@router.post(
    "/profiles/me/updates/{update_id}/verification",
    response_model=ProfileUpdateResponse,
    status_code=202,
)
def request_update_verification(update_id: UUID, user: ActiveUser, db: DbSession):
    update = db.get(ProfileUpdate, update_id)
    if update is None:
        raise NotFoundError("Update not found.")
    if update.author_id != user.id:
        raise AuthorizationError("You can only verify your own updates.")
    role, profile = _profile_for_user(user, db)
    if role != UserRole.CANDIDATE or update.update_type != "internship":
        raise ValidationDomainError("Verification requests are currently available for internship updates.")
    if update.verification_status in {
        VerificationStatus.PENDING,
        VerificationStatus.IN_REVIEW,
        VerificationStatus.VERIFIED,
    }:
        raise ConflictError("This internship update already has an active or completed verification.")
    verification_case = VerificationCase(
        subject_type=VerificationSubjectType.CANDIDATE,
        candidate_user_id=user.id,
        verification_type=VerificationType.EMPLOYMENT_HISTORY,
        status=VerificationStatus.PENDING,
        automated_checks={
            "profile_update_id": str(update.id),
            "update_type": update.update_type,
            "metadata": update.metadata_json,
        },
    )
    update.verification_status = VerificationStatus.PENDING
    db.add(verification_case)
    db.commit()
    db.refresh(update)
    return _update_response(update, user, role, profile)


@router.delete("/profiles/me/updates/{update_id}", status_code=204)
def delete_profile_update(update_id: UUID, user: ActiveUser, db: DbSession):
    update = db.get(ProfileUpdate, update_id)
    if update is None:
        raise NotFoundError("Update not found.")
    if update.author_id != user.id:
        raise AuthorizationError("You can only remove your own updates.")
    media_key = update.media_storage_key
    db.delete(update)
    db.commit()
    if media_key:
        storage().delete(media_key)
