"""Check every candidate source (brief D1 + D2) and write:

  sources/sources.csv        every source with its fetch status, feed and method
  sources/sources.opml       the same, grouped by sector, for a feed reader
  sources/unresponsive.csv   every source that failed, with the reason and a suggested alternative
  sources/unresponsive.md    the same as a readable table

    python sources/verify_sources.py                   # check sources/candidates.csv
    python sources/verify_sources.py --headless        # also retry failures in a headless browser (needs playwright)

Plain fetch first; then, only with --headless, one headless-browser attempt. Never bypasses a block, login,
CAPTCHA or robots.txt: those are recorded with an alternative (the same call on an aggregator, the
organiser's newsletter, or manual checking).
"""
from __future__ import annotations

import argparse
import csv
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit
from xml.sax.saxutils import quoteattr

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from extract import load_config  # noqa: E402
from extract.fetch import Fetcher  # noqa: E402
from extract.text import FEED_SUFFIXES, alternate_feeds, is_wordpress, looks_like_feed, visible_text  # noqa: E402

COLUMNS = ["name", "url", "source_type", "feed_url", "language", "countries_covered", "sectors_covered",
           "activity_types", "fetch_method", "fetch_status", "http_code", "last_checked", "robots_allowed", "notes"]
FAIL_COLUMNS = ["name", "url", "failure", "http_code", "tried_methods", "workaround", "alternative_source"]

ALTERNATIVES = {
    "403/blocked": "Look for the same call on On the Move or TransArtists; subscribe to the organiser's newsletter; or check by hand.",
    "CAPTCHA": "Check by hand, or find the call on an aggregator.",
    "login-required": "Check by hand with an account; do not automate the login.",
    "robots-disallowed": "The site asks crawlers to stay away: check by hand or use the organiser's newsletter.",
    "JS-only": "Try --headless, or a public API/feed if the site has one; otherwise check by hand.",
    "timeout": "Retry next run; if it keeps failing, check by hand.",
    "404": "The address has moved: find the new page and update candidates.csv.",
    "other": "Check by hand.",
}


def find_feed(fetcher: Fetcher, url: str, html: str) -> str:
    for f in alternate_feeds(html, url):
        p = fetcher.get(f)
        if p.ok and looks_like_feed(p.body):
            return f
    parts = urlsplit(url)
    root = f"{parts.scheme}://{parts.netloc}"
    tries = ["/feed/"] if is_wordpress(html) else FEED_SUFFIXES[:3]
    for suf in tries:
        p = fetcher.get(root + suf)
        if p.ok and looks_like_feed(p.body):
            return root + suf
    return ""


def headless_text(url: str, ua: str) -> tuple[int, str]:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page(user_agent=ua)
        resp = pg.goto(url, timeout=45000, wait_until="networkidle")
        html = pg.content()
        b.close()
        return (resp.status if resp else 0), html


def check(fetcher: Fetcher, src: dict, use_headless: bool) -> tuple[dict, dict | None]:
    row = {c: src.get(c, "") for c in COLUMNS}
    row["last_checked"] = date.today().isoformat()
    url = src["url"]
    row["robots_allowed"] = "yes" if fetcher.allowed(url) else "no"
    page = fetcher.get(url, use_cache=False)
    tried = ["plain"]
    row["http_code"] = page.status or ""
    if page.ok:
        row["fetch_status"] = "ok"
        if row["source_type"] in ("listing", "feed"):
            row["feed_url"] = find_feed(fetcher, page.final_url or url, page.text)
        row["fetch_method"] = "rss" if row["feed_url"] else "html"
        if row["source_type"] == "api":
            row["fetch_method"] = "manual"
        return row, None
    failure = page.failure or "other"
    if use_headless and failure in ("JS-only", "timeout", "other"):
        tried.append("headless")
        try:
            status, html = headless_text(url, fetcher.user_agent)
            if 200 <= status < 300 and len(visible_text(html)) > 200:
                row.update(fetch_status="ok", fetch_method="headless", http_code=status)
                return row, None
        except Exception as e:  # noqa: BLE001
            page.detail += f"; headless: {e}"[:120]
    row.update(fetch_status=failure, fetch_method="manual")
    fail = {"name": src["name"], "url": url, "failure": failure, "http_code": page.status or "",
            "tried_methods": "+".join(tried), "workaround": ALTERNATIVES.get(failure, ALTERNATIVES["other"]),
            "alternative_source": ""}
    if src.get("source_type") == "api":
        fail["workaround"] = "Use the portal's public search API (not built yet) or its email alerts."
    return row, fail


def write_opml(rows: list[dict], path: Path) -> None:
    groups: dict[str, list[dict]] = {}
    for r in rows:
        if r["fetch_status"] != "ok":
            continue
        sector = (r["sectors_covered"] or "All CCS").split(";")[0].strip()
        groups.setdefault(sector, []).append(r)
    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<opml version="2.0">',
           f'<head><title>SYNM opportunity sources</title><dateCreated>{date.today().isoformat()}</dateCreated></head>', "<body>"]
    for sector in sorted(groups):
        out.append(f"  <outline text={quoteattr(sector)} title={quoteattr(sector)}>")
        for r in groups[sector]:
            attrs = {"text": r["name"], "title": r["name"], "type": "rss" if r["feed_url"] else "link",
                     "htmlUrl": r["url"]}
            if r["feed_url"]:
                attrs["xmlUrl"] = r["feed_url"]
            for c in ("source_type", "language", "countries_covered", "sectors_covered", "activity_types",
                      "fetch_method", "fetch_status", "http_code", "last_checked", "robots_allowed", "notes"):
                attrs[c] = str(r[c])
            out.append("    <outline " + " ".join(f"{k}={quoteattr(v)}" for k, v in attrs.items()) + "/>")
        out.append("  </outline>")
    out += ["</body>", "</opml>"]
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidates", default=str(HERE / "candidates.csv"))
    ap.add_argument("--headless", action="store_true")
    ap.add_argument("--workers", type=int, default=8, help="hosts checked in parallel (each host stays polite)")
    a = ap.parse_args()
    with open(a.candidates, encoding="utf-8-sig", newline="") as f:
        cands = [r for r in csv.DictReader(f) if r.get("url")]
    fetcher = Fetcher.from_config(load_config())
    with ThreadPoolExecutor(a.workers) as pool:
        results = list(pool.map(lambda s: check(fetcher, s, a.headless), cands))
    rows = [r for r, _ in results]
    fails = [f for _, f in results if f]
    with open(HERE / "sources.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    with open(HERE / "unresponsive.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FAIL_COLUMNS)
        w.writeheader()
        w.writerows(fails)
    md = ["# Unresponsive sources", "", f"Checked {date.today().isoformat()}: {len(fails)} of {len(rows)} sources failed.", "",
          "| Source | Failure | HTTP | Tried | What to do |", "|---|---|---|---|---|"]
    md += [f"| [{x['name']}]({x['url']}) | {x['failure']} | {x['http_code']} | {x['tried_methods']} | {x['workaround']} |" for x in fails]
    (HERE / "unresponsive.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    write_opml(rows, HERE / "sources.opml")
    ok = sum(r["fetch_status"] == "ok" for r in rows)
    feeds = sum(bool(r["feed_url"]) for r in rows)
    print(f"{len(rows)} sources: {ok} working ({feeds} with a feed), {len(fails)} unresponsive")
    return 0


if __name__ == "__main__":
    sys.exit(main())
