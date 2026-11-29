"""Security utilities: Argon2id password hashing, JWT access tokens, opaque refresh tokens."""
from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from datetime import timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import settings
from app.core.database import utc_now

_ph = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=2,
    hash_len=32,
    salt_len=16,
)


# ---------------------------------------------------------------------------
# Password hashing (Argon2id)
# ---------------------------------------------------------------------------

def hash_password(plain: str) -> str:
    return _ph.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    try:
        _ph.verify(hashed, plain)
        return True
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def password_needs_rehash(hashed: str) -> bool:
    return _ph.check_needs_rehash(hashed)


# ---------------------------------------------------------------------------
# JWT access tokens (short-lived, HS256)
# ---------------------------------------------------------------------------

def create_access_token(subject: str, roles: list[str], expires_delta: timedelta | None = None) -> str:
    """Create a signed JWT containing user UUID and roles."""
    from app.core.exceptions import AuthenticationError  # noqa (lazy import avoids cycle)
    now = utc_now()
    expire = now + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    payload = {
        "sub": subject,
        "roles": roles,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "typ": "access",
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Decode and validate a JWT. Raises AuthenticationError on any failure."""
    from app.core.exceptions import AuthenticationError
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            options={"require": ["sub", "exp", "iat", "typ"]},
        )
        if payload.get("typ") != "access":
            raise AuthenticationError("Invalid token type.")
        return payload
    except jwt.ExpiredSignatureError:
        raise AuthenticationError("Access token has expired.")
    except jwt.InvalidTokenError as exc:
        raise AuthenticationError(f"Invalid access token: {exc}")


# ---------------------------------------------------------------------------
# Opaque tokens (refresh, email verification, password reset)
# ---------------------------------------------------------------------------

def _hash_opaque(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def create_refresh_token() -> tuple[str, str]:
    """Return (raw_token, sha256_hash). Store hash; send raw."""
    raw = secrets.token_urlsafe(48)
    return raw, _hash_opaque(raw)


def create_email_token() -> tuple[str, str]:
    """Return (raw_token, sha256_hash) for email verification / password reset."""
    raw = secrets.token_urlsafe(32)
    return raw, _hash_opaque(raw)


def hash_opaque_token(raw: str) -> str:
    return _hash_opaque(raw)


# ---------------------------------------------------------------------------
# Storage URL signing (HMAC-SHA256, for local storage adapter)
# ---------------------------------------------------------------------------

def sign_storage_url(storage_key: str, expires_at: int) -> str:
    msg = f"{storage_key}:{expires_at}".encode()
    return hmac.new(settings.STORAGE_SIGNING_SECRET.encode(), msg, hashlib.sha256).hexdigest()


def verify_storage_signature(storage_key: str, expires_at: int, signature: str) -> bool:
    if time.time() > expires_at:
        return False
    expected = sign_storage_url(storage_key, expires_at)
    return hmac.compare_digest(expected, signature)
