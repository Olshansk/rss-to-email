from pathlib import Path
from unittest.mock import Mock

import pytest
import yaml

from rss_to_email import smoke


@pytest.fixture
def fake_resend(monkeypatch):
    for key in (
        "RESEND_TEST_API_KEY",
        "GITHUB_ACTIONS",
        "GITHUB_EVENT_NAME",
        "GITHUB_RUN_ATTEMPT",
        "GITHUB_RUN_ID",
        "GITHUB_REPOSITORY_ID",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("SMOKE_RECIPIENT", "owner@example.com")
    monkeypatch.setenv("RESEND_TEST_RECIPIENT", "owner@example.com")
    monkeypatch.setenv("RESEND_API_KEY", "not-the-test-key")
    send = Mock(return_value={"id": "fake-acceptance"})
    monkeypatch.setattr(smoke.resend.Emails, "send", send)
    monkeypatch.setattr(smoke.resend, "api_key", None)
    return send


def test_preview_uses_only_fixture_and_is_deterministic(fake_resend, tmp_path, monkeypatch):
    templates = Path.cwd() / "templates"
    monkeypatch.chdir(tmp_path)
    (tmp_path / "templates").symlink_to(templates, target_is_directory=True)
    assert smoke.render_fixture() == smoke.render_fixture()
    smoke.run(send=False)
    fake_resend.assert_not_called()
    assert not (tmp_path / "state").exists()
    assert not (tmp_path / "feeds.yaml").exists()


def test_real_path_uses_one_recipient_and_test_key_only(fake_resend, monkeypatch):
    for name, value in {
        "GITHUB_ACTIONS": "true",
        "GITHUB_EVENT_NAME": "workflow_dispatch",
        "GITHUB_RUN_ATTEMPT": "1",
        "GITHUB_RUN_ID": "123",
        "GITHUB_REPOSITORY_ID": "456",
    }.items():
        monkeypatch.setenv(name, value)
    with pytest.raises(ValueError, match="RESEND_TEST_API_KEY"):
        smoke.run(send=True)
    fake_resend.assert_not_called()
    monkeypatch.setenv("RESEND_TEST_API_KEY", "test-only-fake-key")
    smoke.run(send=True)
    fake_resend.assert_called_once()
    params, options = fake_resend.call_args.args
    assert params["from"] == "onboarding@resend.dev"
    assert params["to"] == ["owner@example.com"]
    assert smoke.ARTICLE in params["html"]
    assert options == {"idempotency_key": "rss-to-email-smoke/v1/456/123"}
    assert smoke.resend.api_key == "test-only-fake-key"


def test_rejects_unapproved_recipient_and_repeat_attempt(fake_resend, monkeypatch):
    monkeypatch.setenv("SMOKE_RECIPIENT", "someone-else@example.com")
    with pytest.raises(ValueError, match="exact single inbox"):
        smoke.run(send=True)
    monkeypatch.setenv("SMOKE_RECIPIENT", "owner@example.com")
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")
    monkeypatch.setenv("GITHUB_RUN_ID", "123")
    monkeypatch.setenv("GITHUB_REPOSITORY_ID", "456")
    monkeypatch.setenv("RESEND_TEST_API_KEY", "test-only-fake-key")
    with pytest.raises(ValueError, match="first attempt"):
        smoke.run(send=True)
    fake_resend.assert_not_called()


def test_workflow_is_manual_only_and_read_only():
    workflow = yaml.load(Path(".github/workflows/resend-smoke.yml").read_text(), Loader=yaml.BaseLoader)
    assert list(workflow["on"]) == ["workflow_dispatch"]
    assert workflow["permissions"] == {"contents": "read"}
    job = workflow["jobs"]["smoke"]
    assert job["if"] == "github.run_attempt == '1'"
    assert [s["env"] for s in job["steps"] if "env" in s] == [
        {"RESEND_TEST_API_KEY": "${{ secrets.RESEND_TEST_API_KEY }}"}
    ]


def test_simon_source_uses_one_owner_digest(fake_resend, monkeypatch):
    for name, value in {
        "GITHUB_ACTIONS": "true",
        "GITHUB_EVENT_NAME": "workflow_dispatch",
        "GITHUB_RUN_ATTEMPT": "1",
        "GITHUB_RUN_ID": "123",
        "GITHUB_REPOSITORY_ID": "456",
        "RESEND_TEST_API_KEY": "test-only-fake-key",
    }.items():
        monkeypatch.setenv(name, value)
    render = Mock(return_value=("<p>Real feed preview</p>", 5))
    monkeypatch.setattr(smoke, "render_simon", render)
    smoke.run(send=True, source="simon")
    fake_resend.assert_called_once()
    params, _ = fake_resend.call_args.args
    assert params["to"] == ["owner@example.com"]
    assert params["subject"] == "[Test digest] Simon Willison (5 items)"
    assert params["html"] == "<p>Real feed preview</p>"
