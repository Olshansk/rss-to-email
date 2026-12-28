from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import Mock

import pytest
import requests
import yaml
from pydantic import ValidationError

from rss_to_email import usage_report as report
from rss_to_email.config import UsageSchedule, load_config
from rss_to_email.setup import sync_cron


@pytest.fixture
def scheduled(monkeypatch):
    env = {
        "GITHUB_ACTIONS": "true",
        "GITHUB_REPOSITORY": "Olshansk/rss-to-email",
        "GITHUB_RUN_ID": "123",
        "GITHUB_RUN_ATTEMPT": "1",
        "GITHUB_EVENT_NAME": "schedule",
        "RESEND_TEST_RECIPIENT": "owner@example.org",
        "RESEND_TEST_API_KEY": "mock-sender",
        "RESEND_USAGE_API_KEY": "mock-lookup",
    }
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    response = Mock(status_code=200)
    response.json.return_value = {
        "emails": {
            "daily": {"used": 12, "sent": 10, "received": 2, "limit": 100, "resets_at": "2026-12-15T00:00:00Z"},
            "monthly": {"used": 1200, "limit": 3000},
        }
    }
    lookup = Mock(return_value=response)
    send = Mock(return_value={"id": "accepted"})
    monkeypatch.setattr(report.requests, "get", lookup)
    monkeypatch.setattr(report.resend, "api_key", None)
    monkeypatch.setattr(report.resend.Emails, "send", send)
    return lookup, send


def test_account_totals_and_separate_sending_key(scheduled):
    lookup, send = scheduled
    report.run()
    lookup.assert_called_once_with(
        "https://api.resend.com/usage",
        headers={"Authorization": "Bearer mock-lookup"},
        timeout=15,
        allow_redirects=False,
    )
    assert report.resend.api_key == "mock-sender"
    send.assert_called_once()
    payload, options = send.call_args.args
    assert payload["to"] == ["owner@example.org"]
    assert options == {"idempotency_key": "rss-usage/123"}
    html = payload["html"]
    assert "88 remaining" in html and "1,800 remaining" in html and "40%" in html
    assert "Resets Dec 15, 2026 at 00:00 UTC" in html


def test_opt_in_fork_uses_config_and_falls_back_to_sending_key(scheduled, monkeypatch):
    lookup, send = scheduled
    monkeypatch.setenv("GITHUB_REPOSITORY", "other/example")
    monkeypatch.setenv("RESEND_API_KEY", "mock-fork")
    monkeypatch.setenv("RESEND_USAGE_API_KEY", "")
    config = load_config(Path("feeds.example.yaml"))
    monkeypatch.setattr(report, "load_config", lambda: config)
    report.run()
    lookup.assert_not_called()
    send.assert_not_called()
    config.delivery_enabled = True
    report.run()
    assert lookup.call_args.kwargs["headers"]["Authorization"] == "Bearer mock-fork"
    assert send.call_args.args[0]["to"] == [config.email.to]
    assert report.resend.api_key == "mock-fork"


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("GITHUB_EVENT_NAME", "push"),
        ("GITHUB_RUN_ATTEMPT", "2"),
        ("GITHUB_RUN_ID", ""),
        ("RESEND_TEST_API_KEY", ""),
        ("RESEND_TEST_RECIPIENT", "first@example.com,other@example.com"),
    ],
)
def test_reject_unsafe_run_before_lookup(scheduled, monkeypatch, name, value):
    lookup, send = scheduled
    monkeypatch.setenv(name, value)
    with pytest.raises(ValueError):
        report.run()
    lookup.assert_not_called()
    send.assert_not_called()


def test_access_probe_never_sends_or_prints_totals(scheduled, capsys):
    lookup, send = scheduled
    report.check_access()
    lookup.return_value.status_code = 403
    with pytest.raises(RuntimeError, match="access denied"):
        report.check_access()
    send.assert_not_called()
    assert capsys.readouterr() == ("", "")


def test_unavailable_permissions_never_report_zero(scheduled):
    lookup, send = scheduled
    lookup.return_value.status_code = 403
    with pytest.raises(RuntimeError, match="Access notice"):
        report.run()
    payload = send.call_args.args[0]
    assert "unavailable" in payload["subject"]
    assert "RESEND_USAGE_API_KEY" in payload["html"]
    assert "remaining" not in payload["html"]


@pytest.mark.parametrize("failure", ["bad_data", "timeout", "redirect", "provider_error"])
def test_invalid_data_does_not_send_or_expose_details(scheduled, failure):
    lookup, send = scheduled
    if failure == "timeout":
        lookup.side_effect = requests.Timeout("private")
    elif failure == "bad_data":
        lookup.return_value.json.return_value = {"emails": {"daily": "private"}}
    else:
        lookup.return_value.status_code = 302 if failure == "redirect" else 503
    with pytest.raises(RuntimeError, match="Could not verify") as error:
        report.run()
    assert "private" not in str(error.value)
    send.assert_not_called()


def test_usage_report_percent_first_and_resend_link():
    usage = report.EmailUsage(daily=report.Quota(used=1, limit=100), monthly=report.Quota(used=73, limit=3000))
    html = report.render_report(usage, datetime.now(UTC))
    assert 'href="https://resend.com/"' in html
    assert "1%</strong> (1 of 100 used)" in html
    assert "2%</strong> (73 of 3,000 used)" in html


def test_zero_unlimited_and_over_limit():
    usage = report.EmailUsage(daily=report.Quota(used=0, limit=None), monthly=report.Quota(used=103, limit=100))
    html = report.render_report(usage, datetime.now(UTC))
    assert "Unlimited" in html and "3 over limit" in html and "103%" in html
    assert "width:103%" not in html
    assert "0</strong> used" in html
    assert "103%</strong> (103 of 100 used)" in html
    assert report.Quota(used=0, limit=0).percent is None


def test_missing_confirmation(scheduled):
    _, send = scheduled
    send.return_value = {}
    with pytest.raises(RuntimeError, match="no email ID"):
        report.run()


def test_offline_preview(scheduled, tmp_path):
    lookup, send = scheduled
    path = tmp_path / "sample.html"
    report.preview(path)
    assert "1,740 remaining" in path.read_text()
    lookup.assert_not_called()
    send.assert_not_called()


def test_weekly_workflow_and_configurable_cadence(tmp_path):
    path = tmp_path / "usage.yml"
    path.write_text(Path(".github/workflows/resend-usage.yml").read_text())
    workflow = yaml.load(path.read_text(), Loader=yaml.BaseLoader)
    assert workflow["on"]["schedule"] == [{"cron": UsageSchedule().cron, "timezone": "America/Los_Angeles"}]
    assert workflow["permissions"] == {"contents": "read"}
    job = workflow["jobs"]["report"]
    assert "vars.RESEND_USAGE_REPORT == 'true'" in job["if"]
    assert job["steps"][-1]["if"] == "github.event_name == 'schedule'"
    assert UsageSchedule(frequency="monthly").cron == "0 9 1 * *"
    assert UsageSchedule(frequency="daily").cron == "0 9 * * *"
    custom = UsageSchedule(weekday=0, hour_pacific=15)
    with pytest.raises(ValueError, match="differs"):
        sync_cron(custom.cron, path, check=True)
    sync_cron(custom.cron, path, check=False)
    assert 'cron: "0 15 * * 0"' in path.read_text()
    assert 'timezone: "America/Los_Angeles"' in path.read_text()
    with pytest.raises(ValidationError):
        UsageSchedule(weekday=7)
