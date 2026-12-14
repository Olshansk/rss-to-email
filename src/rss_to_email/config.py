"""Configuration loading and validation."""

import re
from enum import StrEnum
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, HttpUrl, PositiveInt, field_validator


class Frequency(StrEnum):
    HOURLY = "hourly"
    DAILY = "daily"
    WEEKLY = "weekly"


class DigestMode(StrEnum):
    DIGEST = "digest"
    PER_ENTRY = "per_entry"


class FeedConfig(BaseModel):
    url: HttpUrl
    category: str = "general"


class EmailConfig(BaseModel):
    to: str
    from_email: str = Field(alias="from")
    subject: str = "RSS Digest"

    @field_validator("to", "from_email")
    @classmethod
    def valid_address(cls, value: str) -> str:
        if not re.fullmatch(r"[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+", value):
            raise ValueError("use a plain email address")
        return value


class ScheduleConfig(BaseModel):
    frequency: Frequency = Frequency.DAILY
    hour_utc: int = Field(default=14, ge=0, le=23)

    @property
    def cron(self) -> str:
        return {
            Frequency.HOURLY: "0 * * * *",
            Frequency.DAILY: f"0 {self.hour_utc} * * *",
            Frequency.WEEKLY: f"0 {self.hour_utc} * * 1",
        }[self.frequency]


class UsageSchedule(BaseModel, extra="forbid"):
    frequency: Literal["weekly", "daily", "monthly"] = "weekly"
    weekday: int = Field(default=1, ge=0, le=6)
    hour_pacific: int = Field(default=9, ge=0, le=23)

    @property
    def cron(self) -> str:
        days = {"daily": "* * *", "weekly": f"* * {self.weekday}", "monthly": "1 * *"}
        return f"0 {self.hour_pacific} {days[self.frequency]}"


class DigestConfig(BaseModel):
    mode: DigestMode = DigestMode.DIGEST
    max_items: PositiveInt = 30
    template: str = "minimal"
    show_legend: bool = True
    show_publish_time: bool = False
    card_gap_px: int = Field(default=20, ge=0, le=64)

    @field_validator("template")
    @classmethod
    def template_name_must_be_plain(cls, value: str) -> str:
        if "/" in value or "\\" in value or value in {"", ".", ".."}:
            msg = "template must be a plain template name like 'minimal'"
            raise ValueError(msg)
        return value


class AppConfig(BaseModel):
    delivery_enabled: bool = False
    feeds: list[FeedConfig]
    email: EmailConfig
    schedule: ScheduleConfig = ScheduleConfig()
    usage_report: UsageSchedule = UsageSchedule()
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
