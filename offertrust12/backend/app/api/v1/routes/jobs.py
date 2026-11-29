"""Job routes: create, list, get, update, publish, close, matches, recommendations."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import utc_now
from app.core.exceptions import (
    AuthorizationError,
    InvalidStateTransitionError,
    NotFoundError,
)
from app.core.permissions import CandidateUser, DbSession, RecruiterUser
from app.models.enums import (
    JobStatus,
    MembershipStatus,
    OrganizationRole,
    UserRole,
    VerificationStatus,
)
from app.models.job import Job, JobMatch, JobSkill, JobTag
from app.models.organization import Organization, OrganizationMember
from app.models.skill import Skill
from app.schemas.job import (
    JobCreate,
    JobListResponse,
    JobResponse,
    JobUpdate,
    MatchResult,
)
from app.services import matching_service

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _require_job_owner(job: Job, user, db: Session) -> None:
    user_roles = {r.role for r in user.roles}
    if UserRole.ADMIN in user_roles:
        return
    member = db.scalar(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == job.organization_id,
            OrganizationMember.user_id == user.id,
            OrganizationMember.organization_role.in_(
                [OrganizationRole.OWNER, OrganizationRole.ORG_ADMIN, OrganizationRole.RECRUITER]
            ),
            OrganizationMember.membership_status == MembershipStatus.ACTIVE,
        )
    )
    if not member:
        raise AuthorizationError("You do not have permission to modify this job.")


@router.post("", response_model=JobResponse, status_code=201)
def create_job(req: JobCreate, user: RecruiterUser, db: DbSession):
    org = db.get(Organization, req.organization_id)
    if not org:
        raise NotFoundError("Organization not found.")
    user_roles = {r.role for r in user.roles}
    if UserRole.ADMIN not in user_roles:
        membership = db.scalar(
            select(OrganizationMember).where(
                OrganizationMember.organization_id == req.organization_id,
                OrganizationMember.user_id == user.id,
                OrganizationMember.organization_role.in_(
                    [OrganizationRole.OWNER, OrganizationRole.ORG_ADMIN, OrganizationRole.RECRUITER]
                ),
                OrganizationMember.membership_status == MembershipStatus.ACTIVE,
            )
        )
        if not membership:
            raise AuthorizationError("You do not have permission to publish jobs for this organization.")
    job = Job(
        created_by=user.id,
        **req.model_dump(exclude={"skill_ids", "tags"}),
    )
    db.add(job)
    db.flush()
    for skill_id in req.skill_ids:
        skill = db.get(Skill, skill_id)
        if skill:
            db.add(JobSkill(job_id=job.id, skill_id=skill_id, is_required=True, weight=1.0))
    for tag in req.tags:
        db.add(JobTag(job_id=job.id, tag=tag.lower()))
    db.commit()
    db.refresh(job)
    return job


@router.get("", response_model=JobListResponse)
def list_jobs(
    db: DbSession,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
):
    filters = (
        Job.status == JobStatus.PUBLISHED,
        Organization.verification_status == VerificationStatus.VERIFIED,
        Organization.is_blacklisted.is_(False),
    )
    q = select(Job).join(Organization).where(*filters).order_by(Job.published_at.desc())
    total = db.scalar(select(func.count()).select_from(Job).join(Organization).where(*filters))
    items = db.scalars(q.offset(skip).limit(limit)).all()
    return JobListResponse(items=list(items), total=total or 0, page=skip // limit + 1, page_size=limit)


@router.get("/mine", response_model=JobListResponse)
def list_my_jobs(user: RecruiterUser, db: DbSession, skip: int = Query(default=0, ge=0), limit: int = Query(default=100, ge=1, le=100)):
    memberships = db.scalars(
        select(OrganizationMember.organization_id).where(
            OrganizationMember.user_id == user.id,
            OrganizationMember.membership_status == MembershipStatus.ACTIVE,
        )
    ).all()
    if not memberships:
        return JobListResponse(items=[], total=0, page=1, page_size=limit)
    filters = (Job.organization_id.in_(memberships),)
    total = db.scalar(select(func.count()).select_from(Job).where(*filters)) or 0
    items = db.scalars(
        select(Job).where(*filters).order_by(Job.updated_at.desc()).offset(skip).limit(limit)
    ).all()
    return JobListResponse(items=list(items), total=total, page=skip // limit + 1, page_size=limit)


@router.get("/{job_id}", response_model=JobResponse)
def get_job(job_id: UUID, db: DbSession):
    job = db.scalar(
        select(Job)
        .join(Organization)
        .where(
            Job.id == job_id,
            Job.status == JobStatus.PUBLISHED,
            Organization.verification_status == VerificationStatus.VERIFIED,
            Organization.is_blacklisted.is_(False),
        )
    )
    if job is None:
        raise NotFoundError("Job not found.")
    return job


@router.patch("/{job_id}", response_model=JobResponse)
def update_job(job_id: UUID, req: JobUpdate, user: RecruiterUser, db: DbSession):
    job = db.get(Job, job_id)
    if not job:
        raise NotFoundError("Job not found.")
    _require_job_owner(job, user, db)
    for field, value in req.model_dump(exclude_none=True).items():
        setattr(job, field, value)
    db.commit()
    db.refresh(job)
    return job


@router.post("/{job_id}/publish", response_model=JobResponse)
def publish_job(job_id: UUID, user: RecruiterUser, db: DbSession):
    job = db.get(Job, job_id)
    if not job:
        raise NotFoundError("Job not found.")
    _require_job_owner(job, user, db)
    organization = db.get(Organization, job.organization_id)
    if organization.verification_status != VerificationStatus.VERIFIED or organization.is_blacklisted:
        raise InvalidStateTransitionError(
            "Jobs can only be published for verified organizations that are not blacklisted."
        )
    if job.status not in (JobStatus.DRAFT, JobStatus.PAUSED):
        raise InvalidStateTransitionError(f"Cannot publish a job in '{job.status.value}' status.")
    job.status = JobStatus.PUBLISHED
    job.published_at = utc_now()
    db.commit()
    db.refresh(job)
    return job


@router.post("/{job_id}/close", response_model=JobResponse)
def close_job(job_id: UUID, user: RecruiterUser, db: DbSession):
    job = db.get(Job, job_id)
    if not job:
        raise NotFoundError("Job not found.")
    _require_job_owner(job, user, db)
    if job.status == JobStatus.CLOSED:
        raise InvalidStateTransitionError("Job is already closed.")
    job.status = JobStatus.CLOSED
    db.commit()
    db.refresh(job)
    return job


@router.get("/{job_id}/matches", response_model=list[MatchResult])
def get_job_matches(
    job_id: UUID,
    user: RecruiterUser,
    db: DbSession,
    limit: int = Query(default=10, ge=1, le=100),
):
    job = db.get(Job, job_id)
    if not job:
        raise NotFoundError("Job not found.")
    _require_job_owner(job, user, db)
    matches = db.scalars(
        select(JobMatch)
        .where(JobMatch.job_id == job_id)
        .order_by(JobMatch.match_score.desc())
        .limit(limit)
    ).all()
    return [
        MatchResult(
            job_id=m.job_id,
            candidate_id=m.candidate_id,
            score=m.match_score,
            matched_skills=m.matched_skills or [],
            missing_skills=[],
        )
        for m in matches
    ]


@router.post("/recommendations/refresh")
def refresh_my_recommendations(user: CandidateUser, db: DbSession):
    published = db.scalars(
        select(Job)
        .join(Organization)
        .where(
            Job.status == JobStatus.PUBLISHED,
            Organization.verification_status == VerificationStatus.VERIFIED,
            Organization.is_blacklisted.is_(False),
        )
        .order_by(Job.published_at.desc())
        .limit(100)
    ).all()
    results = []
    for job in published:
        match = matching_service.compute_match(job.id, user.id, db)
        if match.score > 0:
            results.append(match)
            existing = db.scalar(
                select(JobMatch).where(
                    JobMatch.job_id == job.id,
                    JobMatch.candidate_id == user.id,
                )
            )
            if existing:
                existing.match_score = match.score
                existing.matched_skills = match.matched_skills
                existing.match_details = match.details
            else:
                db.add(JobMatch(
                    job_id=job.id,
                    candidate_id=user.id,
                    match_score=match.score,
                    matched_skills=match.matched_skills,
                    match_details=match.details,
                ))
    db.commit()
    results.sort(key=lambda item: item.score, reverse=True)
    return results[:20]
