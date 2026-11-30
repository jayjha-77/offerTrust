from uuid import UUID

from fastapi import APIRouter
from sqlalchemy import select

from app.core.exceptions import (
    AuthorizationError,
    ConflictError,
    InvalidStateTransitionError,
    NotFoundError,
)
from app.core.permissions import CandidateUser, DbSession, RecruiterUser
from app.models.application import JobApplication
from app.models.enums import (
    ApplicationStatus,
    JobStatus,
    MembershipStatus,
    OrganizationRole,
    UserRole,
)
from app.models.job import Job
from app.models.organization import OrganizationMember
from app.schemas.application import (
    ApplicationCreate,
    ApplicationResponse,
    ApplicationStatusUpdate,
)

router = APIRouter(prefix="/applications", tags=["applications"])


def _require_job_owner(job: Job, user, db) -> None:
    if UserRole.ADMIN in {role.role for role in user.roles}:
        return
    member = db.scalar(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == job.organization_id,
            OrganizationMember.user_id == user.id,
            OrganizationMember.organization_role.in_([
                OrganizationRole.OWNER,
                OrganizationRole.ORG_ADMIN,
                OrganizationRole.RECRUITER,
            ]),
            OrganizationMember.membership_status == MembershipStatus.ACTIVE,
        )
    )
    if not member:
        raise AuthorizationError("You do not have permission to manage applications for this job.")


@router.post("/jobs/{job_id}", response_model=ApplicationResponse, status_code=201)
def apply_for_job(job_id: UUID, req: ApplicationCreate, user: CandidateUser, db: DbSession):
    job = db.get(Job, job_id)
    if not job or job.status != JobStatus.PUBLISHED:
        raise NotFoundError("Published job not found.")
    existing = db.scalar(
        select(JobApplication).where(
            JobApplication.job_id == job_id,
            JobApplication.candidate_id == user.id,
        )
    )
    if existing:
        raise ConflictError("You have already applied for this job.")
    application = JobApplication(
        job_id=job_id,
        candidate_id=user.id,
        cover_letter=req.cover_letter,
        status=ApplicationStatus.APPLIED,
    )
    db.add(application)
    db.commit()
    db.refresh(application)
    return application


@router.get("/mine", response_model=list[ApplicationResponse])
def list_my_applications(user: CandidateUser, db: DbSession):
    return db.scalars(
        select(JobApplication)
        .where(JobApplication.candidate_id == user.id)
        .order_by(JobApplication.submitted_at.desc())
    ).all()


@router.get("/recruiter", response_model=list[ApplicationResponse])
def list_recruiter_applications(user: RecruiterUser, db: DbSession):
    memberships = db.scalars(
        select(OrganizationMember.organization_id).where(
            OrganizationMember.user_id == user.id,
            OrganizationMember.organization_role.in_([
                OrganizationRole.OWNER,
                OrganizationRole.ORG_ADMIN,
                OrganizationRole.RECRUITER,
            ]),
            OrganizationMember.membership_status == MembershipStatus.ACTIVE,
        )
    ).all()
    if not memberships:
        return []
    job_ids = db.scalars(select(Job.id).where(Job.organization_id.in_(memberships))).all()
    if not job_ids:
        return []
    return db.scalars(
        select(JobApplication)
        .where(JobApplication.job_id.in_(job_ids))
        .order_by(JobApplication.submitted_at.desc())
    ).all()


@router.post("/{application_id}/withdraw", response_model=ApplicationResponse)
def withdraw_application(application_id: UUID, user: CandidateUser, db: DbSession):
    application = db.get(JobApplication, application_id)
    if not application or application.candidate_id != user.id:
        raise NotFoundError("Application not found.")
    if application.status in (ApplicationStatus.SELECTED, ApplicationStatus.WITHDRAWN):
        raise InvalidStateTransitionError("This application cannot be withdrawn.")
    application.status = ApplicationStatus.WITHDRAWN
    db.commit()
    db.refresh(application)
    return application


@router.get("/jobs/{job_id}", response_model=list[ApplicationResponse])
def list_job_applications(job_id: UUID, user: RecruiterUser, db: DbSession):
    job = db.get(Job, job_id)
    if not job:
        raise NotFoundError("Job not found.")
    _require_job_owner(job, user, db)
    return db.scalars(
        select(JobApplication)
        .where(JobApplication.job_id == job_id)
        .order_by(JobApplication.submitted_at.desc())
    ).all()


@router.patch("/{application_id}/status", response_model=ApplicationResponse)
def update_application_status(application_id: UUID, req: ApplicationStatusUpdate, user: RecruiterUser, db: DbSession):
    application = db.get(JobApplication, application_id)
    if not application:
        raise NotFoundError("Application not found.")
    job = db.get(Job, application.job_id)
    _require_job_owner(job, user, db)
    next_status = ApplicationStatus(req.status)
    allowed = {
        ApplicationStatus.APPLIED: {ApplicationStatus.UNDER_REVIEW, ApplicationStatus.REJECTED},
        ApplicationStatus.UNDER_REVIEW: {ApplicationStatus.SHORTLISTED, ApplicationStatus.REJECTED},
        ApplicationStatus.SHORTLISTED: {ApplicationStatus.SELECTED, ApplicationStatus.REJECTED},
    }
    if next_status not in allowed.get(application.status, set()):
        raise InvalidStateTransitionError(
            f"Cannot transition application from '{application.status.value}' to '{next_status.value}'."
        )
    application.status = next_status
    db.commit()
    db.refresh(application)
    return application
