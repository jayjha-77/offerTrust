from uuid import UUID

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.core.database import utc_now
from app.core.exceptions import NotFoundError
from app.core.permissions import ActiveUser, DbSession
from app.models.notification import Notification

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
def list_notifications(
    user: ActiveUser,
    db: DbSession,
    unread_only: bool = False,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
):
    q = select(Notification).where(Notification.user_id == user.id)
    if unread_only:
        q = q.where(Notification.is_read.is_(False))
    return db.scalars(
        q.order_by(Notification.created_at.desc()).offset(skip).limit(limit)
    ).all()


@router.post("/{notification_id}/read")
def mark_read(notification_id: UUID, user: ActiveUser, db: DbSession):
    notification = db.get(Notification, notification_id)
    if not notification or notification.user_id != user.id:
        raise NotFoundError("Notification not found.")
    notification.is_read = True
    notification.read_at = utc_now()
    db.commit()
    db.refresh(notification)
    return notification
