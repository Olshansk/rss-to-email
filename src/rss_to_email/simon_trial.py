"""Run the opt-in, single-recipient personal RSS digest."""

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
from rss_to_email.models import FeedItem
from rss_to_email.seen_items_store import load_seen_ids, save_seen_ids
from rss_to_email.smoke import SIMON_FEED

STATE_PATH = Path("state/simon-trial.json")
HACKER_NEWS_FEED = "https://news.ycombinator.com/rss"
OPENAI_FEED = "https://raw.githubusercontent.com/Olshansk/rss-feeds/main/feeds/feed_openai_main.xml"
VITALIK_FEED = "https://raw.githubusercontent.com/Olshansk/rss-feeds/main/feeds/feed_vitalik.xml"
DAILY_FEEDS = {
    "openai": FeedConfig(url=OPENAI_FEED, category="OpenAI"),
    "vitalik": FeedConfig(url=VITALIK_FEED, category="Vitalik Buterin"),
    "hacker-news": FeedConfig(url=HACKER_NEWS_FEED, category="Hacker News"),
}
# OpenAI and Vitalik include years of history and publish some entries at midnight UTC.
DAILY_START = datetime(2026, 12, 13, tzinfo=UTC)
MAX_ITEMS = 30
logger = logging.getLogger(__name__)


def select_posts(digest: str, seen_ids: set[str], start: datetime) -> tuple[str, list[FeedItem]]:
    """Collect one scheduled batch.

    How:
    1. Fetch only the selected feed.
    2. Apply the cutoff for archived posts on feeds that need one.
    3. Select unseen posts using this digest's state.
    """
    feed = FeedConfig(url=SIMON_FEED, category="Simon Willison") if digest == "simon" else DAILY_FEEDS[digest]
    entries = fetch_feed(feed)
    if not entries:
        raise ValueError(f"{feed.category}'s feed returned no entries. Check the feed before resuming.")
    if digest == "simon":
        entries = [item for item in entries if item.published > start]
    elif digest != "hacker-news":
        entries = [item for item in entries if item.published >= DAILY_START]
    return feed.category, select_new_items(entries, seen_ids, MAX_ITEMS)


def run() -> None:
    """Send at most one digest of unseen posts to the sandbox recipient.

    How:
    1. Verify the scheduled run and the single sandbox recipient.
    2. Load only this digest's state and select its unseen posts.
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

    digest = os.environ.get("RSS_DIGEST", "simon")
    if digest != "simon" and digest not in DAILY_FEEDS:
        raise ValueError("Unknown personal digest")
    state_path = STATE_PATH if digest == "simon" else STATE_PATH.with_name(f"{digest}-trial.json")
    seen_ids = load_seen_ids(state_path)
    source, items = select_posts(digest, seen_ids, start)
    if not items:
        logger.info("No unseen posts. Nothing sent.")
        return

    ids = {item.id for item in items}
    fingerprint = sha256("\0".join(sorted(ids)).encode()).hexdigest()
    subject = f"{source} digest: {len(items)} new {'post' if len(items) == 1 else 'posts'}"
    resend.api_key = key
    try:
        response = resend.Emails.send(
            {
                "from": f"RSS-to-Email <{email.from_email}>",
                "to": [email.to],
                "subject": subject,
                "html": render_digest(items, "minimal", heading=subject, simon_images=digest == "simon"),
            },
            {"idempotency_key": f"rss-{digest}-trial/v1/{fingerprint}"},
        )
    except Exception:
        raise RuntimeError("Resend did not confirm acceptance; check provider activity before retrying") from None
    if not response.get("id"):
        raise RuntimeError("Resend returned no email ID; check provider activity before retrying")
    save_seen_ids(seen_ids | ids, state_path)
    logger.info("Resend accepted one %s digest with %d posts", source, len(items))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    run()
