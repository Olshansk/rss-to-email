from datetime import UTC, datetime

from rss_to_email.digest_builder import group_items_by_category, select_new_items
from rss_to_email.models import FeedItem


def item(item_id: str, title: str, published: datetime, category: str = "tech") -> FeedItem:
    return FeedItem(
        id=item_id,
        title=title,
        url=f"https://example.com/{item_id}",
        summary="",
        published=published,
        feed_title="Example",
        feed_url="https://example.com/rss.xml",
        category=category,
    )


def test_select_new_items_filters_sorts_and_caps() -> None:
    items = [
        item("old", "Old", datetime(2026, 5, 10, tzinfo=UTC)),
        item("seen", "Seen", datetime(2026, 5, 12, tzinfo=UTC)),
        item("new", "New", datetime(2026, 5, 13, tzinfo=UTC)),
    ]

    selected = select_new_items(items, {"seen"}, max_items=1)

    assert [entry.id for entry in selected] == ["new"]


def test_group_items_by_category() -> None:
    items = [
        item("a", "A", datetime(2026, 5, 12, tzinfo=UTC), category="tech"),
        item("b", "B", datetime(2026, 5, 12, tzinfo=UTC), category="essays"),
    ]

    grouped = group_items_by_category(items)

    assert set(grouped) == {"tech", "essays"}
    assert grouped["tech"][0].id == "a"
