from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.core.permissions import ActiveUser, AdminUser, DbSession
from app.models.enums import FraudTargetType
from app.models.fraud import FraudReport

router = APIRouter(prefix="/fraud", tags=["fraud"])


class FraudReportCreate(BaseModel):
    target_type: FraudTargetType
    target_id: UUID
    reason: str = Field(min_length=3, max_length=255)
    description: str = Field(min_length=10)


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
