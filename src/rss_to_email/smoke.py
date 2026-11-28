"""Render or send one bounded test digest without touching production state."""

import argparse
import os
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import resend

from rss_to_email.config import EmailConfig, FeedConfig
from rss_to_email.digest_builder import select_new_items
from rss_to_email.feed_reader import fetch_feed
from rss_to_email.html_renderer import render_digest

SIMON_FEED = "https://simonwillison.net/atom/everything/"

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


def render_simon() -> tuple[str, int]:
    """Fetch the official feed and render at most five posts for the owner test."""
    feed = FeedConfig(url=SIMON_FEED, category="Simon Willison")
    items = select_new_items(fetch_feed(feed), set(), 5)
    if not items:
        raise ValueError("Simon Willison's feed had no items; nothing to send")
    return render_digest(items, "minimal"), len(items)


def run(*, send: bool, source: str = "synthetic") -> None:
    """Fail closed on sender, recipient and event; never load feeds.yaml or state."""
    recipient = os.environ.get("SMOKE_RECIPIENT", "")
    approved = os.environ.get("RESEND_TEST_RECIPIENT", "")
    if not recipient or recipient != approved or any(c in recipient for c in ",;"):
        raise ValueError("Enter the exact single inbox configured as RESEND_TEST_RECIPIENT")
    try:
        email = EmailConfig(to=recipient, **{"from": "onboarding@resend.dev"})
    except ValueError:
        raise ValueError("RESEND_TEST_RECIPIENT must be a plain email address") from None

    if source == "synthetic":
        html = render_fixture()
        subject = "[Smoke test] RSS-to-email (1 synthetic item)"
    elif source == "simon":
        html, count = render_simon()
        subject = f"[Test digest] Simon Willison ({count} items)"
    else:
        raise ValueError("Select synthetic or simon")
    print("Rendered one test digest; production settings and state were not used.")
    if not send:
        return

    run_id = os.environ.get("GITHUB_RUN_ID", "")
    repo_id = os.environ.get("GITHUB_REPOSITORY_ID", "")
    if (
        os.environ.get("GITHUB_ACTIONS") != "true"
        or os.environ.get("GITHUB_EVENT_NAME") != "workflow_dispatch"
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

    resend.api_key = test_key
    try:
        response = resend.Emails.send(
            {
                "from": email.from_email,
                "to": [email.to],
                "subject": subject,
                "html": html,
            },
            {"idempotency_key": f"rss-to-email-smoke/v1/{repo_id}/{run_id}"},
        )
    except Exception:
        raise RuntimeError("Resend did not confirm acceptance; check Resend activity before a fresh dispatch") from None
    if not response.get("id"):
        raise RuntimeError("Resend returned no email ID; check Resend activity before a fresh dispatch")
    print(f"Resend accepted one smoke-test email. Provider ID: {response['id']}. Check the inbox for delivery.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--send", action="store_true", help="Send one real email from the manual workflow")
    parser.add_argument("--source", choices=["synthetic", "simon"], default="synthetic")
    args = parser.parse_args()
    run(send=args.send, source=args.source)


if __name__ == "__main__":
    main()
