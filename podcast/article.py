"""Get the text of an article from a link, or pass plain text through."""
from __future__ import annotations

import ipaddress
import re
import socket
from urllib.parse import urlparse

import requests
import trafilatura

MAX_CHARS = 12000  # keep the prompt small enough for free LLM services
_URL_RE = re.compile(r"^https?://\S+$", re.IGNORECASE)


class ArticleError(Exception):
    """The article could not be read."""


def looks_like_url(text: str) -> bool:
    return bool(_URL_RE.match(text.strip()))


def _check_public_host(url: str) -> None:
    """Refuse local or private addresses, so the app cannot be used to probe a network."""
    host = urlparse(url).hostname
    if not host:
        raise ArticleError("The link has no host name.")
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise ArticleError(f"Cannot find the site '{host}'.") from exc
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise ArticleError("Only public web pages are allowed.")


def fetch_article(url: str) -> str:
    """Download a web page and return its main text."""
    url = url.strip()
    _check_public_host(url)
    try:
        response = requests.get(
            url,
            timeout=15,
            headers={"User-Agent": "Mozilla/5.0 (podcast-duo course project)"},
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        raise ArticleError(f"Could not open the link: {exc}") from exc

    text = trafilatura.extract(response.text, include_comments=False, include_tables=False)
    if not text or len(text.strip()) < 100:
        raise ArticleError("Could not find an article on that page. Paste the text instead.")
    return text.strip()


def get_source_text(source: str) -> tuple[str, bool]:
    """Return (text, was_link). A single link is downloaded; anything else is used as it is."""
    source = (source or "").strip()
    if not source:
        raise ArticleError("Please paste an article, a link, or a topic first.")
    if looks_like_url(source):
        return fetch_article(source)[:MAX_CHARS], True
    return source[:MAX_CHARS], False
