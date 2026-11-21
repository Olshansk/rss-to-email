import json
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
        "GITHUB_EVENT_PATH",
        "GITHUB_ACTOR",
        "GITHUB_REPOSITORY",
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


def test_workflow_is_dispatch_or_exact_label_and_read_only():
    workflow = yaml.load(Path(".github/workflows/resend-smoke.yml").read_text(), Loader=yaml.BaseLoader)
    assert set(workflow["on"]) == {"workflow_dispatch", "pull_request"}
    assert workflow["on"]["pull_request"] == {"types": ["labeled"], "branches": ["main"]}
    assert workflow["permissions"] == {"contents": "read"}
    job = workflow["jobs"]["smoke"]
    assert "github.run_attempt == '1'" in job["if"]
    assert smoke.TEMP_LABEL in job["if"]
    assert [s["env"] for s in job["steps"] if "env" in s] == [
        {"RESEND_TEST_API_KEY": "${{ secrets.RESEND_TEST_API_KEY }}"}
    ]


@pytest.mark.parametrize("variant", ["exact", "fork", "other-label", "other-actor", "other-pr", "other-head"])
def test_labeled_pr_path_is_exact(fake_resend, monkeypatch, tmp_path, variant):
    repo = {"full_name": smoke.TEMP_REPO}
    event = {
        "action": "labeled",
        "number": 1,
        "sender": {"login": "Olshansk"},
        "label": {"name": smoke.TEMP_LABEL},
        "pull_request": {
            "head": {"ref": "feat/fork-setup", "repo": repo.copy()},
            "base": {"ref": "main", "repo": repo.copy()},
        },
    }
    if variant == "fork":
        event["pull_request"]["head"]["repo"]["full_name"] = "someone/rss-to-email"
    if variant == "other-label":
        event["label"]["name"] = "another-label"
    if variant == "other-actor":
        event["sender"]["login"] = "someone"
    if variant == "other-pr":
        event["number"] = 2
    if variant == "other-head":
        event["pull_request"]["head"]["ref"] = "other"
    event_file = tmp_path / "event.json"
    event_file.write_text(json.dumps(event))
    for name, value in {
        "GITHUB_ACTIONS": "true",
        "GITHUB_EVENT_NAME": "pull_request",
        "GITHUB_RUN_ATTEMPT": "1",
        "GITHUB_RUN_ID": "123",
        "GITHUB_REPOSITORY_ID": "456",
        "GITHUB_REPOSITORY": smoke.TEMP_REPO,
        "GITHUB_ACTOR": "Olshansk",
        "GITHUB_EVENT_PATH": str(event_file),
        "RESEND_TEST_API_KEY": "test-only-fake-key",
    }.items():
        monkeypatch.setenv(name, value)
    if variant == "exact":
        smoke.run(send=True)
        fake_resend.assert_called_once()
        assert fake_resend.call_args.args[0]["to"] == ["owner@example.com"]
        assert fake_resend.call_args.args[1] == {
            "idempotency_key": f"rss-to-email-smoke/v1/456/pr-1/{smoke.TEMP_LABEL}"
        }
    else:
        with pytest.raises(ValueError, match="first attempt"):
            smoke.run(send=True)
        fake_resend.assert_not_called()
