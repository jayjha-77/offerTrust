from fastapi import APIRouter, HTTPException, status
from fastapi.responses import RedirectResponse

from app.api.v1.routes.admin import router as admin_router
from app.api.v1.routes.applications import router as applications_router
from app.api.v1.routes.auth import router as auth_router
from app.api.v1.routes.consent import router as consent_router
from app.api.v1.routes.directory import router as directory_router
from app.api.v1.routes.fraud import router as fraud_router
from app.api.v1.routes.jobs import router as jobs_router
from app.api.v1.routes.notifications import router as notifications_router
from app.api.v1.routes.offers import router as offers_router
from app.api.v1.routes.organizations import router as organizations_router
from app.api.v1.routes.profiles import router as profiles_router
from app.api.v1.routes.settings import router as settings_router
from app.api.v1.routes.verification import router as verification_router
from app.core.config import settings
from app.storage.adapter import storage

api_router = APIRouter()


@api_router.get("/health", tags=["system"])
def health_check() -> dict[str, str]:
    """Liveness check endpoint."""
    return {"status": "ok", "service": "offertrust-api"}


api_router.include_router(auth_router)
api_router.include_router(profiles_router)
api_router.include_router(settings_router)
api_router.include_router(organizations_router)
api_router.include_router(jobs_router)
api_router.include_router(applications_router)
api_router.include_router(offers_router)
api_router.include_router(consent_router)
api_router.include_router(directory_router)
api_router.include_router(notifications_router)
api_router.include_router(fraud_router)
api_router.include_router(admin_router)
api_router.include_router(verification_router)


@api_router.get("/storage/download", tags=["storage"], include_in_schema=False)
def signed_storage_download(
    key: str,
    expires: int,
    sig: str,
) -> object:
    if not storage().verify_download_url(key, expires, sig):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid or expired download URL.")
    if settings.STORAGE_BACKEND == "s3":
        return RedirectResponse(storage().generate_download_url(key), status_code=307)
    from pathlib import Path

    from fastapi.responses import FileResponse
    base = Path(settings.LOCAL_STORAGE_DIR).resolve()
    target = (base / key).resolve()
    if base not in target.parents:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid storage key.")
    if not target.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Storage object not found.")
    return FileResponse(target)
