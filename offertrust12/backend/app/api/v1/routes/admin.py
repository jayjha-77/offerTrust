from fastapi import APIRouter
from sqlalchemy import func, select

from app.core.permissions import AdminUser, DbSession
from app.models.job import Job
from app.models.offer import Offer
from app.models.organization import Organization
from app.models.user import User

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/analytics")
def platform_analytics(user: AdminUser, db: DbSession):
    return {
        "users": db.scalar(select(func.count()).select_from(User)) or 0,
        "organizations": db.scalar(select(func.count()).select_from(Organization)) or 0,
        "jobs": db.scalar(select(func.count()).select_from(Job)) or 0,
        "offers": db.scalar(select(func.count()).select_from(Offer)) or 0,
    }
