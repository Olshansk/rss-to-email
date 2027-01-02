"""No-send replay of a saved public HN preview. No delivery or history access."""

import argparse
import logging
import os
import re
from datetime import UTC, datetime
from html import unescape
from pathlib import Path

from rss_to_email.feeds.hacker_news import HACKER_NEWS_FEED, MAX_REQUESTS, enrich
from rss_to_email.html_renderer import render_digest
from rss_to_email.models import FeedItem


def stories(html: str) -> list[FeedItem]:
    cards = html.split("data-post-card")[1:]
    if len(cards) != MAX_REQUESTS:
        raise ValueError("Expected a complete 30-card HN preview")
    items = []
    for card in cards:
        link = re.search(r'data-post-title[^>]*>\s*<a href="([^"]+)"[^>]*>(.*?)</a>', card, re.S)
        comments = re.search(r'href="(https://news.ycombinator.com/item\?id=[0-9]+)"[^>]*>Comments</a>', card)
        if not link or not comments:
            raise ValueError("Missing story or comments link")
        items.append(
            FeedItem(
                id=comments[1],
                url=unescape(link[1]),
                title=unescape(link[2].strip()),
                published=datetime.now(UTC),
                feed_url=HACKER_NEWS_FEED,
                feed_title="Hacker News",
                summary=f'<a href="{comments[1]}">Comments</a>',
                summary_is_html=True,
            )
        )
    if len({item.id for item in items}) != MAX_REQUESTS:
        raise ValueError("Duplicate HN story")
    return items


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--live", action="store_true", help="Allow paid inference for the first story")
    parser.add_argument("--full", action="store_true", help="Replay all 30 instead of the first story")
    args = parser.parse_args()
    if args.archive.resolve() == Path("preview.html").resolve():
        parser.error("Save the original under a different filename first")
    items = stories(args.archive.read_text(encoding="utf-8"))
    if args.live and not os.environ.get("OPENROUTER_API_KEY"):
        parser.error("Missing OpenRouter key")
    os.environ["HN_SUMMARIES"] = "openrouter" if args.live else "sources"
    results = enrich(items if args.full else items[:1])
    Path("preview.html").write_text(render_digest(results, "minimal", heading="HN benchmark"), encoding="utf-8")
    if args.live and not any(item.article_summary for item in results):
        raise SystemExit("No accepted summaries. Inspect the diagnostic records before proceeding.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()
