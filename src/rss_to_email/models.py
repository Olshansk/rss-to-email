"""Shared data models."""

from datetime import UTC, datetime

from pydantic import BaseModel, HttpUrl


class FeedItem(BaseModel):
    id: str
    title: str
    url: HttpUrl
    summary: str = ""
    article_summary: str | None = None
    summary_is_html: bool = False
    published: datetime
    feed_title: str
    feed_url: HttpUrl
    category: str = "general"

    @property
    def published_display(self) -> str:
        return self.published.astimezone(UTC).strftime("%Y-%m-%d")

    @property
    def published_time_display(self) -> str:
        return self.published.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")
