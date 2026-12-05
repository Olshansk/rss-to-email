"""CLI entrypoint for RSS-to-email."""

import argparse
import logging
from pathlib import Path

from rss_to_email.config import AppConfig, DigestMode, load_config
from rss_to_email.digest_builder import email_heading, select_new_items
from rss_to_email.email_sender import send_digest
from rss_to_email.feed_reader import fetch_feed
from rss_to_email.html_renderer import render_digest
from rss_to_email.models import FeedItem
from rss_to_email.seen_items_store import load_seen_ids, save_seen_ids

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)


def run(config_path: Path, *, dry_run: Path | None = None) -> int:
    """Run one RSS-to-email digest cycle.

    How:
    1. Load config and git-backed state.
    2. Fetch and normalize every configured feed.
    3. Select unseen items for the configured delivery mode.
    4. Render a preview or send emails if there is new content.
    5. Persist new seen IDs only after successful delivery.

    Args:
        config_path: Path to feeds.yaml.

    Returns:
        Process exit code.
    """
    config = load_config(config_path)
    if not dry_run and not config.delivery_enabled:
        logger.info("Delivery disabled. Use --dry-run preview.html or explicitly enable delivery in feeds.yaml.")
        return 0
    seen_ids = load_seen_ids()

    all_items = []
    for feed in config.feeds:
        logger.info("Fetching %s", feed.url)
        all_items.extend(fetch_feed(feed))

    per_entry = config.digest.mode == DigestMode.PER_ENTRY
    if per_entry:
        # A feed can repeat a GUID. Use the newest copy before applying the per-run cap.
        by_id: dict[str, FeedItem] = {}
        for item in sorted(all_items, key=lambda item: item.published, reverse=True):
            by_id.setdefault(item.id, item)
        all_items = list(by_id.values())
    digest_items = select_new_items(all_items, seen_ids, config.digest.max_items)
    if not digest_items:
        logger.info("No new items. Nothing to send.")
        return 0

    if dry_run:
        # The preview flag takes one file, so show the first email in per-entry mode.
        preview_items = digest_items[:1] if per_entry else digest_items
        subject = email_heading(preview_items, config.email.subject)
        dry_run.write_text(
            render_digest(preview_items, config.digest.template, heading=subject, digest_config=config.digest)
        )
        logger.info("Preview written to %s; no email sent or state changed", dry_run)
        return 0
    if per_entry:
        send_entries(config, digest_items, seen_ids)
        return 0

    subject = email_heading(digest_items, config.email.subject)
    html = render_digest(digest_items, config.digest.template, heading=subject, digest_config=config.digest)
    response = send_digest(config.email, html, subject)
    logger.info("Sent digest with %s item(s); provider ID: %s", len(digest_items), response.get("id"))

    save_seen_ids(seen_ids | {item.id for item in digest_items})
    logger.info("Updated state with %s total seen item(s)", len(seen_ids | {item.id for item in digest_items}))
    return 0


def send_entries(config: AppConfig, items: list[FeedItem], seen_ids: set[str]) -> None:
    """Send each entry separately and checkpoint acknowledged sends before continuing."""
    for item in items:
        subject = email_heading([item], config.email.subject)
        html = render_digest([item], config.digest.template, heading=subject, digest_config=config.digest)
        response = send_digest(config.email, html, subject)
        provider_id = response.get("id")
        if not provider_id:
            raise RuntimeError("Resend returned no message ID; check provider activity before retrying")
        logger.info("Resend accepted entry; provider ID: %s", provider_id)
        seen_ids.add(item.id)
        save_seen_ids(seen_ids)


def main() -> None:
    parser = argparse.ArgumentParser(description="Send an RSS digest email")
    parser.add_argument("--config", type=Path, default=Path("feeds.yaml"), help="Path to feeds.yaml")
    parser.add_argument("--dry-run", type=Path, metavar="HTML", help="Write preview without sending or updating state")
    args = parser.parse_args()
    raise SystemExit(run(args.config, dry_run=args.dry_run))


if __name__ == "__main__":
    main()
