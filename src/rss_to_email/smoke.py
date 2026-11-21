"""Render or send one fixed synthetic digest without touching production state."""

import argparse
import json
import os
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import resend

from rss_to_email.config import EmailConfig, FeedConfig
from rss_to_email.digest_builder import select_new_items
from rss_to_email.feed_reader import fetch_feed
from rss_to_email.html_renderer import render_digest

TEMP_LABEL = "resend-smoke-86ad30f871f0f388"
TEMP_REPO = "Olshansk/rss-to-email"
ARTICLE = "Synthetic RSS-to-email smoke test item"
FIXTURE = (
    '<rss version="2.0"><channel><title>RSS-to-email test</title>'
    f'<item><title>{ARTICLE}</title><guid isPermaLink="false">rss-to-email-smoke-v1</guid>'
    "<link>https://example.com/synthetic-rss-item</link></item></channel></rss>"
).encode()


class FixtureFeed(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path != "/rss":
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/rss+xml")
        self.send_header("Content-Length", str(len(FIXTURE)))
        self.end_headers()
        self.wfile.write(FIXTURE)

    def log_message(self, *args) -> None:
        pass


def render_fixture() -> str:
    """Fetch and render the single known fixture item using the digest pipeline."""
    with ThreadingHTTPServer(("127.0.0.1", 0), FixtureFeed) as server:
        worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        worker.start()
        try:
            items = select_new_items(fetch_feed(FeedConfig(url=f"http://127.0.0.1:{server.server_port}/rss")), set(), 1)
        finally:
            server.shutdown()
            worker.join(timeout=5)
    if len(items) != 1 or items[0].id != "rss-to-email-smoke-v1":
        raise ValueError("Expected the one synthetic RSS item")
    html = render_digest(items, "minimal", generated_at=datetime(2026, 1, 1, tzinfo=UTC))
    if ARTICLE not in html:
        raise ValueError("Rendered digest did not contain the fixture article")
    return html


def temporary_pr_event() -> bool:
    """Independently verify the exact temporary PR event before using a test secret."""
    if (
        os.environ.get("GITHUB_EVENT_NAME") != "pull_request"
        or os.environ.get("GITHUB_REPOSITORY", "").casefold() != TEMP_REPO.casefold()
        or os.environ.get("GITHUB_ACTOR", "").casefold() != "olshansk"
    ):
        return False
    try:
        event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
        pr = event["pull_request"]
        return (
            event["action"] == "labeled"
            and event["sender"]["login"].casefold() == "olshansk"
            and event["number"] == 1
            and event["label"]["name"] == TEMP_LABEL
            and pr["head"]["repo"]["full_name"].casefold() == TEMP_REPO.casefold()
            and pr["base"]["repo"]["full_name"].casefold() == TEMP_REPO.casefold()
            and pr["head"]["ref"] == "feat/fork-setup"
            and pr["base"]["ref"] == "main"
        )
    except (KeyError, TypeError, AttributeError, ValueError, OSError):
        return False


def run(*, send: bool) -> None:
    """Fail closed on sender, recipient and event; never load feeds.yaml or state."""
    recipient = os.environ.get("SMOKE_RECIPIENT", "")
    approved = os.environ.get("RESEND_TEST_RECIPIENT", "")
    if not recipient or recipient != approved or any(c in recipient for c in ",;"):
        raise ValueError("Enter the exact single inbox configured as RESEND_TEST_RECIPIENT")
    try:
        email = EmailConfig(to=recipient, **{"from": "onboarding@resend.dev"})
    except ValueError:
        raise ValueError("RESEND_TEST_RECIPIENT must be a plain email address") from None

    html = render_fixture()
    print("Rendered the one synthetic digest; production settings and state were not used.")
    if not send:
        return

    run_id = os.environ.get("GITHUB_RUN_ID", "")
    repo_id = os.environ.get("GITHUB_REPOSITORY_ID", "")
    labeled_pr = temporary_pr_event()
    if (
        os.environ.get("GITHUB_ACTIONS") != "true"
        or (os.environ.get("GITHUB_EVENT_NAME") != "workflow_dispatch" and not labeled_pr)
        or os.environ.get("GITHUB_RUN_ATTEMPT") != "1"
        or not run_id.isascii()
        or not run_id.isdecimal()
        or not repo_id.isascii()
        or not repo_id.isdecimal()
    ):
        raise ValueError("Real sends require the first attempt of a manually dispatched GitHub Actions run")
    test_key = os.environ.get("RESEND_TEST_API_KEY")
    if not test_key:
        raise ValueError("Configure RESEND_TEST_API_KEY before sending")

    # Reapplying the exact same label has the same provider key and fixture
    # payload within Resend's retention window, even though GitHub assigns a new run ID.
    send_key = f"{repo_id}/pr-1/{TEMP_LABEL}" if labeled_pr else f"{repo_id}/{run_id}"
    resend.api_key = test_key
    try:
        response = resend.Emails.send(
            {
                "from": email.from_email,
                "to": [email.to],
                "subject": "[Smoke test] RSS-to-email (1 synthetic item)",
                "html": html,
            },
            {"idempotency_key": f"rss-to-email-smoke/v1/{send_key}"},
        )
    except Exception:
        raise RuntimeError("Resend did not confirm acceptance; check Resend activity before a fresh dispatch") from None
    if not response.get("id"):
        raise RuntimeError("Resend returned no email ID; check Resend activity before a fresh dispatch")
    print(f"Resend accepted one smoke-test email. Provider ID: {response['id']}. Check the inbox for delivery.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--send", action="store_true", help="Send one real email from the manual workflow")
    run(send=parser.parse_args().send)


if __name__ == "__main__":
    main()
