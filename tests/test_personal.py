from datetime import UTC, datetime, timedelta

import pytest

from rss_to_email.feeds.base import DAILY_START
from rss_to_email.feeds.drew import DREW_CUTOVER, DREW_FEED
from rss_to_email.feeds.hacker_news import HACKER_NEWS_FEED
from rss_to_email.feeds.simon import SIMON_FEED
from rss_to_email.models import FeedItem
from rss_to_email.personal import STATE_DIR, run
from rss_to_email.seen_items_store import load_seen_ids


@pytest.fixture
def sandbox_env(monkeypatch):
    monkeypatch.delenv("RSS_DIGEST", raising=False)
    for name, value in {
        "GITHUB_ACTIONS": "true",
        "GITHUB_EVENT_NAME": "schedule",
        "GITHUB_RUN_ATTEMPT": "1",
        "RSS_SIMON_TRIAL_START": "2026-05-12T00:00:00+00:00",
        "RESEND_TEST_RECIPIENT": "me@example.com",
        "RESEND_TEST_API_KEY": "fake-test-key",
    }.items():
        monkeypatch.setenv(name, value)


@pytest.mark.parametrize("multiple", [False, True])
def test_sandbox_sends_only_one_message_without_old_or_seen_items(sandbox_env, monkeypatch, multiple):
    def item(item_id, date):
        return FeedItem(
            id=item_id,
            title=item_id,
            url=f"https://example.com/{item_id}",
            published=datetime(2026, 5, date, tzinfo=UTC),
            feed_title="Simon Willison",
            feed_url=SIMON_FEED,
        )

    def fetch(feed):
        assert str(feed.url) == SIMON_FEED
        items = [item("old", 12), item("seen", 13), item("new", 14), item("new", 14)]
        return [*items, item("also-new", 15)] if multiple else items

    sent = []
    saved = {"seen"}

    def load(path):
        assert path == STATE_DIR / "simon-trial.json"
        return saved.copy()

    def save(ids, path):
        assert path == STATE_DIR / "simon-trial.json"
        saved.update(ids)

    def send(payload, options):
        sent.append(payload)
        assert options["idempotency_key"].startswith("rss-simon-trial/")
        return {"id": "test-delivery"}

    monkeypatch.setattr("rss_to_email.personal.fetch_feed", fetch)
    monkeypatch.setattr("rss_to_email.personal.load_seen_ids", load)
    monkeypatch.setattr("rss_to_email.personal.save_seen_ids", save)
    monkeypatch.setattr("rss_to_email.email_sender.resend.Emails.send", send)
    run()
    run()

    assert len(sent) == 1
    assert sent[0]["from"] == "RSS-to-Email <onboarding@resend.dev>"
    assert sent[0]["to"] == ["me@example.com"]
    subject = "Simon Willison digest: 2 new posts" if multiple else "Simon Willison digest: 1 new post"
    assert sent[0]["subject"] == subject
    assert f"<title>{subject}</title>" in sent[0]["html"]
    assert "/old" not in sent[0]["html"]
    assert "/seen" not in sent[0]["html"]
    assert sent[0]["html"].count('data-post-card bgcolor="#f3f5f7"') == (2 if multiple else 1)
    assert sent[0]["html"].count('data-white-gap aria-hidden="true" height="20" bgcolor="#ffffff"') == (
        2 if multiple else 0
    )
    assert saved == ({"seen", "new", "also-new"} if multiple else {"seen", "new"})


@pytest.mark.parametrize("digest", ["simon", "drew", "openai", "vitalik"])
def test_empty_feed_fails_instead_of_reporting_no_new_posts(sandbox_env, monkeypatch, digest):
    monkeypatch.setenv("RSS_DIGEST", digest)
    monkeypatch.setattr("rss_to_email.personal.load_seen_ids", lambda path: set())
    monkeypatch.setattr("rss_to_email.personal.fetch_feed", lambda feed: [])
    with pytest.raises(ValueError, match="no entries"):
        run()


def test_daily_digests_are_independent_and_skip_archives(sandbox_env, monkeypatch, tmp_path):
    monkeypatch.setattr("rss_to_email.personal.STATE_DIR", tmp_path)
    sent = []

    def fetch(feed):
        def item(name, days):
            return FeedItem(
                id=name,
                title=f"{feed.category} {name}",
                url=f"https://example.org/{name}",
                published=DAILY_START + timedelta(days=days),
                feed_title=feed.category,
                feed_url=feed.url,
            )

        return [item("archive", -1), item("first", 0), item("latest", 1), item("latest", 1)]

    def send(payload, options):
        sent.append((payload, options["idempotency_key"]))
        return {"id": "fixture-only"}

    monkeypatch.setattr("rss_to_email.personal.fetch_feed", fetch)
    monkeypatch.setattr("rss_to_email.email_sender.resend.Emails.send", send)
    for digest, label in (("openai", "OpenAI"), ("vitalik", "Vitalik Buterin")):
        monkeypatch.setenv("RSS_DIGEST", digest)
        run()
        run()
        payload, key = sent[-1]
        assert payload["subject"] == f"{label} digest: 2 new posts"
        assert f"{label} latest" in payload["html"]
        assert "archive" not in payload["html"]
        assert key.startswith(f"rss-{digest}-trial/")
        assert load_seen_ids(tmp_path / f"{digest}-trial.json") == {"first", "latest"}

    assert len(sent) == 2
    assert not (tmp_path / "simon-trial.json").exists()


def test_evening_digests_send_separate_emails_and_keep_separate_state(sandbox_env, monkeypatch, tmp_path):
    monkeypatch.setattr("rss_to_email.personal.STATE_DIR", tmp_path)

    def fetch(feed):
        assert str(feed.url) in {SIMON_FEED, HACKER_NEWS_FEED}
        published = datetime(2026, 5, 13, tzinfo=UTC)
        return [
            FeedItem(
                id="shared-story",
                title=f"New from {feed.category}",
                url=feed.url,
                published=published,
                feed_title=feed.category,
                feed_url=feed.url,
                category=feed.category,
            )
        ]

    sent = []

    def send(payload, _options):
        sent.append(payload)
        return {"id": "fixture-only"}

    monkeypatch.setattr("rss_to_email.personal.fetch_feed", fetch)
    monkeypatch.setattr("rss_to_email.email_sender.resend.Emails.send", send)
    for digest in ("simon", "hacker-news"):
        monkeypatch.setenv("RSS_DIGEST", digest)
        run()
        run()
        assert load_seen_ids(tmp_path / f"{digest}-trial.json") == {"shared-story"}

    assert [email["subject"] for email in sent] == [
        "Simon Willison digest: 1 new post",
        "Hacker News digest: 1 new post",
    ]
    assert "New from Simon Willison" in sent[0]["html"]
    assert "New from Hacker News" not in sent[0]["html"]
    assert "New from Hacker News" in sent[1]["html"]
    assert "New from Simon Willison" not in sent[1]["html"]


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("GITHUB_EVENT_NAME", "workflow_dispatch"),
        ("GITHUB_RUN_ATTEMPT", "2"),
        ("RSS_SIMON_TRIAL_START", ""),
        ("RESEND_TEST_RECIPIENT", "a@example.com,b@example.com"),
        ("RESEND_TEST_API_KEY", ""),
    ],
)
def test_sandbox_rejects_unsafe_or_missing_input_before_fetching(sandbox_env, monkeypatch, name, value):
    def fail_fetch(_):
        raise AssertionError("Feed should not be fetched with unsafe configuration")

    monkeypatch.setenv(name, value)
    monkeypatch.setattr("rss_to_email.personal.fetch_feed", fail_fetch)
    with pytest.raises(ValueError):
        run()


@pytest.mark.parametrize("result", [{}, None])
def test_no_state_without_acceptance(sandbox_env, monkeypatch, tmp_path, result):
    monkeypatch.setattr("rss_to_email.personal.STATE_DIR", tmp_path)
    item = FeedItem(
        id="1", title="Test", url=SIMON_FEED, published=datetime.now(UTC), feed_title="Simon", feed_url=SIMON_FEED
    )
    monkeypatch.setattr("rss_to_email.personal.fetch_feed", lambda feed: [item])

    def send(*args):
        if result is None:
            raise TimeoutError
        return result

    monkeypatch.setattr("rss_to_email.email_sender.resend.Emails.send", send)
    with pytest.raises(RuntimeError, match="provider activity"):
        run()
    assert not list(tmp_path.iterdir())


def test_manual_hn_digest_uses_production_state_and_deduplicates(sandbox_env, monkeypatch, tmp_path):
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    monkeypatch.setenv("RSS_DIGEST", "hacker-news")
    monkeypatch.setattr("rss_to_email.personal.STATE_DIR", tmp_path)

    def item(item_id):
        return FeedItem(
            id=item_id,
            title=item_id,
            url=f"https://example.org/{item_id}",
            published=datetime(2026, 12, 20, tzinfo=UTC),
            feed_title="Hacker News",
            feed_url=HACKER_NEWS_FEED,
        )

    seen_path = tmp_path / "hacker-news-trial.json"
    from rss_to_email.seen_items_store import save_seen_ids

    save_seen_ids({"already-sent"}, seen_path)
    entries = [item("already-sent"), item("new")]
    sent = []

    def fetch(feed):
        assert str(feed.url) == HACKER_NEWS_FEED
        return entries

    def send(payload, options):
        sent.append(payload)
        assert options["idempotency_key"].startswith("rss-hacker-news-trial/")
        return {"id": "mock-delivery"}

    monkeypatch.setattr("rss_to_email.personal.fetch_feed", fetch)
    monkeypatch.setattr("rss_to_email.email_sender.resend.Emails.send", send)
    run()
    run()

    assert len(sent) == 1
    assert sent[0]["subject"] == "Hacker News digest: 1 new post"
    assert "already-sent" not in sent[0]["html"]
    assert load_seen_ids(seen_path) == {"already-sent", "new"}


@pytest.mark.parametrize("digest", ["simon", "drew", "openai", "vitalik"])
def test_manual_delivery_rejects_non_hn_digest(sandbox_env, monkeypatch, digest):
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    monkeypatch.setenv("RSS_DIGEST", digest)

    def fail_fetch(_):
        raise AssertionError("Manual delivery must not fetch another digest")

    monkeypatch.setattr("rss_to_email.personal.fetch_feed", fail_fetch)
    with pytest.raises(ValueError, match="manual HN-only"):
        run()


def test_manual_hn_delivery_rejects_rerun(sandbox_env, monkeypatch):
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")
    monkeypatch.setenv("RSS_DIGEST", "hacker-news")
    with pytest.raises(ValueError, match="first attempt"):
        run()


def test_drew_migration_skips_blogtrottr_posts_and_sends_next_post_once(sandbox_env, monkeypatch, tmp_path):
    monkeypatch.setenv("RSS_DIGEST", "drew")
    monkeypatch.setattr("rss_to_email.personal.STATE_DIR", tmp_path)

    def item(item_id, published):
        return FeedItem(
            id=item_id,
            title=item_id,
            url=f"https://www.dbreunig.com/{item_id}.html",
            published=published,
            feed_title="Drew Breunig",
            feed_url=DREW_FEED,
        )

    archive = item("archive", DREW_CUTOVER - timedelta(days=3))
    delivered = item("the-year-coding-became-content", DREW_CUTOVER)
    new = item("new-post", DREW_CUTOVER + timedelta(days=1))
    entries = [archive, delivered]
    sent = []

    def fetch(feed):
        assert str(feed.url) == DREW_FEED
        return entries

    def send(payload, options):
        assert options["idempotency_key"].startswith("rss-drew-trial/")
        sent.append(payload)
        return {"id": "fixture-only"}

    monkeypatch.setattr("rss_to_email.personal.fetch_feed", fetch)
    monkeypatch.setattr("rss_to_email.email_sender.resend.Emails.send", send)
    run()
    assert sent == []
    assert not list(tmp_path.iterdir())

    entries.append(new)
    run()
    run()
    assert len(sent) == 1
    assert sent[0]["subject"] == "Drew Breunig digest: 1 new post"
    assert "new-post" in sent[0]["html"]
    assert "the-year-coding-became-content" not in sent[0]["html"]
    assert "archive" not in sent[0]["html"]
    assert load_seen_ids(tmp_path / "drew-trial.json") == {"new-post"}
