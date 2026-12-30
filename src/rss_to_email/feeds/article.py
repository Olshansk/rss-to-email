"""Read limited public source text in a short-lived, credential-free worker."""

import ipaddress
import socket
import subprocess
import sys
from urllib.parse import urljoin, urlsplit

import urllib3
from bs4 import BeautifulSoup

MAX_BYTES = 2_000_000
MAX_CHARS = 2300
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
    if mime == "application/pdf":
        text = subprocess.run(
            ["pdftotext", "-l", "3", "-", "-"], input=data, capture_output=True, timeout=3, check=True
        ).stdout.decode(errors="replace")
    elif mime == "text/plain":
        text = data.decode(errors="replace")
    elif mime in {"text/html", "application/xhtml+xml"}:
        soup = BeautifulSoup(data, "html.parser")
        for element in soup.select("script,style,nav,footer,aside,form,template,noscript,iframe,svg,[hidden]"):
            element.decompose()
        if discussion:
            body = soup.select_one(".toptext, .fatitem .commtext")
            text = body.get_text(" ", strip=True) if body else ""
        else:
            body = soup.select_one("article,main,[role=main]") or soup
            text = " ".join(p.get_text(" ", strip=True) for p in body.select("p,blockquote,li"))
    else:
        return ""
    text = " ".join(text.split())
    if any(
        marker in text.lower()
        for marker in (
            "subscribe to continue",
            "verify you are human",
            "enable javascript and cookies",
            "sign in to continue",
        )
    ):
        return ""
    return text[:MAX_CHARS] if len(text) >= 250 else ""


def read_article(url: str) -> str:
    original = urlsplit(url)
    for _ in range(4):
        parts = urlsplit(url)
        discussion = parts.hostname == HN
        if discussion and (original.hostname != HN or original.path != "/item" or parts.path != "/item"):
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
                if response.status != 200 or response.headers.get("Content-Encoding", "identity") != "identity":
                    return ""
                data = response.read(MAX_BYTES + 1, decode_content=False)
                if len(data) > MAX_BYTES:
                    return ""
                mime = response.headers.get("Content-Type", "").split(";")[0].strip().lower()
                return extract(data, mime, discussion)
    return ""


if __name__ == "__main__":
    # Linux runner limits also apply to the optional PDF decoder child process.
    if sys.platform == "linux":
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (384 * 1024**2, 384 * 1024**2))
        resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    print(read_article(sys.stdin.read()))
