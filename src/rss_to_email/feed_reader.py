"""Fetch and normalize RSS/Atom feeds."""

from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from hashlib import sha256
from typing import Any

import feedparser
import requests

from rss_to_email.config import FeedConfig
from rss_to_email.models import FeedItem

DEFAULT_HEADERS = {"User-Agent": "rss-to-email/0.1 (+https://github.com/Olshansk/rss-to-email)"}
VITALIK_FEED = "https://vitalik.eth.limo/feed.xml"


def fetch_feed(feed: FeedConfig) -> list[FeedItem]:
    """Fetch and normalize a configured RSS or Atom feed.

    How:
    1. Download and parse the feed with feedparser.
    2. Read feed-level metadata for display.
    3. Normalize each entry into the shared FeedItem model.
    4. Use a stable hash when the feed does not provide a GUID or link.

    Args:
        feed: Feed configuration.

    Returns:
        Normalized feed items.
    """
    response = requests.get(str(feed.url), headers=DEFAULT_HEADERS, timeout=30)
    response.raise_for_status()
    parsed = feedparser.parse(response.content)
    if parsed.bozo and not parsed.entries:
        msg = f"Could not parse feed: {feed.url}"
        raise ValueError(msg)

    feed_title = parsed.feed.get("title") or str(feed.url)
    return [normalize_entry(entry, feed, feed_title) for entry in parsed.entries]


def parse_feed_content(content: str, feed: FeedConfig) -> list[FeedItem]:
    """Normalize RSS or Atom XML content without performing network I/O.

    Args:
        content: RSS or Atom XML.
        feed: Feed configuration used for source metadata.

    Returns:
        Normalized feed items.
    """
    parsed = feedparser.parse(content)
    feed_title = parsed.feed.get("title") or str(feed.url)
    return [normalize_entry(entry, feed, feed_title) for entry in parsed.entries]


def normalize_entry(entry: Any, feed: FeedConfig, feed_title: str) -> FeedItem:
    """Normalize a feedparser entry.

    Args:
        entry: feedparser entry object.
        feed: Source feed configuration.
        feed_title: Display title from feed metadata.

    Returns:
        Normalized feed item.
    """
    title = clean_text(entry.get("title") or "Untitled")
    url = entry.get("link") or str(feed.url)
    # The official feed still advertises its old host. Preserve the original GUID for deduplication.
    if str(feed.url) == VITALIK_FEED and url.startswith(("https://vitalik.ca/", "http://vitalik.ca/")):
        url = "https://vitalik.eth.limo/" + url.split("/", 3)[3]
    published = parse_entry_date(entry)
    summary = entry.get("summary") or entry.get("description") or ""
    detail = entry.get("summary_detail") or entry.get("description_detail") or {}
    summary_is_html = detail.get("type") in {"text/html", "application/xhtml+xml"}
    return FeedItem(
        id=stable_item_id(entry, feed_url=str(feed.url), title=title, url=url, published=published),
        title=title,
        url=url,
        summary=summary.strip() if summary_is_html else clean_text(summary),
        summary_is_html=summary_is_html,
        published=published,
        feed_title=feed_title,
        feed_url=feed.url,
        category=feed.category,
    )


def parse_entry_date(entry: Any) -> datetime:
    """Parse an entry date or return a deterministic fallback date.

    Args:
        entry: feedparser entry object.

    Returns:
        Timezone-aware datetime.
    """
    for key in ("published_parsed", "updated_parsed", "created_parsed"):
        parsed_time = entry.get(key)
        if parsed_time:
            return datetime(*parsed_time[:6], tzinfo=UTC)

    for key in ("published", "updated", "created"):
        value = entry.get(key)
        if value:
            try:
                parsed = parsedate_to_datetime(value)
            except (TypeError, ValueError):
                continue
            if parsed.tzinfo is None:
                return parsed.replace(tzinfo=UTC)
            return parsed.astimezone(UTC)

    return datetime(1970, 1, 1, tzinfo=UTC)


def stable_item_id(entry: Any, feed_url: str, title: str, url: str, published: datetime) -> str:
    """Generate a stable item ID.

    Args:
        entry: feedparser entry object.
        feed_url: Source feed URL.
        title: Normalized title.
        url: Item URL.
        published: Normalized publication date.

    Returns:
        GUID, link, or stable hash.
    """
    for key in ("id", "guid", "link"):
        value = entry.get(key)
        if value:
            return str(value)
    raw = f"{feed_url}|{title}|{url}|{published.isoformat()}"
    return sha256(raw.encode("utf-8")).hexdigest()


def clean_text(value: str) -> str:
    return " ".join(value.split())
