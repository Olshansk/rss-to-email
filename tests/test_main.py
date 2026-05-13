from datetime import UTC, datetime
from pathlib import Path

from rss_to_email.main import run
from rss_to_email.models import FeedItem


def test_run_does_not_send_when_no_new_items(tmp_path: Path, monkeypatch) -> None:
    config_path = tmp_path / "feeds.yaml"
    config_path.write_text(
        """
feeds:
  - url: https://example.com/rss.xml
email:
  to: me@example.com
  from: rss@example.com
""",
    )
    feed_item = FeedItem(
        id="seen",
        title="Seen",
        url="https://example.com/seen",
        published=datetime(2026, 5, 12, tzinfo=UTC),
        feed_title="Example",
        feed_url="https://example.com/rss.xml",
    )

    monkeypatch.setattr("rss_to_email.main.load_seen_ids", lambda: {"seen"})
    monkeypatch.setattr("rss_to_email.main.fetch_feed", lambda feed: [feed_item])

    def fail_send(*args: object, **kwargs: object) -> None:
        raise AssertionError("send_digest should not be called")

    monkeypatch.setattr("rss_to_email.main.send_digest", fail_send)

    assert run(config_path) == 0


def test_run_saves_state_after_successful_send(tmp_path: Path, monkeypatch) -> None:
    config_path = tmp_path / "feeds.yaml"
    config_path.write_text(
        """
feeds:
  - url: https://example.com/rss.xml
email:
  to: me@example.com
  from: rss@example.com
digest:
  template: minimal
""",
    )
    feed_item = FeedItem(
        id="new",
        title="New",
        url="https://example.com/new",
        published=datetime(2026, 5, 12, tzinfo=UTC),
        feed_title="Example",
        feed_url="https://example.com/rss.xml",
    )
    saved_ids = {}

    monkeypatch.setattr("rss_to_email.main.load_seen_ids", lambda: set())
    monkeypatch.setattr("rss_to_email.main.fetch_feed", lambda feed: [feed_item])
    monkeypatch.setattr("rss_to_email.main.render_digest", lambda items, template: "<p>Digest</p>")
    monkeypatch.setattr("rss_to_email.main.send_digest", lambda email, html, item_count: {"id": "email_123"})
    monkeypatch.setattr("rss_to_email.main.save_seen_ids", lambda seen_ids: saved_ids.update({"ids": seen_ids}))

    assert run(config_path) == 0
    assert saved_ids["ids"] == {"new"}
