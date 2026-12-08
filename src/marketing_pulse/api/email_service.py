"""SMTP email delivery for password-reset links (no fake recovery fallback)."""

from email.message import EmailMessage
import logging
import smtplib

from marketing_pulse.config import SmtpConfig, load_smtp_config

logger = logging.getLogger(__name__)


class EmailNotConfiguredError(RuntimeError):
    """Raised when SMTP settings are missing or still set to placeholders."""


def send_password_reset_email(
    *,
    recipient_email: str,
    reset_url: str,
    expire_minutes: int,
    smtp_cfg: SmtpConfig | None = None,
) -> None:
    """Send a password reset email over SMTP without logging raw tokens or secrets."""
    cfg = smtp_cfg or load_smtp_config()
    if cfg is None:
        raise EmailNotConfiguredError("Password reset email delivery is not configured.")

    msg = EmailMessage()
    msg["Subject"] = "MarketIQ — Password Reset Request"
    msg["From"] = cfg.from_email
    msg["To"] = recipient_email
    msg.set_content(
        "Hello,\n\n"
        "A password reset was requested for your MarketIQ account.\n"
        f"Use the single-use link below within {expire_minutes} minutes:\n\n"
        f"{reset_url}\n\n"
        "If you did not request this reset, you can safely ignore this email.\n"
    )

    with smtplib.SMTP(cfg.host, cfg.port, timeout=10) as server:
        if cfg.use_tls:
            server.starttls()
        server.login(cfg.user, cfg.password)
        server.send_message(msg)

    logger.info("Dispatched password reset email via configured SMTP host.")
