"""Console-only email adapter for prototype verification and recovery links."""
from __future__ import annotations

from app.core.config import settings
from app.core.logging import logger


def build_verification_link(raw_token: str) -> str:
    return f"{settings.FRONTEND_URL.rstrip('/')}/verify-email?token={raw_token}"


def _send(to: str, subject: str, body: str) -> None:
    logger.info("[EMAIL] To=%s | Subject=%s\n%s", to, subject, body)


def send_verification_email(email: str, raw_token: str) -> None:
    link = build_verification_link(raw_token)
    _send(email, "Verify your OfferTrust email", f"Click to verify your email:\n{link}")


def send_password_reset_email(email: str, raw_token: str) -> None:
    link = f"{settings.FRONTEND_URL.rstrip('/')}/reset-password?token={raw_token}"
    _send(email, "Reset your OfferTrust password", f"Click to reset your password (expires in 1 hour):\n{link}")


def send_notification_email(email: str, title: str, message: str) -> None:
    _send(email, f"[OfferTrust] {title}", message)
