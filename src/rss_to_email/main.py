"""CLI entrypoint for RSS-to-email."""

import argparse
import logging
from pathlib import Path

from rss_to_email.config import load_config
from rss_to_email.digest_builder import select_new_items
from rss_to_email.email_sender import send_digest
from rss_to_email.feed_reader import fetch_feed
from rss_to_email.html_renderer import render_digest
from rss_to_email.seen_items_store import load_seen_ids, save_seen_ids

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)


def run(config_path: Path, *, dry_run: Path | None = None) -> int:
    """Run one RSS-to-email digest cycle.

    How:
    1. Load config and git-backed state.
    2. Fetch and normalize every configured feed.
    3. Select unseen items for a single digest.
    4. Render and send the digest email if there is new content.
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

    digest_items = select_new_items(all_items, seen_ids, config.digest.max_items)
    if not digest_items:
        logger.info("No new items. Nothing to send.")
        return 0

    html = render_digest(digest_items, config.digest.template)
    if dry_run:
        dry_run.write_text(html)
        logger.info("Preview written to %s; no email sent or state changed", dry_run)
        return 0
    response = send_digest(config.email, html, len(digest_items))
    logger.info("Sent digest with %s item(s); provider ID: %s", len(digest_items), response.get("id"))

    save_seen_ids(seen_ids | {item.id for item in digest_items})
    logger.info("Updated state with %s total seen item(s)", len(seen_ids | {item.id for item in digest_items}))
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Send an RSS digest email")
    parser.add_argument("--config", type=Path, default=Path("feeds.yaml"), help="Path to feeds.yaml")
    parser.add_argument("--dry-run", type=Path, metavar="HTML", help="Write preview without sending or updating state")
    args = parser.parse_args()
    raise SystemExit(run(args.config, dry_run=args.dry_run))


if __name__ == "__main__":
    main()
