"""Resumable, local-only onboarding and schedule synchronization."""

import argparse
import re
from pathlib import Path

import yaml

from rss_to_email.config import AppConfig, FeedConfig, load_config


def sync_schedule(config: AppConfig, workflow: Path, *, check: bool = False) -> None:
    """Replace the single managed cron without reserializing GitHub's YAML."""
    sync_cron(config.schedule.cron, workflow, check=check)


def sync_cron(cron: str, workflow: Path, *, check: bool) -> None:
    """Check or update one managed schedule while retaining its timezone."""
    original = workflow.read_text()
    updated, count = re.subn(r'(?m)^(    - cron: )"[^"\n]+"$', rf'\g<1>"{cron}"', original)
    if count != 1:
        raise ValueError("Expected exactly one managed cron in workflow")
    if check and updated != original:
        raise ValueError("Schedule differs from feeds.yaml; run make sync-schedule")
    if not check and updated != original:
        workflow.write_text(updated)


def configure(path: Path, example: Path) -> AppConfig:
    """Collect missing setup values while preserving existing settings.

    How:
    1. Load existing configuration or the example.
    2. Prompt with current values as defaults.
    3. Validate before writing; retain the explicit delivery opt-in.
    """
    exists = path.exists()
    original = (path if exists else example).read_text()
    data = yaml.safe_load(original)
    email = data["email"]
    for field, label in (("to", "Recipient"), ("from", "Resend sender")):
        current = email[field]
        email[field] = input(f"{label} [{current}]: ").strip() or current
    current_feeds = ", ".join(feed["url"] for feed in data["feeds"])
    urls = input(f"RSS/Atom URLs, comma-separated [{current_feeds}]: ").strip()
    if urls:
        existing = {str(FeedConfig.model_validate(feed).url): feed for feed in data["feeds"]}
        data["feeds"] = [
            existing.get(str(FeedConfig(url=url).url), {"url": url, "category": "general"})
            for url in (part.strip() for part in urls.split(","))
            if url
        ]
    config = AppConfig.model_validate(data)
    # A blank resume should also preserve comments and exact formatting.
    if not exists or data != yaml.safe_load(original):
        path.write_text(yaml.safe_dump(data, sort_keys=False))
    return config


def main() -> None:
    """Configure locally or synchronize the workflow; never access credentials."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("feeds.yaml"))
    parser.add_argument("--example", type=Path, default=Path("feeds.example.yaml"))
    parser.add_argument("--workflow", type=Path, default=Path(".github/workflows/digest.yml"))
    parser.add_argument("--usage-workflow", type=Path, default=Path(".github/workflows/resend-usage.yml"))
    parser.add_argument("--sync-only", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    config = load_config(args.config) if args.sync_only or args.check else configure(args.config, args.example)
    sync_schedule(config, args.workflow, check=args.check)
    sync_cron(config.usage_report.cron, args.usage_workflow, check=args.check)
    print(f"Usage report: {config.usage_report.cron} (Pacific).")
    print(f"Schedule: {config.schedule.cron} (UTC). Delivery enabled: {config.delivery_enabled}.")
    print("Review the diff and README activation steps. No credentials changed; no email sent.")


if __name__ == "__main__":
    main()
