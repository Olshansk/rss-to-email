from pathlib import Path

import pytest
import yaml

from rss_to_email.config import AppConfig, load_config
from rss_to_email.setup import configure, sync_schedule


def test_resume_preserves_custom_settings(tmp_path, monkeypatch):
    path = tmp_path / "feeds.yaml"
    path.write_text(Path("feeds.example.yaml").read_text().replace("minimal", "dark"))
    before = path.read_text()
    monkeypatch.setattr("builtins.input", lambda prompt: "")
    config = configure(path, tmp_path / "missing")
    assert config.digest.template == "dark"
    assert not config.delivery_enabled
    assert load_config(path) == AppConfig.model_validate(yaml.safe_load(before))
    assert path.read_text() == before


def test_invalid_setup_does_not_overwrite(tmp_path, monkeypatch):
    path = tmp_path / "feeds.yaml"
    original = Path("feeds.example.yaml").read_text()
    path.write_text(original)
    monkeypatch.setattr("builtins.input", lambda prompt: "bad address")
    with pytest.raises(ValueError):
        configure(path, path)
    assert path.read_text() == original


@pytest.mark.parametrize(
    ("frequency", "hour", "cron"),
    [("daily", 8, "0 8 * * *"), ("weekly", 21, "0 21 * * 1"), ("hourly", 14, "0 * * * *")],
)
def test_schedule_sync(tmp_path, frequency, hour, cron):
    config = load_config(Path("feeds.example.yaml"))
    config.schedule = config.schedule.model_validate({"frequency": frequency, "hour_utc": hour})
    path = tmp_path / "workflow.yml"
    path.write_text(Path(".github/workflows/digest.yml").read_text())
    sync_schedule(config, path)
    assert f'cron: "{cron}"' in path.read_text()
    sync_schedule(config, path, check=True)
    path.write_text(path.read_text().replace(cron, "17 3 * * *"))
    with pytest.raises(ValueError, match="differs"):
        sync_schedule(config, path, check=True)


def test_setup_from_example(tmp_path, monkeypatch):
    answers = iter(["owner@example.com", "onboarding@resend.dev", "https://example.com/atom"])
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
    config = configure(tmp_path / "feeds.yaml", Path("feeds.example.yaml"))
    assert config.email.to == "owner@example.com"
    assert str(config.feeds[0].url) == "https://example.com/atom"
    assert not config.delivery_enabled


def test_changed_feeds_keep_metadata_of_retained_urls(tmp_path, monkeypatch):
    path = tmp_path / "feeds.yaml"
    data = yaml.safe_load(Path("feeds.example.yaml").read_text())
    retained = {"url": "https://example.org", "category": "research"}
    data["feeds"] = [{"url": "https://removed.example.org/rss", "category": "remove"}, retained]
    path.write_text(yaml.safe_dump(data))
    answers = iter(["", "", "https://example.org/, https://added.example.org/rss,"])
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
    config = configure(path, path)
    assert [feed.category for feed in config.feeds] == ["research", "general"]
    assert yaml.safe_load(path.read_text())["feeds"][0] == retained
    assert not config.delivery_enabled
