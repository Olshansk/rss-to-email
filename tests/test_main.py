from datetime import UTC, datetime
from pathlib import Path

from rss_to_email.main import run
from rss_to_email.models import FeedItem


def test_run_does_not_send_when_no_new_items(tmp_path: Path, monkeypatch) -> None:
    config_path = tmp_path / "feeds.yaml"
    config_path.write_text(
        """
delivery_enabled: true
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
delivery_enabled: true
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
    monkeypatch.setattr("rss_to_email.main.render_digest", lambda items, template, **kw: "<p>Digest</p>")
    monkeypatch.setattr("rss_to_email.main.send_digest", lambda email, html, item_count: {"id": "email_123"})
    monkeypatch.setattr("rss_to_email.main.save_seen_ids", lambda seen_ids: saved_ids.update({"ids": seen_ids}))

    assert run(config_path) == 0
    assert saved_ids["ids"] == {"new"}


def test_disabled_delivery_does_not_fetch(tmp_path, monkeypatch):
    config = tmp_path / "feeds.yaml"
    config.write_text(Path("feeds.example.yaml").read_text())
    monkeypatch.setattr("rss_to_email.main.fetch_feed", lambda feed: (_ for _ in ()).throw(AssertionError()))
    assert run(config) == 0


def test_fixture_preview_and_failed_delivery_leave_state_untouched(tmp_path, monkeypatch):
    import pytest

    from rss_to_email.feed_reader import parse_feed_content

    root = Path.cwd()
    config = tmp_path / "feeds.yaml"
    config.write_text((root / "feeds.example.yaml").read_text())
    xml = (root / "tests/fixtures/sample.rss").read_text()
    monkeypatch.setattr("rss_to_email.main.fetch_feed", lambda feed: parse_feed_content(xml, feed))
    monkeypatch.chdir(tmp_path)
    # Renderer resolves templates relative to the repository working directory.
    (tmp_path / "templates").symlink_to(root / "templates", target_is_directory=True)
    preview = tmp_path / "preview.html"
    assert run(config, dry_run=preview) == 0
    assert "<html" in preview.read_text()
    assert not (tmp_path / "state").exists()
    config.write_text(config.read_text().replace("delivery_enabled: false", "delivery_enabled: true"))

    def fail_send(*args, **kwargs):
        raise RuntimeError("provider failure")

    monkeypatch.setattr("rss_to_email.main.send_digest", fail_send)
    with pytest.raises(RuntimeError, match="provider failure"):
        run(config)
    assert not (tmp_path / "state").exists()

    monkeypatch.setattr("rss_to_email.main.send_digest", lambda *args: {})
    with pytest.raises(RuntimeError, match="no message ID"):
        run(config)
    assert not (tmp_path / "state").exists()


def test_per_entry_caps_sends_and_requires_acknowledgment(tmp_path, monkeypatch):
    import pytest

    config_path = tmp_path / "feeds.yaml"
    config_path.write_text(
        """
delivery_enabled: true
feeds:
  - url: https://example.com/rss.xml
email:
  to: me@example.com
  from: rss@example.com
digest:
  mode: per_entry
  max_items: 1
"""
    )
    items = [
        FeedItem(
            id=str(i),
            title=f"Post {i}",
            url=f"https://example.com/{i}",
            published=datetime(2026, 5, i, tzinfo=UTC),
            feed_title="Example",
            feed_url="https://example.com/rss.xml",
        )
        for i in (1, 2)
    ]
    sent = []
    checkpoints = []
    response = {}

    def send(email, html, subject):
        sent.append(subject)
        return response

    monkeypatch.setattr("rss_to_email.main.load_seen_ids", set)
    monkeypatch.setattr("rss_to_email.main.fetch_feed", lambda feed: items)
    monkeypatch.setattr("rss_to_email.main.send_digest", send)
    monkeypatch.setattr("rss_to_email.main.save_seen_ids", lambda ids: checkpoints.append(set(ids)))

    with pytest.raises(RuntimeError, match="no message ID"):
        run(config_path)
    assert sent == ["Example: Post 2"]
    assert checkpoints == []

    response["id"] = "fixture-only"
    assert run(config_path) == 0
    assert sent == ["Example: Post 2", "Example: Post 2"]
    assert checkpoints == [{"2"}]
