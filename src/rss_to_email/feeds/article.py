"""Read limited public source text in a short-lived, credential-free worker."""

import io
import ipaddress
import json
import re
import socket
import sys
from urllib.parse import urljoin, urlsplit

import nh3
import urllib3

MAX_BYTES = 2_000_000
MAX_CHARS = 10000
HN = "news.ycombinator.com"


def public_pool(url: str):
    parts = urlsplit(url)
    host = parts.hostname
    port = {"http": 80, "https": 443}.get(parts.scheme)
    if not host or not port or parts.username is not None or parts.port not in (None, port):
        raise ValueError("Unsupported destination")
    if not host.isascii() or any(c in host for c in "%\\ \t\r\n"):
        raise ValueError("Invalid hostname")
    # Pin the connection to a vetted IPv4 address, retaining Host, SNI and TLS verification.
    addresses = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)
    ip = ipaddress.IPv4Address(addresses[0][4][0])
    if str(ip) == "168.63.129.16" or not ip.is_global or ip.is_multicast or ip in ipaddress.ip_network("192.0.0.0/24"):
        raise ValueError("Non-public address")
    if parts.scheme == "https":
        return urllib3.HTTPSConnectionPool(str(ip), server_hostname=host, assert_hostname=host)
    return urllib3.HTTPConnectionPool(str(ip))


def extract(data: bytes, mime: str, discussion: bool = False) -> str:
    """Convert only the declared public document type. No URL handlers, OCR or plugins."""
    from markitdown import MarkItDown, StreamInfo
    from markitdown.converters import HtmlConverter, PdfConverter, PlainTextConverter

    if discussion:
        post = json.loads(data)
        if not post or post.get("type") != "story" or post.get("dead") or post.get("deleted"):
            return ""
        data = (post.get("text") or "").encode()
        mime = "text/html"
    if mime in {"text/html", "application/xhtml+xml"}:
        # Remove active content, navigation and URL attributes before conversion.
        clean = nh3.clean(
            data.decode(errors="replace"),
            tags={"p", "article", "main", "h1", "h2", "h3", "h4", "br", "li", "ul", "ol", "pre", "code", "blockquote"},
            clean_content_tags={
                "script",
                "style",
                "nav",
                "footer",
                "aside",
                "form",
                "template",
                "noscript",
                "iframe",
                "svg",
                "button",
            },
        )
        data = clean.encode()
        converter, extension = HtmlConverter(), ".html"
    elif mime == "application/pdf" and data.startswith(b"%PDF-"):
        converter, extension = PdfConverter(), ".pdf"
    elif mime == "text/plain":
        converter, extension = PlainTextConverter(), ".txt"
    else:
        return ""
    engine = MarkItDown(enable_builtins=False, enable_plugins=False)
    engine.register_converter(converter)
    document = engine.convert_stream(
        io.BytesIO(data), stream_info=StreamInfo(mimetype=mime, extension=extension, charset="utf-8")
    )
    markdown = document.text_content
    if extension == ".html":
        # Trim only explicit section boundaries in the converted Markdown.
        if "## Repository navigation" in markdown:
            _, separator, readme = markdown.partition("\n## Repository files navigation\n")
            if separator:
                markdown = readme
        markdown = re.split(r"(?im)^#{1,6} (?:Comments|Leave a Reply|\d+ thoughts on)\b", markdown, maxsplit=1)[0]
    text = " ".join(markdown.split())
    if any(
        marker in text.lower()
        for marker in (
            "subscribe to continue",
            "verify you are human",
            "enable javascript and cookies",
            "sign in to continue",
            "just a moment...",
            "access denied",
            "checking your browser",
        )
    ):
        return ""
    excerpt = text[:MAX_CHARS]
    # MarkItDown converts whole pages. Abstain when obvious site chrome or replies survive.
    if re.search(r"## Navigation Menu|#+ (?:Comments|Leave a Reply|\d+ thoughts on)\b", excerpt, re.I):
        return ""
    return excerpt if len(excerpt) >= 250 else ""


class SourceError(Exception):
    """Fixed worker exit code. Do not propagate exception text or URLs."""


def read_article(url: str) -> str:
    """Convert a public URL to a bounded excerpt, fetching only the submitted HN story for self posts."""
    original = urlsplit(url)
    discussion = original.hostname == HN
    if discussion:
        match = re.fullmatch(r"id=([0-9]+)", original.query)
        if original.path != "/item" or not match:
            return ""
        url = f"https://hacker-news.firebaseio.com/v0/item/{match[1]}.json"
    for _ in range(4):
        parts = urlsplit(url)
        if parts.hostname == HN or (discussion and parts.hostname != "hacker-news.firebaseio.com"):
            return ""
        with public_pool(url) as pool:
            response = pool.urlopen(
                "GET",
                (parts.path or "/") + ("?" + parts.query if parts.query else ""),
                headers={
                    "Host": parts.hostname,
                    "User-Agent": "rss-to-email/0.1 (+https://github.com/Olshansk/rss-to-email)",
                    "Accept-Encoding": "identity",
                },
                redirect=False,
                retries=False,
                timeout=4,
                preload_content=False,
            )
            with response:
                if response.get_redirect_location():
                    url = urljoin(url, response.headers["Location"])
                    continue
                if response.status != 200:
                    raise SourceError(20)
                if response.headers.get("Content-Encoding", "identity") != "identity":
                    raise SourceError(22)
                data = response.read(MAX_BYTES + 1, decode_content=False)
                if len(data) > MAX_BYTES:
                    raise SourceError(21)
                mime = response.headers.get("Content-Type", "").split(";")[0].strip().lower()
                try:
                    return extract(data, mime, discussion)
                except Exception as error:
                    raise SourceError(23) from error
    raise SourceError(24)


if __name__ == "__main__":
    # Limit conversion resources in the disposable Linux worker.
    if sys.platform == "linux":
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
        resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    try:
        print(read_article(sys.stdin.read()))
    except SourceError as error:
        sys.exit(error.args[0])
