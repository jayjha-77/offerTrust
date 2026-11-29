"""Email delivery service — console adapter for dev, SMTP for production."""
from __future__ import annotations

from app.core.config import settings
from app.core.logging import logger


def build_verification_link(raw_token: str) -> str:
    return f"{settings.FRONTEND_URL.rstrip('/')}/verify-email?token={raw_token}"


def _send(to: str, subject: str, body: str) -> None:
    if settings.EMAIL_PROVIDER == "console":
        logger.info("[EMAIL] To=%s | Subject=%s\n%s", to, subject, body)
        return
    # SMTP adapter (requires smtplib)
    import smtplib
    from email.mime.text import MIMEText
    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = settings.SMTP_FROM
    msg["To"] = to
    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as s:
            s.starttls()
            if settings.SMTP_USERNAME:
                s.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            s.sendmail(settings.SMTP_FROM, [to], msg.as_string())
    except Exception as exc:
        logger.error("Failed to send email to %s: %s", to, exc)


def send_verification_email(email: str, raw_token: str) -> None:
    link = build_verification_link(raw_token)
    _send(email, "Verify your OfferTrust email", f"Click to verify your email:\n{link}")


def send_password_reset_email(email: str, raw_token: str) -> None:
    link = f"{settings.FRONTEND_URL.rstrip('/')}/reset-password?token={raw_token}"
    _send(email, "Reset your OfferTrust password", f"Click to reset your password (expires in 1 hour):\n{link}")


def send_notification_email(email: str, title: str, message: str) -> None:
    _send(email, f"[OfferTrust] {title}", message)
