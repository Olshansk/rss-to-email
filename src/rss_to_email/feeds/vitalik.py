from rss_to_email.config import FeedConfig

from .base import DAILY_START, Source

VITALIK_FEED = "https://raw.githubusercontent.com/Olshansk/rss-feeds/main/feeds/feed_vitalik.xml"
SOURCE = Source(
    FeedConfig(url=VITALIK_FEED, category="Vitalik Buterin"), eligible=lambda item, start: item.published >= DAILY_START
)
