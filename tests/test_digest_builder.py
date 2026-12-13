from datetime import UTC, datetime

from pydantic import HttpUrl

from rss_to_email.digest_builder import email_heading, group_items_by_category, select_new_items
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


def test_duplicates_do_not_crowd_out_other_posts() -> None:
    first = item("a", "First version", datetime(2026, 5, 12, tzinfo=UTC))
    latest = item("a", "Latest version", datetime(2026, 5, 13, tzinfo=UTC))
    other = item("b", "Other post", datetime(2026, 5, 11, tzinfo=UTC))
    assert select_new_items([first, latest, other], set(), max_items=2) == [latest, other]


def test_group_items_by_category() -> None:
    items = [
        item("a", "A", datetime(2026, 5, 12, tzinfo=UTC), category="tech"),
        item("b", "B", datetime(2026, 5, 12, tzinfo=UTC), category="essays"),
    ]

    grouped = group_items_by_category(items)

    assert set(grouped) == {"tech", "essays"}
    assert grouped["tech"][0].id == "a"


def test_email_heading_uses_source_and_sanitizes_header_whitespace() -> None:
    post = item("a", "First\n post", datetime(2026, 5, 12, tzinfo=UTC))
    assert email_heading([post]) == "Example: First post"

    other = post.model_copy(update={"feed_url": HttpUrl("https://different.example/rss.xml")})
    assert email_heading([post, other], "My reading") == "My reading: 2 new posts"
