"""Personal digest registry. Source(feed) passes selected items through unchanged."""

from . import drew, hacker_news, openai, simon, vitalik

SOURCES = {
    "simon": simon.SOURCE,
    "drew": drew.SOURCE,
    "openai": openai.SOURCE,
    "vitalik": vitalik.SOURCE,
    "hacker-news": hacker_news.SOURCE,
}
