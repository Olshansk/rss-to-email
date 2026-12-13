"""HTML digest rendering."""

from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

import nh3
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

from rss_to_email.config import DigestConfig
from rss_to_email.digest_builder import email_heading, group_items_by_category
from rss_to_email.models import FeedItem

TEMPLATE_DIR = Path("templates")
_SUMMARY_OPTIONS = {
    "tags": {
        "a",
        "b",
        "blockquote",
        "br",
        "code",
        "del",
        "div",
        "em",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "hr",
        "i",
        "li",
        "ol",
        "p",
        "pre",
        "s",
        "strong",
        "sub",
        "sup",
        "ul",
    },
    "attributes": {"a": {"href", "title"}},
    "clean_content_tags": {"script", "style", "iframe", "object", "svg", "math", "template"},
    "url_schemes": {"http", "https"},
    "url_relative": "deny",
}


SUMMARY_CLEANER = nh3.Cleaner(**_SUMMARY_OPTIONS)


def _simon_image_attribute(tag: str, attr: str, value: str) -> str | None:
    if tag != "img" or attr != "src":
        return value
    try:
        url = urlsplit(value)
    except ValueError:
        return None
    if url.scheme != "https" or url.query or url.fragment:
        return None
    publisher_asset = url.netloc == "static.simonwillison.net" and url.path.startswith("/static/")
    docs_image = url.netloc == "docs.datasette.io" and url.path.startswith("/en/latest/_images/")
    datasette_screenshot = (
        url.netloc == "raw.githubusercontent.com" and url.path.startswith("/datasette/") and "/screenshots/" in url.path
    )
    if (publisher_asset or docs_image or datasette_screenshot) and url.path.lower().endswith(
        (".jpg", ".jpeg", ".png", ".gif", ".webp")
    ):
        return value
    return None


SIMON_SUMMARY_CLEANER = nh3.Cleaner(
    **{
        **_SUMMARY_OPTIONS,
        "tags": _SUMMARY_OPTIONS["tags"] | {"img", "figure", "figcaption"},
        "attributes": {**_SUMMARY_OPTIONS["attributes"], "img": {"src", "alt", "title"}},
        "attribute_filter": _simon_image_attribute,
    }
)


def render_feed_summary(summary: str, is_html: bool, *, simon_images: bool = False) -> str:
    """Keep plain text escaped; trust only the sanitizer's HTML output."""
    if not is_html:
        return summary
    cleaner = SIMON_SUMMARY_CLEANER if simon_images else SUMMARY_CLEANER
    return Markup(cleaner.clean(summary))


def render_digest(
    items: list[FeedItem],
    template_name: str,
    template_dir: Path = TEMPLATE_DIR,
    *,
    generated_at: datetime | None = None,
    heading: str | None = None,
    simon_images: bool = False,
    digest_config: DigestConfig | None = None,
) -> str:
    """Render digest HTML.

    Args:
        items: Digest items.
        template_name: Template name without extension.
        template_dir: Directory containing HTML templates.
        generated_at: Optional fixed rendering time for a deterministic fixture.
        heading: Optional subject to display as the email heading.
        simon_images: Allow known image hosts for the opt-in Simon trial.
        digest_config: Optional settings for presentation of the default template.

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
    env.filters["feed_summary"] = lambda summary, is_html: render_feed_summary(
        summary, is_html, simon_images=simon_images
    )
    template = env.get_template(f"{template_name}.html")
    feed_titles = sorted({item.feed_title for item in items})
    categorized = group_items_by_category(items)
    return template.render(
        generated_at=generated_at or datetime.now(UTC),
        feeds=feed_titles,
        heading=heading or email_heading(items),
        items=items,
        presentation=digest_config if digest_config is not None else DigestConfig(),
        items_by_category=categorized,
        ordered_posts=[(category, item) for category, posts in categorized.items() for item in posts],
    )
