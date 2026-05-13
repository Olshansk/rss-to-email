from datetime import UTC, datetime

import pytest

from rss_to_email.html_renderer import render_digest
from rss_to_email.models import FeedItem


@pytest.mark.parametrize("template_name", ["minimal", "hackernews", "dark"])
def test_render_digest_templates(template_name: str) -> None:
    item = FeedItem(
        id="1",
        title="Rendered Item",
        url="https://example.com/item",
        summary="A summary",
        published=datetime(2026, 5, 12, tzinfo=UTC),
        feed_title="Example",
        feed_url="https://example.com/rss.xml",
        category="tech",
    )

    html = render_digest([item], template_name)

    assert "Rendered Item" in html
    assert "https://example.com/item" in html
