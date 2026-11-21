"""HTML digest rendering."""

from datetime import UTC, datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from rss_to_email.digest_builder import group_items_by_category
from rss_to_email.models import FeedItem

TEMPLATE_DIR = Path("templates")


def render_digest(
    items: list[FeedItem],
    template_name: str,
    template_dir: Path = TEMPLATE_DIR,
    *,
    generated_at: datetime | None = None,
) -> str:
    """Render digest HTML.

    Args:
        items: Digest items.
        template_name: Template name without extension.
        template_dir: Directory containing HTML templates.
        generated_at: Optional fixed rendering time for a deterministic fixture.

    Returns:
        Rendered HTML.
    """
    template_path = template_dir / f"{template_name}.html"
    if not template_path.exists():
        msg = f"Template not found: {template_path}"
        raise FileNotFoundError(msg)

    env = Environment(
        loader=FileSystemLoader(template_dir),
        autoescape=select_autoescape(["html", "xml"]),
    )
    template = env.get_template(f"{template_name}.html")
    feed_titles = sorted({item.feed_title for item in items})
    return template.render(
        generated_at=generated_at or datetime.now(UTC),
        feeds=feed_titles,
        items=items,
        items_by_category=group_items_by_category(items),
    )
