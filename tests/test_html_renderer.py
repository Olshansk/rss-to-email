from datetime import UTC, datetime

import pytest

from rss_to_email.config import FeedConfig
from rss_to_email.feed_reader import parse_feed_content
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

    assert "<title>Example: Rendered Item</title>" in html
    assert "2026-05-12" in html
    assert "https://example.com/item" in html
    assert "data-post-separator" not in html
    assert "data-post-separator" not in render_digest([], template_name)

    items = [
        item,
        item.model_copy(update={"id": "2", "title": "Second Post"}),
        item.model_copy(update={"id": "3", "title": "Third Post", "category": "travel"}),
    ]
    multi = render_digest(items, template_name)
    if template_name == "minimal":
        assert 'bgcolor="#ffffff"' in multi
        assert "data-post-separator" not in multi
        assert 'height="16"' not in html
        assert 'height="16"' not in render_digest([], template_name)
        assert html.count('data-post-card bgcolor="#f3f5f7"') == 1
        cards = multi.split('data-post-card bgcolor="#f3f5f7"')[1:]
        assert len(cards) == 3
        for card, expected_title in zip(cards, ["Rendered Item", "Second Post", "Third Post"], strict=True):
            assert expected_title in card.split("</td>", 1)[0]
        assert multi.count('height="16" bgcolor="#ffffff"') == 2
        return

    sections = multi.split("data-post-separator")
    assert len(sections) == 3
    for section, expected_title in zip(sections, ["Rendered Item", "Second Post", "Third Post"], strict=True):
        assert expected_title in section
    for section in sections[1:]:
        assert section.count('height="14"') == 2
        assert "border-top:1px solid" in section


@pytest.mark.parametrize("template_name", ["minimal", "dark"])
def test_feed_formats_survive_without_feed_resources_or_styles(template_name: str) -> None:
    feed_url = "https://example.com/atom.xml"
    feed = """<feed xmlns="http://www.w3.org/2005/Atom">
      <title>Example</title>
      <entry><id>html</id><title>HTML example</title><link href="https://example.com/a"/>
        <summary type="html"><![CDATA[
          <p style="color:red">Hello <a href="https://example.com/docs">docs</a>.</p>
          <ul><li>One</li></ul><pre><code>first
  second</code></pre>
          <img src="https://example.com/tracking.gif" />
          <iframe src="https://example.com/embed">Embedded text</iframe>
          <a href="data:text/plain,hello">Unsupported URL</a>
        ]]></summary></entry>
      <entry><id>plain</id><title>Plain example</title><link href="https://example.com/b"/>
        <summary type="text">Write &lt;code&gt; literally.</summary></entry>
    </feed>"""
    items = parse_feed_content(feed, FeedConfig(url=feed_url))

    assert [item.summary_is_html for item in items] == [True, False]
    html = render_digest(items, template_name)
    assert '<p>Hello <a href="https://example.com/docs"' in html
    assert "<ul><li>One</li></ul>" in html
    assert "<pre><code>first\n  second</code></pre>" in html
    assert "Write &lt;code&gt; literally." in html
    for removed in ("color:red", "tracking.gif", "<iframe", "example.com/embed", "data:text/plain"):
        assert removed not in html
