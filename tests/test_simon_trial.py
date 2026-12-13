from datetime import UTC, datetime

import pytest

from rss_to_email.models import FeedItem
from rss_to_email.seen_items_store import load_seen_ids
from rss_to_email.simon_trial import HACKER_NEWS_FEED, STATE_PATH, run
from rss_to_email.smoke import SIMON_FEED


@pytest.fixture
def sandbox_env(monkeypatch):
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
        assert path == STATE_PATH
        return saved.copy()

    def save(ids, path):
        assert path == STATE_PATH
        saved.update(ids)

    def send(payload, options):
        sent.append(payload)
        assert options["idempotency_key"].startswith("rss-simon-trial/")
        return {"id": "test-delivery"}

    monkeypatch.setattr("rss_to_email.simon_trial.fetch_feed", fetch)
    monkeypatch.setattr("rss_to_email.simon_trial.load_seen_ids", load)
    monkeypatch.setattr("rss_to_email.simon_trial.save_seen_ids", save)
    monkeypatch.setattr("rss_to_email.simon_trial.resend.Emails.send", send)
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


def test_empty_simon_feed_fails_instead_of_reporting_no_new_posts(sandbox_env, monkeypatch):
    monkeypatch.setattr("rss_to_email.simon_trial.load_seen_ids", lambda path: set())
    monkeypatch.setattr("rss_to_email.simon_trial.fetch_feed", lambda feed: [])
    with pytest.raises(ValueError, match="no entries"):
        run()


def test_evening_digest_includes_hacker_news_and_remembers_sent_posts(sandbox_env, monkeypatch, tmp_path):
    monkeypatch.setenv("RSS_INCLUDE_HACKER_NEWS", "true")
    state = tmp_path / "seen.json"
    monkeypatch.setattr("rss_to_email.simon_trial.STATE_PATH", state)

    def fetch(feed):
        published = datetime(2026, 5, 13, tzinfo=UTC)
        return [
            FeedItem(
                id=str(feed.url),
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

    monkeypatch.setattr("rss_to_email.simon_trial.fetch_feed", fetch)
    monkeypatch.setattr("rss_to_email.simon_trial.resend.Emails.send", send)
    run()
    run()

    assert len(sent) == 1
    assert sent[0]["subject"] == "Simon Willison and Hacker News digest: 2 new posts"
    assert "New from Simon Willison" in sent[0]["html"]
    assert "New from Hacker News" in sent[0]["html"]
    assert load_seen_ids(state) == {SIMON_FEED, HACKER_NEWS_FEED}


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
    monkeypatch.setattr("rss_to_email.simon_trial.fetch_feed", fail_fetch)
    with pytest.raises(ValueError):
        run()
