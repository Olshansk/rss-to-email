"""Run the opt-in, single-recipient Simon Willison sandbox digest."""

import logging
import os
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

import resend

from rss_to_email.config import EmailConfig, FeedConfig
from rss_to_email.digest_builder import select_new_items
from rss_to_email.feed_reader import fetch_feed
from rss_to_email.html_renderer import render_digest
from rss_to_email.seen_items_store import load_seen_ids, save_seen_ids
from rss_to_email.smoke import SIMON_FEED

STATE_PATH = Path("state/simon-trial.json")
MAX_ITEMS = 30
logger = logging.getLogger(__name__)


def run() -> None:
    """Send at most one digest of entries published after the trial was enabled.

    How:
    1. Verify the scheduled run and the single sandbox recipient.
    2. Select unseen posts newer than the start time and skip empty batches.
    3. Send one digest and save the IDs only after Resend acknowledges it.
    """
    if (
        os.environ.get("GITHUB_ACTIONS") != "true"
        or os.environ.get("GITHUB_EVENT_NAME") != "schedule"
        or os.environ.get("GITHUB_RUN_ATTEMPT") != "1"
    ):
        raise ValueError("The trial only sends on the first attempt of a scheduled GitHub Actions run")
    try:
        start = datetime.fromisoformat(os.environ.get("RSS_SIMON_TRIAL_START", ""))
        if start.utcoffset() is None or start > datetime.now(UTC):
            raise ValueError
        email = EmailConfig(to=os.environ.get("RESEND_TEST_RECIPIENT", ""), **{"from": "onboarding@resend.dev"})
        if ";" in email.to or "," in email.to:
            raise ValueError
    except ValueError:
        raise ValueError("Set a valid trial start with a time zone and a single test recipient") from None
    key = os.environ.get("RESEND_TEST_API_KEY")
    if not key:
        raise ValueError("Configure RESEND_TEST_API_KEY before enabling the trial")

    seen_ids = load_seen_ids(STATE_PATH)
    feed = FeedConfig(url=SIMON_FEED, category="Simon Willison")
    entries = fetch_feed(feed)
    if not entries:
        raise ValueError("Simon Willison's feed returned no entries. Check the feed before resuming.")
    items = select_new_items([item for item in entries if item.published > start], seen_ids, MAX_ITEMS)
    if not items:
        logger.info("No new Simon Willison entries since the trial start. Nothing sent.")
        return

    ids = {item.id for item in items}
    fingerprint = sha256("\0".join(sorted(ids)).encode()).hexdigest()
    subject = f"Simon Willison digest: {len(items)} new {'post' if len(items) == 1 else 'posts'}"
    resend.api_key = key
    try:
        response = resend.Emails.send(
            {
                "from": f"RSS-to-Email <{email.from_email}>",
                "to": [email.to],
                "subject": subject,
                "html": render_digest(items, "minimal", heading=subject, simon_images=True),
            },
            {"idempotency_key": f"rss-simon-trial/v1/{fingerprint}"},
        )
    except Exception:
        raise RuntimeError("Resend did not confirm acceptance; check provider activity before retrying") from None
    if not response.get("id"):
        raise RuntimeError("Resend returned no email ID; check provider activity before retrying")
    save_seen_ids(seen_ids | ids, STATE_PATH)
    logger.info("Resend accepted one Simon Willison digest with %d posts", len(items))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    run()
