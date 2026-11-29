"""Auth API routes: register, login, refresh, logout, verify email, password reset/change, me."""
from __future__ import annotations

from fastapi import APIRouter, Cookie, Response

from app.core.config import settings
from app.core.permissions import ActiveUser, CurrentUser, DbSession
from app.schemas.auth import (
    EmailVerifyRequest,
    LoginRequest,
    MeResponse,
    PasswordChangeRequest,
    PasswordResetCompleteRequest,
    PasswordResetInitRequest,
    RegisterRequest,
    TokenResponse,
)
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])

_COOKIE = settings.REFRESH_COOKIE_NAME
_COOKIE_MAX_AGE = settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400


@router.post("/register", response_model=MeResponse, status_code=201)
def register(req: RegisterRequest, db: DbSession):
    return auth_service.register_user(req, db)


@router.post("/login", response_model=TokenResponse)
def login(req: LoginRequest, response: Response, db: DbSession):
    token_resp, raw_refresh = auth_service.login_user(req, db)
    response.set_cookie(
        key=_COOKIE,
        value=raw_refresh,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=_COOKIE_MAX_AGE,
        path="/api/v1/auth",
    )
    return token_resp


@router.post("/refresh", response_model=TokenResponse)
def refresh(response: Response, db: DbSession, refresh_token: str | None = Cookie(default=None, alias=_COOKIE)):
    from app.core.exceptions import AuthenticationError
    if not refresh_token:
        raise AuthenticationError("Refresh token cookie not found.")
    token_resp, raw_refresh = auth_service.refresh_tokens(refresh_token, db)
    response.set_cookie(
        key=_COOKIE,
        value=raw_refresh,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=_COOKIE_MAX_AGE,
        path="/api/v1/auth",
    )
    return token_resp


@router.post("/logout", status_code=204)
def logout(response: Response, db: DbSession, refresh_token: str | None = Cookie(default=None, alias=_COOKIE)):
    if refresh_token:
        auth_service.logout_user(refresh_token, db)
    response.delete_cookie(_COOKIE, path="/api/v1/auth")


@router.post("/verify-email", status_code=204)
def verify_email(req: EmailVerifyRequest, db: DbSession):
    auth_service.verify_email(req.token, db)


@router.post("/resend-verification")
def resend_verification(req: PasswordResetInitRequest, db: DbSession):
    link = auth_service.resend_verification_email(req.email, db)
    if settings.APP_ENV.lower() != "production" and link:
        return {"verification_required": True, "dev_verification_link": link}
    return {"verification_required": True}


@router.post("/password-reset/initiate", status_code=204)
def password_reset_initiate(req: PasswordResetInitRequest, db: DbSession):
    auth_service.initiate_password_reset(req.email, db)


@router.post("/password-reset/complete", status_code=204)
def password_reset_complete(req: PasswordResetCompleteRequest, db: DbSession):
    auth_service.complete_password_reset(req.token, req.new_password, db)


@router.post("/change-password", status_code=204)
def change_password(req: PasswordChangeRequest, user: ActiveUser, db: DbSession):
    auth_service.change_password(user, req.current_password, req.new_password, db)


@router.get("/me", response_model=MeResponse)
def me(user: CurrentUser):
    return auth_service.get_me(user)
