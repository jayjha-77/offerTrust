"""FastAPI dependencies for authentication, authorization, and resource-level access control."""
from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import AuthenticationError, AuthorizationError
from app.core.security import decode_access_token
from app.models.enums import AccountStatus, UserRole
from app.models.user import User

_bearer = HTTPBearer(auto_error=False)


def _extract_token(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    authorization: str | None = Header(default=None),
) -> str | None:
    """Pull JWT from Authorization: Bearer header."""
    if creds:
        return creds.credentials
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:]
    return None


def get_current_user(
    token: str | None = Depends(_extract_token),
    db: Session = Depends(get_db),
) -> User:
    """Require a valid JWT and return the authenticated User row."""
    if not token:
        raise AuthenticationError("Authentication credentials were not provided.")
    payload = decode_access_token(token)
    user_id = payload.get("sub")
    if not user_id:
        raise AuthenticationError("Token missing subject claim.")
    user = db.scalar(select(User).where(User.id == UUID(user_id)))
    if user is None:
        raise AuthenticationError("User account not found.")
    if user.is_blacklisted:
        raise AuthenticationError("Account is blacklisted.", error_code="account_blacklisted")
    if user.account_status == AccountStatus.SUSPENDED:
        raise AuthenticationError("Account is suspended.", error_code="account_suspended")
    return user


def get_current_active_user(
    user: User = Depends(get_current_user),
) -> User:
    """Require an active, email-verified account."""
    if not user.email_verified:
        raise AuthenticationError(
            "Email address is not verified. Please verify your email before continuing.",
            error_code="email_not_verified",
        )
    if user.account_status != AccountStatus.ACTIVE:
        raise AuthenticationError("Account is not active.", error_code="account_inactive")
    return user


def get_optional_user(
    token: str | None = Depends(_extract_token),
    db: Session = Depends(get_db),
) -> User | None:
    """Return current user if authenticated, or None for public endpoints."""
    if not token:
        return None
    try:
        return get_current_user(token=token, db=db)
    except AuthenticationError:
        return None


def require_role(*roles: UserRole):
    """Dependency factory: require the current user to have at least one of the given roles."""

    def _check(user: User = Depends(get_current_active_user)) -> User:
        user_roles = {r.role for r in user.roles}
        if not user_roles.intersection(roles):
            raise AuthorizationError(
                f"This action requires one of the following roles: {[r.value for r in roles]}"
            )
        return user

    return _check


def require_admin(user: User = Depends(require_role(UserRole.ADMIN))) -> User:
    return user


def require_candidate(user: User = Depends(require_role(UserRole.CANDIDATE, UserRole.ADMIN))) -> User:
    return user


def require_recruiter(user: User = Depends(require_role(UserRole.RECRUITER, UserRole.ADMIN))) -> User:
    return user


# Annotated shortcuts for type annotations
CurrentUser = Annotated[User, Depends(get_current_user)]
ActiveUser = Annotated[User, Depends(get_current_active_user)]
OptionalUser = Annotated[User | None, Depends(get_optional_user)]
AdminUser = Annotated[User, Depends(require_admin)]
CandidateUser = Annotated[User, Depends(require_candidate)]
RecruiterUser = Annotated[User, Depends(require_recruiter)]
DbSession = Annotated[Session, Depends(get_db)]
