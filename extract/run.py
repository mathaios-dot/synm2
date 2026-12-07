"""Fetch every source, detect what is new or changed since the last run, extract it with the configured
LLM, and write out/<date>/items.json plus a run report.

    python -m extract.run                       # all sources in sources/sources.csv
    python -m extract.run --only sharpe.sk      # sources whose URL contains this text
    python -m extract.run --dry-run             # fetch and detect changes, no LLM calls
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from . import ROOT, load_config
from .fetch import Fetcher, Page
from .providers import ProviderError, get_provider
from .schema import normalise, response_schema, system_prompt, user_prompt, validate
from .state import State, now
from .text import content_hash, links, title_of, visible_text

SOURCES_CSV = ROOT / "sources" / "sources.csv"
OPPORTUNITY_WORDS = re.compile(
    r"open[-_ ]?call|call[-_ ]for|/calls?/|residen|grant|fund|opportunit|fellowship|award|bursar|scholarship|"
    r"programme|program|mentor|showcase|competition|prize|apply|application|tender|mobility|stipend|/jobs?/",
    re.I)


def load_sources(path: Path = SOURCES_CSV) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return [r for r in csv.DictReader(f) if r.get("url")]


# -- listing pages ---------------------------------------------------------------------------------
def listing_item_urls(fetcher: Fetcher, src: dict) -> tuple[list[str], Page]:
    """Candidate item URLs on a listing source: feed entries if there is a feed, else opportunity-like links."""
    feed = (src.get("feed_url") or "").strip()
    if feed:
        page = fetcher.get(feed)
        if page.ok:
            import feedparser
            parsed = feedparser.parse(page.body)
            urls = [e.get("link") for e in parsed.entries if e.get("link")]
            if urls:
                return urls, page
    page = fetcher.get(src["url"])
    if not page.ok:
        return [], page
    base_path = urlsplit(page.final_url or src["url"]).path.rstrip("/")
    urls = []
    for u, text in links(page.text, page.final_url or src["url"]):
        p = urlsplit(u).path.rstrip("/")
        if p == base_path or not p or p.count("/") < 1:
            continue
        if OPPORTUNITY_WORDS.search(p) or OPPORTUNITY_WORDS.search(text):
            if not re.search(r"/(tag|category|author|page|search|login|register|cart|account)(/|$)", p, re.I):
                urls.append(u)
    return urls, page


# -- extraction ------------------------------------------------------------------------------------
class Extractor:
    def __init__(self, cfg: dict, dry_run: bool = False):
        self.cfg = cfg["llm"]
        self.dry_run = dry_run
        self.provider = None if dry_run else get_provider(self.cfg["provider"], self.cfg.get("model", ""))
        self.max_calls = int(self.cfg.get("max_calls_per_run", 120))
        self.calls = 0
        self.system = system_prompt()
        self.schema = response_schema()

    @property
    def exhausted(self) -> bool:
        return self.calls >= self.max_calls

    def extract(self, page: Page, today: date) -> tuple[list[dict], str]:
        """(records, error). Validates every response; retries once; on a second failure returns an error."""
        html = page.text
        text = visible_text(html)[: int(self.cfg.get("max_page_chars", 24000))]
        if self.dry_run:
            return [], "dry run"
        user = user_prompt(page.final_url or page.url, title_of(html), text, today)
        last_err = ""
        for attempt in range(2):
            if self.exhausted:
                return [], f"LLM call limit ({self.max_calls}) reached for this run"
            self.calls += 1
            try:
                raw = self.provider.complete_json(self.system, user if attempt == 0 else
                                                  user + f"\n\nYour previous answer was invalid: {last_err}. Follow the schema exactly.",
                                                  self.schema)
            except ProviderError as e:
                last_err = str(e)
                continue
            errs = validate(raw)
            if not errs:
                recs = [normalise(it, page.url) for it in raw["items"]]
                for r in recs:      # "opens" only matters for a call that is not open yet
                    if r["opens"] and r["opens"] <= today.isoformat():
                        r["opens"] = ""
                return recs, ""
            last_err = "; ".join(errs[:5])
        return [], f"extraction failed twice: {last_err}"


# -- the run ---------------------------------------------------------------------------------------
def run(only: str = "", dry_run: bool = False, today: date | None = None, source_type: str = "") -> dict:
    cfg = load_config()
    today = today or date.today()
    fetcher = Fetcher.from_config(cfg)
    state = State()
    ex = Extractor(cfg, dry_run=dry_run)
    cap = int(cfg["crawler"].get("max_new_items_per_listing", 15))
    report = {"date": today.isoformat(), "started": now(), "provider": cfg["llm"]["provider"],
              "sources": 0, "pages_fetched": 0, "new": 0, "changed": 0, "unchanged": 0,
              "failures": [], "extraction_errors": [], "manual": []}
    for recs in state.items.values():          # everything starts as unchanged; this run marks what is not
        for it in recs:
            it["change"] = "unchanged"

    def handle_page(url: str, source_name: str, page: Page | None = None) -> None:
        page = page or fetcher.get(url)
        report["pages_fetched"] += 1
        if not page.ok:
            report["failures"].append({"url": url, "source": source_name, "failure": page.failure or "other",
                                       "http_code": page.status, "detail": page.detail})
            return
        change = state.page_change(url, content_hash(visible_text(page.text)))
        if change == "unchanged" and url in state.items:
            report["unchanged"] += 1
            return
        records, err = ex.extract(page, today)
        if err:
            if err != "dry run":
                report["extraction_errors"].append({"url": url, "source": source_name, "error": err})
                state.pages[url]["hash"] = ""   # try again next run
            return
        report[change if change != "unchanged" else "changed"] += 1
        for r in records:
            r["change"] = change if change != "unchanged" else "changed"
            r["source"] = source_name
            r["first_seen"] = state.pages[url]["first_seen"][:10]
        state.items[url] = records

    def process_source(src: dict, name: str) -> None:
        method = (src.get("fetch_method") or "html").strip()
        stype = (src.get("source_type") or "single_call").strip()
        if method == "manual":
            report["manual"].append({"name": name, "url": src["url"], "notes": src.get("notes", "")})
            return
        if stype in ("listing", "feed"):
            urls, lpage = listing_item_urls(fetcher, src)
            report["pages_fetched"] += 1
            if not lpage.ok and not urls:
                report["failures"].append({"url": src["url"], "source": name, "failure": lpage.failure or "other",
                                           "http_code": lpage.status, "detail": lpage.detail})
                return
            # Only IDs this listing has never shown before are fetched; at most `cap` per run, the rest wait
            # for the next run (so a big listing is worked through over a few days).
            done = []
            for u in state.new_listing_ids(src["url"], urls)[:cap]:
                if ex.exhausted:
                    break
                handle_page(u, name)
                done.append(u)
            state.mark_listing_seen(src["url"], done)
        else:
            handle_page(src["url"], name)

    for src in load_sources():
        if only and only not in src["url"]:
            continue
        if source_type and (src.get("source_type") or "single_call") != source_type:
            continue
        report["sources"] += 1
        name = src.get("name") or src["url"]
        try:
            process_source(src, name)
        except Exception as e:  # noqa: BLE001 - one odd page must not stop the run
            report["failures"].append({"url": src["url"], "source": name, "failure": "other",
                                       "http_code": "", "detail": f"{type(e).__name__}: {e}"[:200]})
        state.save()   # after every source, so a crash loses little

    # current items (every page still in the store), for the digest
    items = [it for recs in state.items.values() for it in recs]
    out = ROOT / "out" / today.isoformat()
    out.mkdir(parents=True, exist_ok=True)
    (out / "items_raw.json").write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    usage = ex.provider.usage if ex.provider else None
    report.update({"finished": now(), "llm_calls": ex.calls,
                   "input_tokens": usage.input_tokens if usage else 0,
                   "output_tokens": usage.output_tokens if usage else 0})
    prices = cfg["llm"].get("prices", {}).get(cfg["llm"]["provider"])
    if prices and usage:
        report["estimated_cost_usd"] = round(usage.input_tokens / 1e6 * prices[0] + usage.output_tokens / 1e6 * prices[1], 4)
    (out / "run_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    state.save()
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", default="", help="only sources whose URL contains this text")
    ap.add_argument("--dry-run", action="store_true", help="fetch and detect changes, no LLM calls")
    ap.add_argument("--date", default="", help="run date YYYY-MM-DD (default today)")
    ap.add_argument("--type", default="", help="only sources of this source_type (single_call, listing, feed)")
    a = ap.parse_args()
    try:
        r = run(a.only, a.dry_run, date.fromisoformat(a.date) if a.date else None, a.type)
    except ProviderError as e:
        print(f"LLM provider not usable: {e}", file=sys.stderr)
        return 2
    print(json.dumps({k: v for k, v in r.items() if k not in ("failures", "extraction_errors", "manual")}, indent=1))
    print(f"failures: {len(r['failures'])}  extraction errors: {len(r['extraction_errors'])}  manual: {len(r['manual'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
