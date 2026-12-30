"""Personal digest registry. Copy hacker_news.py for a pass-through feed."""

from . import hacker_news, openai, simon, vitalik

SOURCES = {
    "simon": simon.SOURCE,
    "openai": openai.SOURCE,
    "vitalik": vitalik.SOURCE,
    "hacker-news": hacker_news.SOURCE,
}
