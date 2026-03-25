"""
Auth email + token helper utilities.

Keeps auth/service.py focused on business logic
by isolating token generation and email sending here.
"""

from __future__ import annotations

import logging
import secrets
from typing import Optional

from app.core.config import settings

logger = logging.getLogger(__name__)


# ── Secure token generation ───────────────────────────────────────────────────

def generate_secure_token(length: int = 64) -> str:
    """
    Generate a cryptographically secure URL-safe random token.
    Used for password reset and email verification links.
    """
    return secrets.token_urlsafe(length)


# ── Email sending ─────────────────────────────────────────────────────────────

def _send_email(to: str, subject: str, body: str) -> None:
    """
    Internal email dispatcher.

    - DEV:  Logs the email to console (no SMTP needed).
    - PROD: Sends via configured SMTP server.

    To swap to AWS SES, replace the SMTP block with boto3 SES client.
    """
    if settings.is_development or not settings.email_configured:
        # ── Development: print to console ────────────────────────────────────
        logger.info(
            "\n"
            "═══════════════════════════════════════════════════\n"
            " [DEV EMAIL — not actually sent]\n"
            f" To:      {to}\n"
            f" Subject: {subject}\n"
            "───────────────────────────────────────────────────\n"
            f"{body}\n"
            "═══════════════════════════════════════════════════"
        )
        return

    # ── Production: send via SMTP ─────────────────────────────────────────────
    try:
        import emails  # type: ignore

        message = emails.Message(
            subject=subject,
            html=body,
            mail_from=(settings.EMAILS_FROM_NAME, settings.EMAILS_FROM_EMAIL),
        )
        smtp_options = {
            "host": settings.SMTP_HOST,
            "port": settings.SMTP_PORT,
            "tls": settings.SMTP_TLS,
            "user": settings.SMTP_USER,
            "password": settings.SMTP_PASSWORD,
        }
        response = message.send(to=to, smtp=smtp_options)
        if response.status_code not in (250,):
            logger.error("Email send failed: %s — %s", response.status_code, response.error)
    except Exception as exc:  # noqa: BLE001
        logger.error("Failed to send email to %s: %s", to, exc)


# ── Email templates ───────────────────────────────────────────────────────────

def send_password_reset_email(to: str, token: str) -> None:
    """
    Send a password-reset email.

    The reset link format can be customised here without touching service logic.
    """
    reset_link = f"{settings.APP_NAME} reset link\n\nToken: {token}"
    # In production, build a proper frontend URL, e.g.:
    # reset_link = f"https://yourapp.com/reset-password?token={token}"

    _send_email(
        to=to,
        subject=f"{settings.APP_NAME} — Reset Your Password",
        body=(
            f"<p>You requested a password reset.</p>"
            f"<p>Use the token below (valid for {settings.EMAIL_RESET_TOKEN_EXPIRE_HOURS}h):</p>"
            f"<pre>{token}</pre>"
            f"<p>If you did not request this, ignore this email.</p>"
        ),
    )


def send_verification_email(to: str, token: str) -> None:
    """
    Send an email verification link.

    Customise the link format here to match your frontend URL scheme.
    """
    _send_email(
        to=to,
        subject=f"{settings.APP_NAME} — Verify Your Email",
        body=(
            f"<p>Thank you for registering!</p>"
            f"<p>Use the token below to verify your email:</p>"
            f"<pre>{token}</pre>"
        ),
    )
