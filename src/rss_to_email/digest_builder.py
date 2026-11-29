"""Digest selection logic."""

from rss_to_email.models import FeedItem


def select_new_items(items: list[FeedItem], seen_ids: set[str], max_items: int) -> list[FeedItem]:
    """Select unseen items for a digest.

    Args:
        items: Candidate feed items.
        seen_ids: Previously sent item IDs.
        max_items: Maximum number of items to include.

    Returns:
        Newest unseen items, capped at max_items.
    """
    unseen = [item for item in items if item.id not in seen_ids]
    return sorted(unseen, key=lambda item: item.published, reverse=True)[:max_items]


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
