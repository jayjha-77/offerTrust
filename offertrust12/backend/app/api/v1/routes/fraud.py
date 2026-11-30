from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.core.database import utc_now
from app.core.exceptions import InvalidStateTransitionError, NotFoundError
from app.core.permissions import ActiveUser, AdminUser, DbSession
from app.models.enums import (
    BlacklistStatus,
    FraudReportStatus,
    FraudTargetType,
    InvestigationDecision,
)
from app.models.fraud import BlacklistEntry, FraudReport, Investigation
from app.models.organization import Organization
from app.models.user import User

router = APIRouter(prefix="/fraud", tags=["fraud"])


class FraudReportCreate(BaseModel):
    target_type: FraudTargetType
    target_id: UUID
    reason: str = Field(min_length=3, max_length=255)
    description: str = Field(min_length=10)


class FraudReportDecision(BaseModel):
    decision: InvestigationDecision
    reason: str = Field(min_length=3, max_length=1000)


@router.post("/reports", status_code=201)
def create_report(req: FraudReportCreate, user: ActiveUser, db: DbSession):
    report = FraudReport(reporter_id=user.id, **req.model_dump())
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


@router.get("/reports")
def my_reports(user: ActiveUser, db: DbSession):
    return db.scalars(select(FraudReport).where(FraudReport.reporter_id == user.id)).all()


@router.get("/reports/admin")
def admin_reports(user: AdminUser, db: DbSession):
    return db.scalars(select(FraudReport).order_by(FraudReport.created_at.desc())).all()


@router.post("/reports/{report_id}/investigate")
def start_investigation(report_id: UUID, user: AdminUser, db: DbSession):
    report = db.get(FraudReport, report_id)
    if not report:
        raise NotFoundError("Fraud report not found.")
    if report.status != FraudReportStatus.SUBMITTED:
        raise InvalidStateTransitionError("Only submitted reports can begin investigation.")
    investigation = Investigation(report_id=report.id, reviewer_id=user.id)
    report.status = FraudReportStatus.UNDER_INVESTIGATION
    db.add(investigation)
    db.commit()
    db.refresh(investigation)
    return investigation


@router.post("/reports/{report_id}/decision")
def decide_investigation(report_id: UUID, req: FraudReportDecision, user: AdminUser, db: DbSession):
    report = db.get(FraudReport, report_id)
    if not report:
        raise NotFoundError("Fraud report not found.")
    investigation = db.scalar(
        select(Investigation).where(Investigation.report_id == report.id)
    )
    if not investigation:
        raise InvalidStateTransitionError("Start an investigation before recording a decision.")
    if investigation.closed_at is not None:
        raise InvalidStateTransitionError("This investigation is already closed.")
    if req.decision not in {
        InvestigationDecision.NO_ACTION,
        InvestigationDecision.WARNING,
        InvestigationDecision.BLACKLIST,
    }:
        raise InvalidStateTransitionError(
            "This investigation decision is not supported by the current workflow."
        )

    blacklisted_subject = None
    if req.decision == InvestigationDecision.BLACKLIST:
        if report.target_type in {FraudTargetType.CANDIDATE, FraudTargetType.RECRUITER}:
            blacklisted_subject = db.get(User, report.target_id)
            if not blacklisted_subject:
                raise NotFoundError("Reported account not found.")
        elif report.target_type == FraudTargetType.ORGANIZATION:
            blacklisted_subject = db.get(Organization, report.target_id)
            if not blacklisted_subject:
                raise NotFoundError("Reported organization not found.")
        else:
            raise InvalidStateTransitionError(
                "Only candidate, recruiter, and organization reports can be blacklisted."
            )

    investigation.reviewer_id = user.id
    investigation.decision = req.decision
    investigation.decision_reason = req.reason
    investigation.closed_at = utc_now()
    if req.decision == InvestigationDecision.BLACKLIST:
        report.status = FraudReportStatus.RESOLVED_SUBSTANTIATED
        blacklisted_subject.is_blacklisted = True
        db.add(
            BlacklistEntry(
                subject_type=report.target_type,
                subject_id=report.target_id,
                investigation_id=investigation.id,
                reason=req.reason,
                approved_by=user.id,
                status=BlacklistStatus.ACTIVE,
            )
        )
    elif req.decision in {
        InvestigationDecision.NO_ACTION,
    }:
        report.status = FraudReportStatus.RESOLVED_UNSUBSTANTIATED
    else:
        report.status = FraudReportStatus.RESOLVED_SUBSTANTIATED
    db.commit()
    db.refresh(investigation)
    return investigation
