"""Polite HTTP fetching: robots.txt, a per-host delay, an honest user-agent and an on-disk cache.

Never bypasses blocking, logins or CAPTCHAs: a failure is recorded with its reason and the caller moves on.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import threading
import time
import urllib.error
import urllib.request
import urllib.robotparser
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from . import ROOT

CACHE_DIR = ROOT / "cache" / "pages"
_HOST_LOCKS: dict = {}
_LOCKS_GUARD = threading.Lock()


@dataclass
class Page:
    url: str
    final_url: str = ""
    status: int = 0
    content_type: str = ""
    body: bytes = b""
    failure: str = ""        # "" | timeout | 403/blocked | 404 | robots-disallowed | login-required | CAPTCHA | JS-only | other
    detail: str = ""
    from_cache: bool = False

    @property
    def ok(self) -> bool:
        return not self.failure and 200 <= self.status < 300

    @property
    def text(self) -> str:
        enc = "utf-8"
        if "charset=" in self.content_type:
            enc = self.content_type.split("charset=")[-1].split(";")[0].strip() or "utf-8"
        try:
            return self.body.decode(enc, errors="replace")
        except LookupError:
            return self.body.decode("utf-8", errors="replace")


@dataclass
class Fetcher:
    user_agent: str
    delay: float = 4.0
    timeout: float = 30.0
    respect_robots: bool = True
    cache_hours: float = 20.0          # re-use a page fetched within this window (re-runs on the same day)
    _last: dict = field(default_factory=dict)
    _robots: dict = field(default_factory=dict)

    @classmethod
    def from_config(cls, cfg: dict) -> "Fetcher":
        c = cfg["crawler"]
        return cls(c["user_agent"], c.get("delay_seconds", 4), c.get("timeout_seconds", 30), c.get("respect_robots", True))

    # -- robots ---------------------------------------------------------------------------------
    def allowed(self, url: str) -> bool:
        if not self.respect_robots:
            return True
        parts = urlsplit(url)
        base = f"{parts.scheme}://{parts.netloc}"
        rp = self._robots.get(base)
        if rp is None:
            rp = urllib.robotparser.RobotFileParser()
            raw = self._raw(base + "/robots.txt", use_robots=False)
            if raw.status == 200 and "text/plain" in (raw.content_type or "text/plain"):
                rp.parse(raw.text.splitlines())
            else:
                # No readable robots.txt (RFC 9309: any 4xx = no restrictions). A 403 here usually means a
                # bot wall; the page fetch then reports that as "403/blocked", which is the honest reason.
                rp.parse([])
            self._robots[base] = rp
        return rp.can_fetch(self.user_agent, url)

    # -- fetching -------------------------------------------------------------------------------
    def _wait(self, host: str) -> None:
        """Hold each host to one request per `delay` seconds, also when threads share the fetcher."""
        with _LOCKS_GUARD:
            lock = _HOST_LOCKS.setdefault(host, threading.Lock())
        with lock:
            last = self._last.get(host)
            if last is not None:
                gap = time.monotonic() - last
                if gap < self.delay:
                    time.sleep(self.delay - gap)
            self._last[host] = time.monotonic()

    def _raw(self, url: str, use_robots: bool = True) -> Page:
        host = urlsplit(url).netloc
        self._wait(host)
        req = urllib.request.Request(url, headers={
            "User-Agent": self.user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/rss+xml,*/*;q=0.8",
            "Accept-Encoding": "gzip",
        })
        page = Page(url=url)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                body = r.read(6_000_000)
                if r.headers.get("Content-Encoding") == "gzip":
                    body = gzip.decompress(body)
                page.status, page.final_url, page.body = r.status, r.geturl(), body
                page.content_type = r.headers.get("Content-Type", "")
        except urllib.error.HTTPError as e:
            page.status, page.final_url = e.code, url
            page.failure = {403: "403/blocked", 401: "login-required", 404: "404", 410: "404", 429: "403/blocked"}.get(e.code, "other")
            page.detail = f"HTTP {e.code}"
            try:
                page.body = e.read(200_000)
                if b"captcha" in page.body.lower() or b"cf-chl" in page.body.lower():
                    page.failure = "CAPTCHA"
            except Exception:
                pass
        except TimeoutError:
            page.failure, page.detail = "timeout", f"no answer in {self.timeout:.0f}s"
        except urllib.error.URLError as e:
            page.failure = "timeout" if "timed out" in str(e.reason) else "other"
            page.detail = str(e.reason)[:200]
        except Exception as e:                    # noqa: BLE001 - any network oddity is a recorded failure
            page.failure, page.detail = "other", f"{type(e).__name__}: {e}"[:200]
        return page

    def get(self, url: str, use_cache: bool = True) -> Page:
        key = hashlib.sha256(url.encode()).hexdigest()[:24]
        meta_p, body_p = CACHE_DIR / f"{key}.json", CACHE_DIR / f"{key}.body"
        if use_cache and meta_p.exists() and body_p.exists():
            meta = json.loads(meta_p.read_text(encoding="utf-8"))
            if time.time() - meta.get("fetched", 0) < self.cache_hours * 3600:
                return Page(url=url, final_url=meta["final_url"], status=meta["status"], content_type=meta["content_type"],
                            body=body_p.read_bytes(), from_cache=True)
        if not self.allowed(url):
            return Page(url=url, failure="robots-disallowed", detail="robots.txt disallows this path for our user-agent")
        page = self._raw(url)
        if page.ok:
            low = page.body[:300_000].lower()
            if b"captcha" in low and (b"g-recaptcha" in low or b"hcaptcha" in low or b"cf-chl" in low):
                page.failure = "CAPTCHA"
            elif _looks_js_only(page.body):
                page.failure, page.detail = "JS-only", "page has almost no text without JavaScript"
        if page.ok:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            body_p.write_bytes(page.body)
            meta_p.write_text(json.dumps({"url": url, "final_url": page.final_url, "status": page.status,
                                          "content_type": page.content_type, "fetched": time.time()}), encoding="utf-8")
        return page


def _looks_js_only(body: bytes) -> bool:
    """A page whose visible text is tiny but which loads a script bundle."""
    if b"<html" not in body[:5000].lower() and b"<!doctype html" not in body[:5000].lower():
        return False
    from .text import visible_text
    txt = visible_text(body.decode("utf-8", errors="replace"))
    return len(txt) < 200 and body.lower().count(b"<script") >= 3
