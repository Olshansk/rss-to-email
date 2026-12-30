from datetime import UTC, datetime

import pytest

from rss_to_email.config import DigestConfig, FeedConfig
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
        assert "data-white-gap" not in html
        assert "data-white-gap" not in render_digest([], template_name)
        assert html.count('data-post-card bgcolor="#f3f5f7"') == 1
        assert 'bgcolor="#ffffff"' in html
        assert "margin:0 auto;padding:16px 12px;" in html
        assert ".email-edge { padding:12px 8px !important; }" in html
        assert 'data-post-title style="margin:0 0 4px;font-size:21px;' in html
        assert html.index("data-post-title") < html.index("data-post-meta") < html.index('class="post-body"')
        assert "</time> · Example" in html
        assert "font-size:16px;line-height:1.5;" in html
        without_summary = render_digest([item.model_copy(update={"summary": ""})], template_name)
        assert 'data-post-meta style="margin:0 0 0px;' in without_summary
        assert 'class="post-body"' not in without_summary
        cards = multi.split('data-post-card bgcolor="#f3f5f7"')[1:]
        assert len(cards) == 3
        for card, expected_title in zip(cards, ["Rendered Item", "Second Post", "Third Post"], strict=True):
            assert expected_title in card.split("</td>", 1)[0]
            assert card.index("data-post-title") < card.index("data-post-meta") < card.index('class="post-body"')
        assert multi.count('data-white-gap aria-hidden="true" height="20" bgcolor="#ffffff"') == 3
        assert "border-top:" not in multi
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


def test_minimal_legend_matches_card_order_and_is_not_a_card() -> None:
    def item(name: str, category: str) -> FeedItem:
        return FeedItem(
            id=name,
            title=name,
            url="https://example.com/item",
            published=datetime(2026, 5, 12, tzinfo=UTC),
            feed_title="Example",
            feed_url="https://example.com/rss.xml",
            category=category,
        )

    items = [item("First", "one"), item("Second", "two"), item("Third", "one")]
    html = render_digest(items, "minimal")
    legend = html.split("data-digest-legend", 1)[1].split("</td>", 1)[0]
    assert "data-post-card" not in legend
    for number, title in enumerate(["First", "Third", "Second"], start=1):
        assert f'href="#post-{number}" style="color:#0969da;">{title}</a>' in legend
        assert f'id="post-{number}"' in html
    assert "data-digest-legend" not in render_digest(items[:1], "minimal")


def test_simon_digest_preserves_only_known_safe_image_sources() -> None:
    from rss_to_email.html_renderer import render_feed_summary

    poster = "https://static.simonwillison.net/static/2026/poster.webp"
    diagram = "https://docs.datasette.io/en/latest/_images/many-to-many-table.webp"
    chart = "https://raw.githubusercontent.com/datasette/datasette-charts-pie/main/screenshots/pie.png"
    summary = f"""
      <figure><img src="{poster}" alt="Poster" onerror="alert(1)" style="width:2000px">
      <figcaption>A caption</figcaption></figure>
      <img src="{chart}" alt="Chart">
      <img src="{diagram}" alt="Table">
      <img src="https://docs.datasette.io/tracking.png">
      <img src="{diagram}?tracking=1">
      <img src="https://example.com/tracking.png">
      <img src="https://static.simonwillison.net/static/pixel.png?tracking=1">
      <img src="https://static.simonwillison.net@evil.example/static/image.png">
      <img src="http://static.simonwillison.net/static/image.png">
      <img src="https://static.simonwillison.net/static/unsafe.svg">
      <img src="data:image/png;base64,AA">
      <iframe src="https://www.youtube.com/embed/example"></iframe>
    """
    html = render_feed_summary(summary, True, simon_images=True)
    assert f'src="{poster}"' in html
    assert f'src="{chart}"' in html
    assert f'src="{diagram}"' in html
    assert 'alt="Poster"' in html
    assert "<figcaption>A caption</figcaption>" in html
    for removed in ("onerror", "style=", "tracking", "evil.example", "http:", "unsafe.svg", "data:", "iframe"):
        assert removed not in html
    assert "<img" not in render_feed_summary(summary, True)


def test_default_email_layout_is_customizable() -> None:
    items = [
        FeedItem(
            id=str(i),
            title=f"Item {i}",
            url=f"https://example.com/{i}",
            published=datetime(2026, 12, 2, 23, 59, tzinfo=UTC),
            feed_title="Example",
            feed_url="https://example.com/rss.xml",
        )
        for i in range(2)
    ]
    compact = DigestConfig(show_legend=False, show_publish_time=True, card_gap_px=8)
    html = render_digest(items, "minimal", digest_config=compact)
    assert "data-digest-legend" not in html
    assert html.count('data-white-gap aria-hidden="true" height="8"') == 1
    assert "2026-12-02 23:59 UTC" in html
    assert "data-white-gap" not in render_digest(items, "minimal", digest_config=DigestConfig(card_gap_px=0))
    with pytest.raises(ValueError, match="card_gap_px"):
        DigestConfig(card_gap_px=65)
