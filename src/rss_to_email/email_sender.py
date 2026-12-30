"""Email delivery through Resend."""

import os
from typing import Any

import resend

from rss_to_email.config import EmailConfig


def send_digest(email: EmailConfig, html: str, subject: str) -> Any:
    """Send the digest email with Resend.

    How:
    1. Read RESEND_API_KEY from the environment.
    2. Configure the Resend SDK.
    3. Send one HTML digest email.
    4. Return the provider response for logging or debugging.

    Args:
        email: Email configuration.
        html: Rendered HTML body.
        subject: Subject matching the rendered email heading.

    Returns:
        Resend SDK response.
    """
    api_key = os.environ.get("RESEND_API_KEY")
    if not api_key:
        msg = "RESEND_API_KEY is required"
        raise RuntimeError(msg)

    resend.api_key = api_key
    return resend.Emails.send(
        {
            "from": email.from_email,
            "to": [email.to],
            "subject": subject,
            "html": html,
        }
    )


def send_personal(email: EmailConfig, key: str, subject: str, html: str, idempotency_key: str) -> None:
    """Require provider acceptance before the caller advances seen state."""
    resend.api_key = key
    try:
        response = resend.Emails.send(
            {
                "from": f"RSS-to-Email <{email.from_email}>",
                "to": [email.to],
                "subject": subject,
                "html": html,
            },
            {"idempotency_key": idempotency_key},
        )
    except Exception:
        raise RuntimeError("Resend did not confirm acceptance; check provider activity before retrying") from None
    if not response.get("id"):
        raise RuntimeError("Resend returned no email ID; check provider activity before retrying")
