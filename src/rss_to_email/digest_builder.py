"""Digest selection logic."""

from rss_to_email.models import FeedItem


def select_new_items(items: list[FeedItem], seen_ids: set[str], max_items: int) -> list[FeedItem]:
    """Select the newest unseen items, counting each ID once.

    How:
    1. Skip previously sent IDs and keep the newest copy of each repeated ID.
    2. Sort the distinct posts before applying the batch limit.

    Args:
        items: Candidate feed items.
        seen_ids: Previously sent item IDs.
        max_items: Maximum number of items to include.

    Returns:
        Newest unseen items, capped at max_items.
    """
    unseen: dict[str, FeedItem] = {}
    for item in items:
        if item.id in seen_ids:
            continue
        if item.id not in unseen or item.published > unseen[item.id].published:
            unseen[item.id] = item
    return sorted(unseen.values(), key=lambda item: item.published, reverse=True)[:max_items]


def group_items_by_category(items: list[FeedItem]) -> dict[str, list[FeedItem]]:
    """Group items by category for templates.

    Args:
        items: Digest items.

    Returns:
        Mapping of category to items.
    """
    grouped: dict[str, list[FeedItem]] = {}
    for item in items:
        grouped.setdefault(item.category, []).append(item)
    return grouped


def email_heading(items: list[FeedItem], fallback: str = "RSS Digest", *, source: str | None = None) -> str:
    """Name the source in a single-feed email; keep the configured label for mixed feeds."""
    if not items:
        return fallback
    feed_urls = {item.feed_url for item in items}
    label = source or (items[0].feed_title if len(feed_urls) == 1 else fallback)
    label = " ".join(label.split()) or fallback
    if len(items) == 1:
        title = " ".join(items[0].title.split())
        return f"{label}: {title}"
    return f"{label}: {len(items)} new posts"
