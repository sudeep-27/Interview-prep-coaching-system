"""Optional local SMTP email service (e.g., Mailpit) for password resets."""

import logging
import smtplib
from email.message import EmailMessage

from app.core.config import get_settings

logger = logging.getLogger("interviewprep.email")


def send_password_reset_email(recipient_email: str, reset_url: str) -> bool:
    """Send password reset email via local SMTP if enabled; never raises to leak tokens."""
    settings = get_settings()
    if not settings.SMTP_ENABLED:
        logger.info("SMTP disabled; password reset requested for %s", recipient_email)
        return False

    msg = EmailMessage()
    msg["Subject"] = f"{settings.APP_NAME} Password Reset Request"
    msg["From"] = settings.SMTP_FROM_EMAIL
    msg["To"] = recipient_email
    msg.set_content(
        f"Hello,\n\n"
        f"A password reset was requested for your {settings.APP_NAME} account.\n"
        f"Open the link below within {settings.PASSWORD_RESET_EXPIRE_MINUTES} minutes:\n\n"
        f"{reset_url}\n\n"
        f"If you did not request this, you can safely ignore this email.\n"
    )
    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=5) as server:
            server.send_message(msg)
        return True
    except OSError as exc:
        logger.warning("Local SMTP delivery failed (%s): %s", settings.SMTP_HOST, exc)
        return False
