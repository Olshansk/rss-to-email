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
