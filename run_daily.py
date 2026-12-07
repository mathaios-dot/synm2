"""The daily run: extract -> digest -> site -> email + ntfy.

    python run_daily.py                 # full run
    python run_daily.py --no-send       # build everything, send nothing
    python run_daily.py --dry-run       # fetch + change detection only, no LLM calls, nothing sent

Outputs: out/<date>/ (items_raw.json, run_report.json, SYNM items <date>.csv, SYNM email <date>.html, items.json)
and site/ (the same digest as index.html, for GitHub Pages and the userscript).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import traceback
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from digest import build_digest  # noqa: E402
from digest.notify import send_email, send_ntfy  # noqa: E402
from extract import load_config  # noqa: E402
from extract.run import run  # noqa: E402


def pages_url_for(cfg: dict) -> str:
    """The GitHub Pages address: from config.toml, or from the repository Actions is running in."""
    url = (cfg["notify"].get("pages_url") or "").strip()
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if not url and "/" in repo:
        owner, name = repo.split("/", 1)
        url = f"https://{owner.lower()}.github.io/{name}/"
    return url


def build_outputs(today: date, cfg: dict) -> tuple[list[dict], dict, Path]:
    out = ROOT / "out" / today.isoformat()
    items = json.loads((out / "items_raw.json").read_text(encoding="utf-8"))
    report = json.loads((out / "run_report.json").read_text(encoding="utf-8"))
    d = cfg["digest"]
    pages_url = pages_url_for(cfg)
    rows = build_digest.build(items, today, d["window_hours"], d["expiring_days"], d["non_european"])
    stamp = today.isoformat()
    csv_p, html_p = out / f"SYNM items {stamp}.csv", out / f"SYNM email {stamp}.html"
    build_digest.write_csv(rows, csv_p)
    build_digest.write_html(rows, html_p, today, d["window_hours"], report, pages_url)
    build_digest.write_items_json(rows, out / "items.json")
    site = ROOT / "site"
    site.mkdir(exist_ok=True)
    shutil.copy(html_p, site / "index.html")
    shutil.copy(csv_p, site / "items.csv")
    shutil.copy(out / "items.json", site / "items.json")
    for f in ("synm-filler.js", "install.html"):          # the form filler, served next to items.json
        shutil.copy(ROOT / "bookmarklet" / f, site / f)
    shutil.copy(ROOT / "docs" / "odigos.html", site / "odigos.html")   # the guide in Greek
    (site / ".nojekyll").write_text("", encoding="utf-8")
    return rows, report, out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default="")
    ap.add_argument("--no-send", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    today = date.fromisoformat(a.date) if a.date else date.today()
    cfg = load_config()
    pages_url = pages_url_for(cfg)
    try:
        run(a.only, a.dry_run, today)
        rows, report, out = build_outputs(today, cfg)
    except Exception as e:  # noqa: BLE001 - tell the phone, then fail the job
        traceback.print_exc()
        if not a.no_send and not a.dry_run:
            print(send_ntfy("SYNM run failed", f"{type(e).__name__}: {e}"[:300], priority="high", tags="warning"))
        return 1

    open_rows = [r for r in rows if r["status"] != "Expired"]
    fresh = [r for r in open_rows if r["change"] in ("new", "changed")]
    expiring = [r for r in open_rows if r["status"] == "Expiring soon"]
    fails = len(report.get("failures", []))
    line = f"{len(fresh)} new or changed, {len(expiring)} expiring soon, {len(open_rows)} open in total."
    if fails:
        line += f" {fails} pages could not be read."
    print(line)
    if a.no_send or a.dry_run:
        return 0
    stamp = today.isoformat()
    subject = f"SYNM digest {stamp}: {len(fresh)} new or changed"
    print(send_email(subject, out / f"SYNM email {stamp}.html", [out / f"SYNM items {stamp}.csv"]))
    top = "\n".join(f"• {r['title'][:80]} ({r['deadline'] or 'no date'})" for r in fresh[:5])
    print(send_ntfy(subject, line + ("\n" + top if top else ""), click=pages_url,
                    priority="default" if fresh else "low", tags="art"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
