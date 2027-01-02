from datetime import UTC, datetime

from rss_to_email.config import FeedConfig

from .base import Source

DREW_FEED = "https://www.dbreunig.com/feed.xml"
# "The Year Coding Became Content" was the last post delivered by Blogtrottr
# before migration. Skip it and all older posts rather than replay the archive.
DREW_CUTOVER = datetime(2027, 1, 1, 20, 9, tzinfo=UTC)
SOURCE = Source(
    FeedConfig(url=DREW_FEED, category="Drew Breunig"),
    eligible=lambda item, start: item.published > DREW_CUTOVER,
)
