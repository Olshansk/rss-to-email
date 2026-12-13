from pathlib import Path

from rss_to_email.config import FeedConfig
from rss_to_email.feed_reader import VITALIK_FEED, parse_feed_content
from rss_to_email.html_renderer import render_digest

FIXTURES = Path(__file__).parent / "fixtures"


def test_vitalik_article_links_use_the_publisher_site_and_keep_original_ids() -> None:
    old = "https://vitalik.ca/general/2026/example.html?lang=en#proof"
    other = "https://vitalik.ca.example.org/post"
    xml = f"""<rss version="2.0"><channel><title>Vitalik</title>
      <item><title>Article</title><link>{old}</link></item>
      <item><title>External</title><link>{other}</link></item>
    </channel></rss>"""
    posts = parse_feed_content(xml, FeedConfig(url=VITALIK_FEED))
    assert posts[0].id == old
    assert str(posts[1].url) == other
    html = render_digest(posts, "minimal")
    assert 'href="https://vitalik.eth.limo/general/2026/example.html?lang=en#proof"' in html
    assert old not in html
    assert str(parse_feed_content(xml, FeedConfig(url="https://example.org/rss"))[0].url) == old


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
