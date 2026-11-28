"""Exercise the real CLI with a single loopback feed and a fake email provider."""

import json
import os
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import yaml


def test_cli_loopback_preview_send_and_deduplicate(tmp_path):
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
            self.wfile.write(
                b'<rss version="2.0"><channel><title>Fixture feed</title><item>'
                b'<title>One synthetic article</title><guid isPermaLink="false">test-item-1</guid>'
                b"</item></channel></rss>"
            )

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
                "digest": {"max_items": 1},
            }
            (tmp_path / "feeds.yaml").write_text(yaml.safe_dump(config))

            def cli(*args, fake_key=False):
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
                return subprocess.run(
                    [sys.executable, "-m", "rss_to_email.main", *args],
                    cwd=tmp_path,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=15,
                    check=True,
                )

            state = tmp_path / "state/feed-cache.json"
            cli("--dry-run", "preview.html")
            assert "One synthetic article" in (tmp_path / "preview.html").read_text()
            assert not calls.exists() and not state.exists()

            config["delivery_enabled"] = True
            (tmp_path / "feeds.yaml").write_text(yaml.safe_dump(config))
            assert "fixture-only" in cli(fake_key=True).stderr
            assert json.loads(state.read_text())["seen_ids"] == ["test-item-1"]
            assert "No new items" in cli(fake_key=True).stderr
            (payload,) = [json.loads(line) for line in calls.read_text().splitlines()]
            assert payload["to"] == ["recipient@example.com"]
            assert "One synthetic article" in payload["html"]
        finally:
            server.shutdown()
            worker.join(timeout=5)
