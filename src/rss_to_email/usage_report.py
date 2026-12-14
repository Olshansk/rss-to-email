"""Report Resend account quotas independently of feed delivery."""

import argparse
import os
from datetime import UTC, datetime
from pathlib import Path

import requests
import resend
from jinja2 import Environment, FileSystemLoader
from pydantic import AwareDatetime, BaseModel, NonNegativeInt

from rss_to_email.config import EmailConfig, load_config
from rss_to_email.html_renderer import TEMPLATE_DIR


class Quota(BaseModel):
    used: NonNegativeInt
    limit: NonNegativeInt | None
    resets_at: AwareDatetime | None = None

    @property
    def percent(self) -> int | None:
        return round(100 * self.used / self.limit) if self.limit else None


class EmailUsage(BaseModel):
    daily: Quota
    monthly: Quota


def get_usage(key: str) -> EmailUsage | None:
    """Read email counts without logging private account data.

    How:
    1. Request the account snapshot without following redirects.
    2. Distinguish a denied lookup from an empty quota.
    3. Validate both windows and discard the rest of the response.
    """
    try:
        response = requests.get(
            "https://api.resend.com/usage",
            headers={"Authorization": f"Bearer {key}"},
            timeout=15,
            allow_redirects=False,
        )
        if response.status_code in (401, 403):
            return None
        if response.status_code == 200:
            return EmailUsage.model_validate(response.json()["emails"])
    except (requests.RequestException, ValueError, KeyError, TypeError):
        pass
    raise RuntimeError("Could not verify Resend account usage. No report sent.")


def check_access() -> None:
    """Verify lookup permission without sending email or printing account details.

    How:
    1. Require the key selected by the workflow for the usage endpoint.
    2. Validate a live response without recording the totals.
    """
    key = os.getenv("RESEND_USAGE_API_KEY")
    if not key or get_usage(key) is None:
        raise RuntimeError("Usage access denied. Configure RESEND_USAGE_API_KEY with full access.")


def render_report(usage: EmailUsage | None, now: datetime) -> str:
    """Render the same email for the offline preview and scheduled delivery."""
    env = Environment(loader=FileSystemLoader(TEMPLATE_DIR), autoescape=True)
    return env.get_template("resend-usage.html").render(usage=usage, now=now, utc=UTC)


def run() -> None:
    """Send one report on the first attempt of a scheduled workflow.

    How:
    1. Select the personal sandbox or an enabled fork's digest address.
    2. Read account usage with a separate key if available.
    3. Send one idempotent snapshot or an access notice and verify acceptance.
    """
    run_id = os.getenv("GITHUB_RUN_ID")
    if (
        os.getenv("GITHUB_ACTIONS") != "true"
        or os.getenv("GITHUB_EVENT_NAME") != "schedule"
        or os.getenv("GITHUB_RUN_ATTEMPT") != "1"
        or not run_id
    ):
        raise ValueError("Usage reports require the first attempt of a scheduled GitHub run")

    if os.getenv("GITHUB_REPOSITORY") == "Olshansk/rss-to-email":
        try:
            email = EmailConfig(to=os.getenv("RESEND_TEST_RECIPIENT", ""), **{"from": "onboarding@resend.dev"})
        except ValueError:
            raise ValueError("Configure a single sandbox recipient") from None
        key = os.getenv("RESEND_TEST_API_KEY")
    else:
        config = load_config()
        if not config.delivery_enabled:
            return
        email = config.email
        key = os.getenv("RESEND_API_KEY")
    if not key or any(c in email.to for c in ",;"):
        raise ValueError("Configure a sending key and a single recipient")

    usage = get_usage(os.getenv("RESEND_USAGE_API_KEY") or key)
    html = render_report(usage, datetime.now(UTC))
    subject = "Resend email usage" if usage else "Resend usage unavailable — check API key permissions"
    resend.api_key = key
    try:
        response = resend.Emails.send(
            {"from": f"RSS-to-Email <{email.from_email}>", "to": [email.to], "subject": subject, "html": html},
            {"idempotency_key": f"rss-usage/{run_id}"},
        )
    except Exception:
        raise RuntimeError("Resend did not confirm acceptance. Check provider activity.") from None
    if not response or not response.get("id"):
        raise RuntimeError("Resend returned no email ID. Check provider activity.")
    if usage is None:
        raise RuntimeError("Access notice sent. Check the usage key's permissions.")


def preview(path: Path) -> None:
    """Write a deterministic sample without contacting Resend or reading keys."""
    usage = EmailUsage(
        daily=Quota(used=18, limit=100, resets_at=datetime(2026, 12, 15, tzinfo=UTC)),
        monthly=Quota(used=1260, limit=3000, resets_at=datetime(2027, 1, 1, tzinfo=UTC)),
    )
    path.write_text(render_report(usage, datetime(2026, 12, 14, 17, tzinfo=UTC)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--preview", type=Path)
    mode.add_argument("--check-access", action="store_true")
    args = parser.parse_args()
    if args.check_access:
        check_access()
    elif args.preview:
        preview(args.preview)
    else:
        run()
