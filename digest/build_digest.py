"""Build the SYNM review CSV, HTML email and items.json from extracted records.

Usage: python digest/build_digest.py items.json OUTDIR [--date YYYY-MM-DD] [--window-hours 48]
                                    [--expiring-days 14] [--non-european include|exclude]

Kept from the first version: the CSV and HTML email, sorted by deadline, with a status and a
"new in the last N hours" flag (from the page's own publication date). Added:
  - a `change` column (new / changed / unchanged since the previous run, from state/state.json);
  - de-duplication: the same call on several aggregators is merged (apply URL, then title + organiser + deadline);
  - items.json for the form-filling userscript (open calls only, de-duplicated);
  - items without a deadline no longer crash the script: status "Check date" and a flag.
"""
import argparse
import csv
import html
import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from extract.text import canonical_url  # noqa: E402

EXPIRING_DAYS = 14

FIELDS = [
    "change", "new_in_window", "status", "title", "organizer", "deadline", "opens", "location", "country",
    "sector", "activity_type", "why_money", "who", "phase", "amount_eur", "amount_note",
    "keywords", "summary", "url", "apply_url", "also_listed_at", "published", "first_seen", "source", "flags",
]


def status_for(item, today, expiring_days=EXPIRING_DAYS):
    opens = item.get("opens")
    if opens and date.fromisoformat(opens) > today:
        return "Expected"
    if not item.get("deadline"):
        return "Check date"
    deadline = date.fromisoformat(item["deadline"])
    if deadline < today:
        return "Expired"
    if (deadline - today).days <= expiring_days:
        return "Expiring soon"
    return "Available"


def is_new(item, run_dt, hours):
    if not item.get("published"):
        return False
    pub = datetime.fromisoformat(item["published"])
    return run_dt - pub <= timedelta(hours=hours)


def fmt_date(iso):
    return date.fromisoformat(iso).strftime("%d %b %Y") if iso else "not found"


# -- de-duplication --------------------------------------------------------------------------------
def _key_title(it):
    t = re.sub(r"[^a-z0-9]+", " ", (it.get("title") or "").lower()).strip()
    o = re.sub(r"[^a-z0-9]+", " ", (it.get("organizer") or "").lower()).strip()
    return (t, o, it.get("deadline") or "")


CHANGE_RANK = {"new": 2, "changed": 1, "unchanged": 0, "": 0}


def dedupe(items):
    """Merge records of the same call. The record with fewer flags wins; other URLs go to also_listed_at."""
    groups, by_apply, by_title = [], {}, {}
    for it in items:
        a = canonical_url(it["apply_url"]) if it.get("apply_url") else None
        t = _key_title(it)
        g = by_apply.get(a) if a else None
        if g is None and t[0]:
            g = by_title.get(t)
        if g is None:
            g = []
            groups.append(g)
        g.append(it)
        if a:
            by_apply[a] = g
        if t[0]:
            by_title[t] = g
    out = []
    for g in groups:
        g.sort(key=lambda r: (len(r.get("flags") or ""), -len(r.get("summary") or "")))
        best = dict(g[0])
        others = sorted({r["url"] for r in g[1:] if r.get("url") and r["url"] != best.get("url")})
        best["also_listed_at"] = "; ".join(others)
        best["change"] = max((r.get("change", "") for r in g), key=lambda c: CHANGE_RANK.get(c, 0))
        out.append(best)
    return out


def build(items, today, hours, expiring_days=EXPIRING_DAYS, non_european="include"):
    run_dt = datetime.combine(today, datetime.max.time())
    rows = []
    for it in dedupe(items):
        if non_european == "exclude" and "outside synm" in (it.get("flags") or "").lower():
            continue
        row = {k: it.get(k, "") for k in FIELDS}
        row["status"] = status_for(it, today, expiring_days)
        row["new_in_window"] = "yes" if is_new(it, run_dt, hours) else ""
        row["amount_eur"] = "" if it.get("amount_eur") is None else it["amount_eur"]
        rows.append(row)
    rows.sort(key=lambda r: (r["deadline"] or "9999", r["title"]))
    return rows


def write_csv(rows, path):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def write_items_json(rows, path):
    """Open calls only, for the form-filling userscript. Status is computed for the run date."""
    keep = [{k: v for k, v in r.items() if k != "new_in_window"} for r in rows if r["status"] != "Expired"]
    for r in keep:
        r["id"] = canonical_url(r.get("apply_url") or r.get("url") or r["title"])
    Path(path).write_text(json.dumps(keep, ensure_ascii=False, indent=2), encoding="utf-8")


STATUS_COLOR = {"Expiring soon": "#b45309", "Available": "#15803d", "Expected": "#1d4ed8", "Expired": "#6b7280",
                "Check date": "#b91c1c"}


def write_html(rows, path, today, hours, report=None, pages_url=""):
    e = html.escape
    new_count = sum(1 for r in rows if r["new_in_window"])
    fresh = sum(1 for r in rows if r["change"] in ("new", "changed") and r["status"] != "Expired")
    open_rows = [r for r in rows if r["status"] != "Expired"]
    # new and changed first, then the rest; each block by deadline
    open_rows.sort(key=lambda r: (0 if r["change"] in ("new", "changed") else 1, r["deadline"] or "9999"))
    parts = [
        '<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
        '<title>SYNM items</title></head>',
        '<body style="margin:0;padding:24px;background:#f5f5f4;font-family:Arial,Helvetica,sans-serif;color:#1c1917;">',
        '<div style="max-width:720px;margin:0 auto;background:#ffffff;padding:24px;border-radius:6px;">',
        f'<h1 style="font-size:20px;margin:0 0 4px;">SYNM items for upload, {today.strftime("%d %b %Y")}</h1>',
        f'<p style="margin:0 0 16px;color:#57534e;font-size:14px;">{len(open_rows)} open calls. '
        f'<b>{fresh} new or changed since the last run</b>, shown first. '
        f'{new_count} published in the last {hours} hours. Sorted by deadline. '
        'Items marked "Check" need a look before posting.</p>',
    ]
    if pages_url:
        base = pages_url.rstrip("/") + "/"
        parts.append(f'<p style="margin:0 0 16px;font-size:13px;"><a href="{e(base)}">This digest online</a> · '
                     f'<a href="{e(base)}items.csv">Spreadsheet (CSV)</a> · '
                     f'<a href="{e(base)}install.html">How to post items to SYNM</a> · '
                     f'<a href="{e(base)}odigos.html">Οδηγός (ελληνικά)</a></p>')
    for r in open_rows:
        color = STATUS_COLOR.get(r["status"], "#1c1917")
        badge = ""
        if r["change"] in ("new", "changed"):
            badge = (f'<span style="background:{"#fde68a" if r["change"] == "new" else "#bfdbfe"};padding:1px 6px;'
                     f'border-radius:3px;font-size:11px;margin-left:6px;">{r["change"].upper()}</span>')
        elif r["new_in_window"]:
            badge = ('<span style="background:#fde68a;padding:1px 6px;border-radius:3px;font-size:11px;'
                     'margin-left:6px;">PUBLISHED RECENTLY</span>')
        amount = f'€{int(r["amount_eur"]):,}' if r["amount_eur"] != "" else "—"
        parts.append(
            '<div style="border-top:1px solid #e7e5e4;padding:14px 0;">'
            f'<div style="font-size:12px;color:{color};font-weight:bold;">{e(r["status"]).upper()} · '
            f'Deadline {e(fmt_date(r["deadline"]))}{badge}</div>'
            f'<div style="font-size:16px;font-weight:bold;margin:4px 0;">'
            f'<a href="{e(r["url"])}" style="color:#1c1917;">{e(r["title"])}</a></div>'
            f'<div style="font-size:13px;color:#57534e;">{e(r["organizer"])} · {e(r["location"])}</div>'
            f'<p style="font-size:14px;margin:8px 0;">{e(r["summary"])}</p>'
            '<table style="font-size:13px;border-collapse:collapse;">'
        )
        for label, key in [("Sector", "sector"), ("Activity", "activity_type"), ("Why money", "why_money"),
                           ("Who", "who"), ("Phase", "phase"), ("Country", "country")]:
            parts.append(f'<tr><td style="color:#78716c;padding:1px 10px 1px 0;">{label}</td><td>{e(r[key])}</td></tr>')
        parts.append(f'<tr><td style="color:#78716c;padding:1px 10px 1px 0;">Amount</td><td>{e(amount)} — {e(r["amount_note"])}</td></tr>'
                     f'<tr><td style="color:#78716c;padding:1px 10px 1px 0;">Keywords</td><td>{e(r["keywords"])}</td></tr>'
                     '</table>')
        if r["apply_url"]:
            parts.append(f'<div style="font-size:13px;margin-top:6px;"><a href="{e(r["apply_url"])}">Application link</a></div>')
        if r["also_listed_at"]:
            parts.append(f'<div style="font-size:12px;color:#78716c;margin-top:4px;">Also listed at: {e(r["also_listed_at"])}</div>')
        if r["flags"]:
            parts.append(f'<div style="font-size:13px;background:#fef3c7;padding:6px 8px;margin-top:8px;">'
                         f'<b>Check:</b> {e(r["flags"])}</div>')
        parts.append('</div>')
    if report:
        fails = report.get("failures", [])
        parts.append('<div style="border-top:1px solid #e7e5e4;padding-top:12px;font-size:12px;color:#78716c;">'
                     f'Run: {report.get("sources", 0)} sources, {report.get("pages_fetched", 0)} pages fetched, '
                     f'{report.get("llm_calls", 0)} LLM calls ({e(str(report.get("provider", "")))}'
                     + (f', about ${report["estimated_cost_usd"]}' if "estimated_cost_usd" in report else "")
                     + f'). {len(fails)} pages could not be read.</div>')
        if fails:
            parts.append('<ul style="font-size:12px;color:#78716c;">' + "".join(
                f'<li>{e(f["source"])}: {e(f["failure"])} <a href="{e(f["url"])}">{e(f["url"])}</a></li>' for f in fails[:30]) + "</ul>")
        manual = report.get("manual", [])
        if manual:
            parts.append('<p style="font-size:12px;color:#78716c;">Check by hand (sites that refuse automated reading): '
                         + "; ".join(f'<a href="{e(m["url"])}">{e(m["name"])}</a>' for m in manual) + "</p>")
    parts.append('<p style="font-size:12px;color:#78716c;border-top:1px solid #e7e5e4;padding-top:12px;">'
                 'Full table attached as CSV. Summaries are paraphrased; check each call on its own page before posting.</p>'
                 '</div></body></html>')
    Path(path).write_text("".join(parts), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("items")
    ap.add_argument("outdir")
    ap.add_argument("--date", default=date.today().isoformat())
    ap.add_argument("--window-hours", type=int, default=48)
    ap.add_argument("--expiring-days", type=int, default=EXPIRING_DAYS)
    ap.add_argument("--non-european", choices=["include", "exclude"], default="include")
    ap.add_argument("--report", default="", help="run_report.json, to list failures in the email")
    ap.add_argument("--pages-url", default="")
    a = ap.parse_args()
    today = date.fromisoformat(a.date)
    items = json.loads(Path(a.items).read_text(encoding="utf-8"))
    report = json.loads(Path(a.report).read_text(encoding="utf-8")) if a.report and Path(a.report).exists() else None
    rows = build(items, today, a.window_hours, a.expiring_days, a.non_european)
    out = Path(a.outdir)
    out.mkdir(parents=True, exist_ok=True)
    stamp = today.isoformat()
    write_csv(rows, out / f"SYNM items {stamp}.csv")
    write_html(rows, out / f"SYNM email {stamp}.html", today, a.window_hours, report, a.pages_url)
    write_items_json(rows, out / "items.json")
    for r in rows:
        print(f'{r["status"]:<14} {r["deadline"] or "----------"}  {r["change"] or "-":<9} new={r["new_in_window"] or "-":<3} {r["title"]}')


if __name__ == "__main__":
    main()
