from pathlib import Path

from rss_to_email.config import FeedConfig
from rss_to_email.feed_reader import parse_feed_content

FIXTURES = Path(__file__).parent / "fixtures"


def test_parse_rss_content_normalizes_item() -> None:
    feed = FeedConfig(url="https://example.com/rss.xml", category="tech")
    items = parse_feed_content((FIXTURES / "sample.rss").read_text(), feed)

    assert len(items) == 1
    assert items[0].id == "rss-1"
    assert items[0].title == "RSS Item"
    assert str(items[0].url) == "https://example.com/rss-item"
    assert items[0].summary == "RSS summary"
    assert items[0].feed_title == "Example RSS"
    assert items[0].category == "tech"


def test_parse_atom_content_normalizes_item() -> None:
    feed = FeedConfig(url="https://example.com/atom.xml", category="essays")
    items = parse_feed_content((FIXTURES / "sample.atom").read_text(), feed)

    assert len(items) == 1
    assert items[0].id == "atom-1"
    assert items[0].title == "Atom Item"
    assert str(items[0].url) == "https://example.com/atom-item"
    assert items[0].summary == "Atom summary"
    assert items[0].feed_title == "Example Atom"
    assert items[0].category == "essays"


def test_rss_uses_article_link_and_keeps_distinct_guid() -> None:
    xml = """<rss version="2.0"><channel><title>Example</title>
      <item><title>Article</title><link>https://example.org/post</link>
        <guid isPermaLink="false">https://old.example.org/post</guid></item>
    </channel></rss>"""
    [post] = parse_feed_content(xml, FeedConfig(url="https://example.org/rss"))
    assert post.id == "https://old.example.org/post"
    assert str(post.url) == "https://example.org/post"
