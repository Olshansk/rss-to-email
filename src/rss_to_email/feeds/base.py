"""Shared personal feed contract."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from rss_to_email.config import FeedConfig
from rss_to_email.models import FeedItem

# Generated feeds include years of archives and midnight UTC posts.
DAILY_START = datetime(2026, 12, 13, tzinfo=UTC)


def pass_through(items: list[FeedItem]) -> list[FeedItem]:
    return items


@dataclass(frozen=True)
class Source:
    feed: FeedConfig
    eligible: Callable[[FeedItem, datetime], bool] = lambda item, start: True
    transform: Callable[[list[FeedItem]], list[FeedItem]] = pass_through
    simon_images: bool = False
