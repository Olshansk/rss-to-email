"""Run the opt-in, single-recipient personal RSS digest."""

import argparse
import logging
import os
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

from rss_to_email.config import EmailConfig
from rss_to_email.digest_builder import select_new_items
from rss_to_email.email_sender import send_personal
from rss_to_email.feed_reader import fetch_feed
from rss_to_email.feeds import SOURCES
from rss_to_email.html_renderer import render_digest
from rss_to_email.models import FeedItem
from rss_to_email.seen_items_store import load_seen_ids, save_seen_ids

STATE_DIR = Path("state")
MAX_ITEMS = 30
logger = logging.getLogger(__name__)


def select_posts(digest: str, seen_ids: set[str], start: datetime) -> tuple[str, list[FeedItem]]:
    """Collect one scheduled batch.

    How:
    1. Fetch only the selected feed.
    2. Apply the cutoff for archived posts on feeds that need one.
    3. Select unseen posts using this digest's state.
    """
    source = SOURCES[digest]
    feed = source.feed
    entries = fetch_feed(feed)
    if not entries:
        raise ValueError(f"{feed.category}'s feed returned no entries. Check the feed before resuming.")
    eligible = [item for item in entries if source.eligible(item, start)]
    return feed.category, select_new_items(eligible, seen_ids, MAX_ITEMS)


def compose(digest: str, source: str, items: list[FeedItem]) -> tuple[str, str]:
    settings = SOURCES[digest]
    subject = f"{source} digest: {len(items)} new {'post' if len(items) == 1 else 'posts'}"
    return subject, render_digest(
        settings.transform(items), "minimal", heading=subject, simon_images=settings.simon_images
    )


def preview(digest: str) -> None:
    """Show recent items, including archives and previously seen posts."""
    feed = SOURCES[digest].feed
    items = select_new_items(fetch_feed(feed), set(), MAX_ITEMS)
    if not items:
        raise ValueError("No posts to preview")
    subject, html = compose(digest, feed.category, items)
    Path("preview.html").write_text(html, encoding="utf-8")
    logger.info("Preview only: %s", subject)


def run() -> None:
    """Send at most one digest of unseen posts to the sandbox recipient.

    How:
    1. Verify a scheduled run or manual HN-only run and the single sandbox recipient.
    2. Load only this digest's state and select its unseen posts.
    3. Send one digest and save the IDs only after Resend acknowledges it.
    """
    digest = os.environ.get("RSS_DIGEST", "simon")
    event = os.environ.get("GITHUB_EVENT_NAME")
    if (
        os.environ.get("GITHUB_ACTIONS") != "true"
        or not (event == "schedule" or (event == "workflow_dispatch" and digest == "hacker-news"))
        or os.environ.get("GITHUB_RUN_ATTEMPT") != "1"
    ):
        raise ValueError("Personal delivery only sends on the first attempt of a scheduled or manual HN-only run")
    try:
        start = datetime.fromisoformat(os.environ.get("RSS_SIMON_TRIAL_START", ""))
        if start.utcoffset() is None or start > datetime.now(UTC):
            raise ValueError
        email = EmailConfig(to=os.environ.get("RESEND_TEST_RECIPIENT", ""), **{"from": "onboarding@resend.dev"})
        if ";" in email.to or "," in email.to:
            raise ValueError
    except ValueError:
        raise ValueError("Set a valid start with a time zone and a single test recipient") from None
    key = os.environ.get("RESEND_TEST_API_KEY")
    if not key:
        raise ValueError("Configure RESEND_TEST_API_KEY before enabling personal delivery")

    if digest not in SOURCES:
        raise ValueError("Unknown personal digest")
    state_path = STATE_DIR / f"{digest}-trial.json"
    seen_ids = load_seen_ids(state_path)
    source, items = select_posts(digest, seen_ids, start)
    if not items:
        logger.info("No unseen posts. Nothing sent.")
        return

    ids = {item.id for item in items}
    fingerprint = sha256("\0".join(sorted(ids)).encode()).hexdigest()
    subject, html = compose(digest, source, items)
    send_personal(email, key, subject, html, f"rss-{digest}-trial/v1/{fingerprint}")
    save_seen_ids(seen_ids | ids, state_path)
    logger.info("Resend accepted one %s digest with %d posts", source, len(items))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", choices=SOURCES)
    args = parser.parse_args()
    if args.preview:
        preview(args.preview)
    else:
        run()
