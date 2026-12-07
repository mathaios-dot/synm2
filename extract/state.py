"""Run-to-run state (brief D4): a content hash per page URL, the item IDs seen on each listing, and the
items extracted from each page. Stored as JSON under state/ and committed by the Actions workflow, so the
next run (on any machine) knows what it has already seen."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from . import ROOT

STATE_FILE = ROOT / "state" / "state.json"


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class State:
    def __init__(self, path: Path = STATE_FILE):
        self.path = path
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        self.pages: dict = data.get("pages", {})          # url -> {hash, first_seen, last_checked, last_changed, source}
        self.listings: dict = data.get("listings", {})    # listing url -> [item urls seen]
        self.items: dict = data.get("items", {})          # page url -> [records]

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"pages": self.pages, "listings": self.listings, "items": self.items},
                                  ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
        tmp.replace(self.path)

    def page_change(self, url: str, h: str) -> str:
        """'new', 'changed' or 'unchanged' for this page, and record the new hash."""
        t = now()
        prev = self.pages.get(url)
        if prev is None:
            self.pages[url] = {"hash": h, "first_seen": t, "last_checked": t, "last_changed": t}
            return "new"
        prev["last_checked"] = t
        if prev["hash"] != h:
            prev["hash"], prev["last_changed"] = h, t
            return "changed"
        return "unchanged"

    def new_listing_ids(self, listing: str, ids: list[str]) -> list[str]:
        seen = set(self.listings.get(listing, []))
        return [i for i in ids if i not in seen]

    def mark_listing_seen(self, listing: str, ids: list[str]) -> None:
        cur = self.listings.setdefault(listing, [])
        have = set(cur)
        cur.extend(i for i in ids if i not in have)
        del cur[:-2000]   # keep the list bounded
