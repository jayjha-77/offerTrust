from fastapi import APIRouter

from app.core.database import utc_now
from app.core.permissions import ActiveUser, DbSession
from app.models.profile_activity import UserPreference
from app.schemas.profile_activity import UserPreferencesResponse, UserPreferencesUpdate

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("", response_model=UserPreferencesResponse)
def get_settings(user: ActiveUser, db: DbSession):
    preferences = db.get(UserPreference, user.id)
    if preferences is None:
        return UserPreferencesResponse(user_id=user.id)
    return UserPreferencesResponse(
        user_id=preferences.user_id,
        theme=preferences.theme,
        email_updates=preferences.email_updates,
        network_updates=preferences.network_updates,
        updated_at=preferences.updated_at,
    )


@router.put("", response_model=UserPreferencesResponse)
def update_settings(req: UserPreferencesUpdate, user: ActiveUser, db: DbSession):
    preferences = db.get(UserPreference, user.id)
    if preferences is None:
        preferences = UserPreference(user_id=user.id)
        db.add(preferences)
    preferences.theme = req.theme
    preferences.email_updates = req.email_updates
    preferences.network_updates = req.network_updates
    preferences.updated_at = utc_now()
    db.commit()
    db.refresh(preferences)
    return UserPreferencesResponse.model_validate(
        {
            "user_id": preferences.user_id,
            "theme": preferences.theme,
            "email_updates": preferences.email_updates,
            "network_updates": preferences.network_updates,
            "updated_at": preferences.updated_at,
        }
    )
