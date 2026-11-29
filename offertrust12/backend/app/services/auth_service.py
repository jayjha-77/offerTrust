"""Authentication service: register, login, token refresh, logout, email verification, password reset."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import utc_now
from app.core.exceptions import (
    AuthenticationError,
    ConflictError,
    ValidationDomainError,
)
from app.core.security import (
    create_access_token,
    create_email_token,
    create_refresh_token,
    hash_opaque_token,
    hash_password,
    password_needs_rehash,
    verify_password,
)
from app.models.enums import AccountStatus, UserRole
from app.models.profile import CandidateProfile, RecruiterProfile
from app.models.user import RefreshToken, User, UserRoleAssignment
from app.schemas.auth import (
    LoginRequest,
    MeResponse,
    RegisterRequest,
    TokenResponse,
)
from app.services.email_service import (
    build_verification_link,
    send_password_reset_email,
    send_verification_email,
)


def _is_expired(expires_at: datetime | None) -> bool:
    if expires_at is None:
        return False
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    return expires_at < utc_now()


def register_user(req: RegisterRequest, db: Session) -> MeResponse:
    """Create a new user account with the given role and send verification email."""
    existing = db.scalar(select(User).where(func.lower(User.email) == str(req.email).lower()))
    if existing:
        raise ConflictError("An account with this email already exists.")

    # Map role string to enum
    role_map = {"candidate": UserRole.CANDIDATE, "recruiter": UserRole.RECRUITER}
    if req.role not in role_map:
        raise ValidationDomainError(f"Invalid role: {req.role}")
    role = role_map[req.role]

    user = User(
        email=req.email,
        password_hash=hash_password(req.password),
        full_name=req.full_name,
        account_status=(
            AccountStatus.PENDING
            if settings.AUTH_REQUIRE_EMAIL_VERIFICATION
            else AccountStatus.ACTIVE
        ),
        email_verified=not settings.AUTH_REQUIRE_EMAIL_VERIFICATION,
    )
    db.add(user)
    db.flush()

    db.add(UserRoleAssignment(user_id=user.id, role=role))

    # Create profile skeleton
    if role == UserRole.CANDIDATE:
        db.add(CandidateProfile(user_id=user.id, full_name=req.full_name))
    else:
        db.add(RecruiterProfile(user_id=user.id, full_name=req.full_name))

    if settings.AUTH_REQUIRE_EMAIL_VERIFICATION:
        raw_token, token_hash = create_email_token()
        user.email_verification_token_hash = token_hash
        user.email_verification_expires_at = utc_now() + timedelta(hours=24)
    db.commit()
    db.refresh(user)

    if settings.AUTH_REQUIRE_EMAIL_VERIFICATION:
        send_verification_email(user.email, raw_token)

    response = _me_response(user)
    if settings.AUTH_REQUIRE_EMAIL_VERIFICATION and settings.APP_ENV.lower() != "production":
        return response.model_copy(
            update={"dev_verification_link": build_verification_link(raw_token)}
        )
    return response


def login_user(req: LoginRequest, db: Session) -> tuple[TokenResponse, str]:
    """Authenticate user. Returns (TokenResponse, raw_refresh_token)."""
    user = db.scalar(select(User).where(func.lower(User.email) == str(req.email).lower()))
    if not user or not verify_password(req.password, user.password_hash):
        raise AuthenticationError("Invalid email or password.")
    if user.is_blacklisted:
        raise AuthenticationError("Account is blacklisted.", error_code="account_blacklisted")
    if user.account_status == AccountStatus.SUSPENDED:
        raise AuthenticationError("Account is suspended.", error_code="account_suspended")
    if settings.AUTH_REQUIRE_EMAIL_VERIFICATION and not user.email_verified:
        raise AuthenticationError(
            "Verify your email before signing in.",
            error_code="email_not_verified",
        )

    # Optionally rehash
    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(req.password)

    user.last_login_at = utc_now()
    if not settings.AUTH_REQUIRE_EMAIL_VERIFICATION:
        user.email_verified = True
        user.email_verification_token_hash = None
        user.email_verification_expires_at = None
    if user.account_status == AccountStatus.PENDING:
        user.account_status = AccountStatus.ACTIVE

    raw_refresh, refresh_hash = create_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=refresh_hash,
            expires_at=utc_now() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )
    )
    db.commit()
    db.refresh(user)

    roles = [r.role.value for r in user.roles]
    access_token = create_access_token(str(user.id), roles)
    expire_seconds = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    return TokenResponse(access_token=access_token, expires_in=expire_seconds), raw_refresh


def refresh_tokens(raw_token: str, db: Session) -> tuple[TokenResponse, str]:
    """Rotate refresh token. Returns (new TokenResponse, new raw_refresh_token)."""
    token_hash = hash_opaque_token(raw_token)
    stored = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    if not stored or stored.revoked_at is not None:
        raise AuthenticationError("Invalid or revoked refresh token.")
    if _is_expired(stored.expires_at):
        raise AuthenticationError("Refresh token has expired.")

    # Revoke old token
    stored.revoked_at = utc_now()

    user = db.get(User, stored.user_id)
    if not user:
        raise AuthenticationError("User not found.")
    if user.is_blacklisted or user.account_status != AccountStatus.ACTIVE:
        raise AuthenticationError("Account is not permitted to refresh credentials.")

    raw_refresh, refresh_hash = create_refresh_token()
    new_token = RefreshToken(
        user_id=user.id,
        token_hash=refresh_hash,
        expires_at=utc_now() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )
    db.add(new_token)
    db.flush()
    stored.replaced_by_id = new_token.id
    db.commit()
    db.refresh(user)

    roles = [r.role.value for r in user.roles]
    access_token = create_access_token(str(user.id), roles)
    expire_seconds = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    return TokenResponse(access_token=access_token, expires_in=expire_seconds), raw_refresh


def logout_user(raw_token: str, db: Session) -> None:
    """Revoke a specific refresh token."""
    token_hash = hash_opaque_token(raw_token)
    stored = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    if stored and stored.revoked_at is None:
        stored.revoked_at = utc_now()
        db.commit()


def verify_email(raw_token: str, db: Session) -> None:
    """Mark email as verified using the one-time token."""
    token_hash = hash_opaque_token(raw_token)
    user = db.scalar(
        select(User).where(User.email_verification_token_hash == token_hash)
    )
    if not user:
        raise AuthenticationError("Invalid email verification token.")
    if _is_expired(user.email_verification_expires_at):
        raise AuthenticationError("Email verification token has expired.")
    user.email_verified = True
    user.email_verification_token_hash = None
    user.email_verification_expires_at = None
    if user.account_status == AccountStatus.PENDING:
        user.account_status = AccountStatus.ACTIVE
    db.commit()


def resend_verification_email(email: str, db: Session) -> str | None:
    """Generate a fresh verification token; response remains silent for unknown users."""
    user = db.scalar(select(User).where(func.lower(User.email) == email.lower()))
    if not user or user.email_verified:
        return None
    raw_token, token_hash = create_email_token()
    user.email_verification_token_hash = token_hash
    user.email_verification_expires_at = utc_now() + timedelta(hours=24)
    db.commit()
    send_verification_email(user.email, raw_token)
    if settings.APP_ENV.lower() != "production":
        return build_verification_link(raw_token)
    return None


def initiate_password_reset(email: str, db: Session) -> None:
    """Generate and send a password reset token (silent on unknown email)."""
    user = db.scalar(select(User).where(func.lower(User.email) == email.lower()))
    if not user:
        return  # Don't reveal existence
    raw_token, token_hash = create_email_token()
    user.password_reset_token_hash = token_hash
    user.password_reset_expires_at = utc_now() + timedelta(hours=1)
    db.commit()
    send_password_reset_email(user.email, raw_token)


def complete_password_reset(raw_token: str, new_password: str, db: Session) -> None:
    """Reset password using the one-time token."""
    token_hash = hash_opaque_token(raw_token)
    user = db.scalar(select(User).where(User.password_reset_token_hash == token_hash))
    if not user:
        raise AuthenticationError("Invalid password reset token.")
    if _is_expired(user.password_reset_expires_at):
        raise AuthenticationError("Password reset token has expired.")
    user.password_hash = hash_password(new_password)
    user.password_reset_token_hash = None
    user.password_reset_expires_at = None
    for refresh_token in user.refresh_tokens:
        if refresh_token.revoked_at is None:
            refresh_token.revoked_at = utc_now()
    db.commit()


def change_password(user: User, current_password: str, new_password: str, db: Session) -> None:
    """Change password after verifying the current one."""
    if not verify_password(current_password, user.password_hash):
        raise AuthenticationError("Current password is incorrect.")
    user.password_hash = hash_password(new_password)
    for refresh_token in user.refresh_tokens:
        if refresh_token.revoked_at is None:
            refresh_token.revoked_at = utc_now()
    db.commit()


def _me_response(user: User) -> MeResponse:
    return MeResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        roles=[r.role.value for r in user.roles],
        email_verified=user.email_verified,
        account_status=user.account_status.value,
        is_blacklisted=user.is_blacklisted,
        created_at=user.created_at,
    )


def get_me(user: User) -> MeResponse:
    return _me_response(user)
