"""Email delivery through Resend."""

import os
from typing import Any

import resend

from rss_to_email.config import EmailConfig


def send_digest(email: EmailConfig, html: str, item_count: int, *, item_title: str | None = None) -> Any:
    """Send the digest email with Resend.

    How:
    1. Read RESEND_API_KEY from the environment.
    2. Configure the Resend SDK.
    3. Send one HTML digest email.
    4. Return the provider response for logging or debugging.

    Args:
        email: Email configuration.
        html: Rendered HTML body.
        item_count: Number of digest items.
        item_title: Display title for a single-entry email, if supplied.

    Returns:
        Resend SDK response.
    """
    api_key = os.environ.get("RESEND_API_KEY")
    if not api_key:
        msg = "RESEND_API_KEY is required"
        raise RuntimeError(msg)

    resend.api_key = api_key
    subject = f"{email.subject} ({item_count} new item{'s' if item_count != 1 else ''})"
    if item_title is not None:
        subject = f"{email.subject}: {' '.join(item_title.split())}"
    return resend.Emails.send(
        {
            "from": email.from_email,
            "to": [email.to],
            "subject": subject,
            "html": html,
        }
    )
