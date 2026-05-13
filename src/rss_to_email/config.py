"""Configuration loading and validation."""

from enum import StrEnum
from pathlib import Path

import yaml
from pydantic import BaseModel, Field, HttpUrl, PositiveInt, field_validator


class Frequency(StrEnum):
    HOURLY = "hourly"
    DAILY = "daily"
    WEEKLY = "weekly"


class DigestMode(StrEnum):
    DIGEST = "digest"


class FeedConfig(BaseModel):
    url: HttpUrl
    category: str = "general"


class EmailConfig(BaseModel):
    to: str
    from_email: str = Field(alias="from")
    subject: str = "RSS Digest"


class ScheduleConfig(BaseModel):
    frequency: Frequency = Frequency.DAILY


class DigestConfig(BaseModel):
    mode: DigestMode = DigestMode.DIGEST
    max_items: PositiveInt = 30
    template: str = "minimal"

    @field_validator("template")
    @classmethod
    def template_name_must_be_plain(cls, value: str) -> str:
        if "/" in value or "\\" in value or value in {"", ".", ".."}:
            msg = "template must be a plain template name like 'minimal'"
            raise ValueError(msg)
        return value


class AppConfig(BaseModel):
    feeds: list[FeedConfig]
    email: EmailConfig
    schedule: ScheduleConfig = ScheduleConfig()
    digest: DigestConfig = DigestConfig()

    @field_validator("feeds")
    @classmethod
    def must_have_at_least_one_feed(cls, value: list[FeedConfig]) -> list[FeedConfig]:
        if not value:
            msg = "at least one feed is required"
            raise ValueError(msg)
        return value


def load_config(path: Path = Path("feeds.yaml")) -> AppConfig:
    """Load the YAML config file.

    Args:
        path: Config file path.

    Returns:
        Validated app config.
    """
    with path.open() as f:
        data = yaml.safe_load(f) or {}
    return AppConfig.model_validate(data)
