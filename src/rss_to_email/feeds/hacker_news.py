from rss_to_email.config import FeedConfig

from .base import Source

HACKER_NEWS_FEED = "https://news.ycombinator.com/rss"
SOURCE = Source(FeedConfig(url=HACKER_NEWS_FEED, category="Hacker News"))
