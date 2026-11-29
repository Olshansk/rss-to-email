"""Exercise the real CLI with a single loopback feed and a fake email provider."""

import json
import os
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import pytest
import yaml


@pytest.mark.parametrize("per_entry", [False, True])
def test_cli_loopback_preview_send_and_deduplicate(tmp_path, per_entry):
    root = Path(__file__).resolve().parents[1]
    (tmp_path / "templates").symlink_to(root / "templates", target_is_directory=True)
    calls = tmp_path / "fake-resend.jsonl"
    adapter = tmp_path / "fake-provider"
    adapter.mkdir()
    (adapter / "resend.py").write_text(
        """
import json
from pathlib import Path
import os

class Emails:
    @staticmethod
    def send(payload):
        assert api_key == 'fake-test-key'
        if os.environ.get('RSS_TEST_FAIL_SECOND') and 'Second synthetic article' in payload['subject']:
            raise RuntimeError('fixture rejected second article')
        with Path(os.environ['RSS_TEST_LOG']).open('a') as stream:
            stream.write(json.dumps(payload) + '\\n')
        return {'id': 'fixture-only'}
"""
    )

    class FixtureFeed(BaseHTTPRequestHandler):
        def do_GET(self):
            assert self.path == "/rss"
            self.send_response(200)
            self.send_header("Content-Type", "application/rss+xml")
            self.end_headers()
            items = b'<item><title>One synthetic article</title><guid isPermaLink="false">test-item-1</guid></item>'
            if per_entry:
                items += (
                    b'<item><title>Duplicate article</title><guid isPermaLink="false">test-item-1</guid></item>'
                    b'<item><title>Second synthetic article</title><guid isPermaLink="false">test-item-2</guid></item>'
                )
            self.wfile.write(b'<rss version="2.0"><channel><title>Fixture feed</title>' + items + b"</channel></rss>")

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), FixtureFeed) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            config = {
                "delivery_enabled": False,
                "feeds": [{"url": f"http://127.0.0.1:{server.server_port}/rss"}],
                "email": {"to": "recipient@example.com", "from": "fixture@example.com"},
                "digest": {"mode": "per_entry", "max_items": 2} if per_entry else {"max_items": 1},
            }
            (tmp_path / "feeds.yaml").write_text(yaml.safe_dump(config))

            def cli(*args, fake_key=False, fail_second=False):
                env = {
                    k: v
                    for k, v in os.environ.items()
                    if k.lower() not in {"resend_api_key", "http_proxy", "https_proxy", "all_proxy"}
                }
                env.update(
                    PYTHONPATH=os.pathsep.join((str(adapter), str(root / "src"))),
                    RSS_TEST_LOG=str(calls),
                    NO_PROXY="127.0.0.1",
                )
                if fake_key:
                    env["RESEND_API_KEY"] = "fake-test-key"
                if fail_second:
                    env["RSS_TEST_FAIL_SECOND"] = "1"
                return subprocess.run(
                    [sys.executable, "-m", "rss_to_email.main", *args],
                    cwd=tmp_path,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=15,
                    check=not fail_second,
                )

            state = tmp_path / "state/feed-cache.json"
            cli("--dry-run", "preview.html")
            preview = (tmp_path / "preview.html").read_text()
            assert "One synthetic article" in preview
            assert "Second synthetic article" not in preview
            assert not calls.exists() and not state.exists()

            config["delivery_enabled"] = True
            (tmp_path / "feeds.yaml").write_text(yaml.safe_dump(config))
            if per_entry:
                failed = cli(fake_key=True, fail_second=True)
                assert failed.returncode != 0
                assert "fixture rejected second article" in failed.stderr
                assert json.loads(state.read_text())["seen_ids"] == ["test-item-1"]
            assert "fixture-only" in cli(fake_key=True).stderr
            expected_ids = ["test-item-1", "test-item-2"] if per_entry else ["test-item-1"]
            assert json.loads(state.read_text())["seen_ids"] == expected_ids
            assert "No new items" in cli(fake_key=True).stderr

            payloads = [json.loads(line) for line in calls.read_text().splitlines()]
            assert len(payloads) == len(expected_ids)
            first = payloads[0]
            assert first["to"] == ["recipient@example.com"]
            assert "One synthetic article" in first["html"]
            assert "Second synthetic article" not in first["html"]
            if per_entry:
                first, second = payloads
                assert first["subject"] == "Fixture feed: One synthetic article"
                assert second["subject"] == "Fixture feed: Second synthetic article"
                assert "Second synthetic article" in second["html"]
                assert "One synthetic article" not in second["html"]
            else:
                assert first["subject"] == "Fixture feed: One synthetic article"
        finally:
            server.shutdown()
            worker.join(timeout=5)
