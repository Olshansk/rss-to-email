from rss_to_email.config import FeedConfig

from .base import Source

SIMON_FEED = "https://simonwillison.net/atom/everything/"
SOURCE = Source(
    FeedConfig(url=SIMON_FEED, category="Simon Willison"),
    eligible=lambda item, start: item.published > start,
    simon_images=True,
)
