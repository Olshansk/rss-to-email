from pathlib import Path

import pytest
from pydantic import ValidationError

from rss_to_email.config import AppConfig, DigestMode, Frequency, load_config


def test_load_config_validates_expected_shape(tmp_path: Path) -> None:
    config_path = tmp_path / "feeds.yaml"
    config_path.write_text(
        """
feeds:
  - url: https://example.com/rss.xml
    category: essays
email:
  to: me@example.com
  from: rss@example.com
schedule:
  frequency: daily
digest:
  mode: digest
  max_items: 5
  template: minimal
""",
    )

    config = load_config(config_path)

    assert str(config.feeds[0].url) == "https://example.com/rss.xml"
    assert config.feeds[0].category == "essays"
    assert config.email.to == "me@example.com"
    assert config.email.from_email == "rss@example.com"
    assert config.schedule.frequency == Frequency.DAILY
    assert config.digest.mode == DigestMode.DIGEST


def test_config_requires_at_least_one_feed() -> None:
    with pytest.raises(ValidationError, match="at least one feed"):
        AppConfig.model_validate(
            {
                "feeds": [],
                "email": {"to": "me@example.com", "from": "rss@example.com"},
            }
        )


def test_template_cannot_escape_template_directory() -> None:
    with pytest.raises(ValidationError, match="plain template name"):
        AppConfig.model_validate(
            {
                "feeds": [{"url": "https://example.com/rss.xml"}],
                "email": {"to": "me@example.com", "from": "rss@example.com"},
                "digest": {"template": "../secret"},
            }
        )
