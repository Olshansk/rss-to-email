from rss_to_email.config import FeedConfig

from .base import DAILY_START, Source

OPENAI_FEED = "https://raw.githubusercontent.com/Olshansk/rss-feeds/main/feeds/feed_openai_main.xml"
SOURCE = Source(
    FeedConfig(url=OPENAI_FEED, category="OpenAI"), eligible=lambda item, start: item.published >= DAILY_START
)
