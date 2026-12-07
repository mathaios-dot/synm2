"""HTML -> text, link and feed helpers. Feed discovery follows the approach of Compendium's feed_finder
(alternate links first, then common suffixes, then the WordPress REST API), re-written here so this
repository does not depend on Compendium."""
from __future__ import annotations

import hashlib
import re
from urllib.parse import urljoin, urlsplit, urlunsplit

import warnings

from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

FEED_SUFFIXES = ["/feed/", "/feed", "/rss", "/rss.xml", "/atom.xml", "/feed.xml", "/index.xml", "/?feed=rss2"]
FEED_TYPES = ("application/rss+xml", "application/atom+xml", "application/rdf+xml", "application/feed+json")
DROP_TAGS = ["script", "style", "noscript", "svg", "iframe", "form", "nav", "header", "footer", "aside"]


def soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "html.parser")


def visible_text(html: str) -> str:
    """Main readable text of a page, whitespace-normalised. Prefers <main>/<article> when present."""
    s = soup(html)
    for t in s(DROP_TAGS):
        t.decompose()
    root = s.find("main") or s.find("article") or s.body or s
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in root.get_text("\n").splitlines()]
    return "\n".join(ln for ln in lines if ln)


def title_of(html: str) -> str:
    s = soup(html)
    h1 = s.find("h1")
    if h1 and h1.get_text(strip=True):
        return h1.get_text(" ", strip=True)[:300]
    return (s.title.get_text(" ", strip=True) if s.title else "")[:300]


def content_hash(text: str) -> str:
    """Hash of the page text with digits-only noise (counters, timestamps) kept: a changed date IS a change."""
    norm = re.sub(r"\s+", " ", text).strip().lower()
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:20]


def canonical_url(url: str) -> str:
    """For de-duplication: lower-case host, no fragment, no tracking parameters, no trailing slash."""
    p = urlsplit(url.strip())
    q = "&".join(kv for kv in p.query.split("&") if kv and not kv.lower().startswith(("utm_", "fbclid", "gclid", "mc_")))
    path = p.path.rstrip("/") or "/"
    host = p.netloc.lower().removeprefix("www.")
    return urlunsplit((p.scheme.lower() or "https", host, path, q, ""))


def links(html: str, base: str, same_site: bool = True) -> list[tuple[str, str]]:
    """(absolute url, anchor text) for every link on the page, de-duplicated, in page order."""
    s = soup(html)
    for t in s(["nav", "header", "footer"]):
        t.decompose()
    host = urlsplit(base).netloc.lower().removeprefix("www.")
    seen, out = set(), []
    for a in s.find_all("a", href=True):
        href = a["href"].strip()
        if href.startswith(("mailto:", "tel:", "javascript:", "#")):
            continue
        try:
            u = urljoin(base, href).split("#")[0]
        except ValueError:          # malformed href (e.g. "http://[field_x]"): skip it
            continue
        if same_site and urlsplit(u).netloc.lower().removeprefix("www.") != host:
            continue
        if u in seen:
            continue
        seen.add(u)
        out.append((u, a.get_text(" ", strip=True)[:200]))
    return out


def alternate_feeds(html: str, base: str) -> list[str]:
    s = soup(html)
    out = []
    for link in s.find_all("link", href=True):
        rel = " ".join(link.get("rel") or []).lower()
        if "alternate" in rel and (link.get("type") or "").lower() in FEED_TYPES:
            href = urljoin(base, link["href"])
            if "/comments/feed" not in href:
                out.append(href)
    return out


def is_wordpress(html: str) -> bool:
    return "wp-content/" in html or "wp-json" in html


def looks_like_feed(body: bytes) -> bool:
    head = body[:2000].lstrip().lower()
    return head.startswith(b"<?xml") and (b"<rss" in body[:3000].lower() or b"<feed" in body[:3000].lower() or b"<rdf" in body[:3000].lower())
