"""The record format (brief §4), the JSON schema every provider gets, the prompt, and validation.

Validation is done here, not by the provider, so every provider is held to the same rules:
categorical fields must use SYNM's labels; anything else is removed and noted in `flags`.
"""
from __future__ import annotations

import re
from datetime import date

from . import load_labels

TEXT_FIELDS = ["title", "organizer", "summary", "url", "apply_url", "published", "deadline", "opens",
               "location", "country", "sector", "activity_type", "why_money", "who", "phase",
               "amount_note", "keywords", "flags"]
FIELDS = TEXT_FIELDS[:-1] + ["amount_eur", "flags"]
MULTI = {"country", "sector", "activity_type", "why_money", "who", "phase", "keywords"}
DATE_FIELDS = {"published", "deadline", "opens"}


def item_schema() -> dict:
    props = {k: {"type": "string"} for k in TEXT_FIELDS}
    props["amount_eur"] = {"anyOf": [{"type": "number"}, {"type": "null"}]}
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def response_schema() -> dict:
    return {
        "type": "object",
        "properties": {
            "is_opportunity_page": {"type": "boolean"},
            "items": {"type": "array", "items": item_schema()},
        },
        "required": ["is_opportunity_page", "items"],
        "additionalProperties": False,
    }


def system_prompt() -> str:
    L = load_labels()
    return f"""You extract arts and culture opportunities (open calls, residencies, grants, funding schemes,
mentoring and training programmes, showcases) from one web page, for the SYNM index of Creatives Unite.

Return JSON matching the schema. If the page is about one opportunity, return only that one: ignore
"related", "more opportunities", "you may also like" and similar lists in sidebars and footers. If the page is
a list of current calls, return one object per call that has its own details on this page. Return an empty
list and is_opportunity_page=false if the page holds none (a news item, a report on past winners, an index of
past calls, an error page).

Rules:
- Never invent a value. If the page does not state it, leave the field "" (amount_eur: null) and say what is
  missing in "flags".
- summary: 1-2 sentences in your own words. Do not copy sentences from the page.
- Dates are ISO YYYY-MM-DD. deadline: convert any time zone to the date in CET. opens: only if the call is not
  open yet. published: only if the page states when the call was published.
- amount_eur: the total money one applicant or project can receive, in euros (add up fee, production and
  travel budgets when the page gives them in EUR), or null if not stated or not in EUR.
  amount_note: every money detail in words: currency, fees, stipends, what is covered, application fees.
- Categorical fields take SYNM labels only, several joined by "; ". Choose only values the page supports:
  "who" = who may apply (a call for individual artists is "Self-employed" only); "why_money" = the main purpose
  (one or two values); "phase" only if the page says something about career stage or experience, else "".
  Use exactly these spellings:
  why_money: {"; ".join(L["why_money"])}
  who: {"; ".join(L["who"])}
  phase: {"; ".join(L["phase"])}
  sector: {"; ".join(L["sector"])}
  activity_type: {"; ".join(L["activity_type"])}
  country (where the opportunity takes place, or "All Countries" if open-ended): {"; ".join(L["country"])}
  keywords (3-6, from this list only): {"; ".join(L["keywords"])}
- If the location is outside those countries, put the real country in "location", leave "country" "" and
  add a flag such as "Outside SYNM's countries (Japan)".
- flags: short phrases, separated by "; ", for what a human must check: conflicting dates, eligibility limited
  to a region or group, a missing apply link, page partly unreadable. Do not flag the amount against any
  maximum (that is checked elsewhere). Empty string if nothing needs checking.
- url: the page you were given. apply_url: the direct application link if the page has one, else "".
"""


def user_prompt(url: str, title: str, text: str, today: date) -> str:
    return f"Today is {today.isoformat()}.\nPage URL: {url}\nPage title: {title}\n\nPage text:\n{text}"


# -- validation / normalisation ----------------------------------------------------------------------
def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def _match(value: str, allowed: list[str]) -> str | None:
    n = _norm(value)
    for a in allowed:
        if _norm(a) == n:
            return a
    return None


def _allowed(field: str, L: dict) -> list[str]:
    v = L[field]
    return list(v) if isinstance(v, dict) else v


def validate(raw: dict) -> list[str]:
    """Structural errors (wrong type, missing key). Empty list = acceptable; label problems are fixed later."""
    errs = []
    if not isinstance(raw, dict) or not isinstance(raw.get("items"), list):
        return ["response is not an object with an 'items' list"]
    for i, it in enumerate(raw["items"]):
        if not isinstance(it, dict):
            errs.append(f"item {i} is not an object")
            continue
        for k in TEXT_FIELDS:
            if not isinstance(it.get(k, ""), str):
                errs.append(f"item {i}: {k} is not a string")
        a = it.get("amount_eur")
        if a is not None and not isinstance(a, (int, float)):
            errs.append(f"item {i}: amount_eur is not a number or null")
        for k in DATE_FIELDS:
            v = it.get(k) or ""
            if v and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
                errs.append(f"item {i}: {k} '{v}' is not YYYY-MM-DD")
    return errs


def normalise(item: dict, page_url: str) -> dict:
    """Snap categorical values to SYNM labels; anything that does not match is dropped and flagged."""
    L = load_labels()
    out = {k: (item.get(k) or "") for k in TEXT_FIELDS}
    out["amount_eur"] = item.get("amount_eur")
    out["url"] = out["url"] or page_url
    flags = [f for f in re.split(r"\s*;\s*|\n", out["flags"]) if f]
    for field in MULTI:
        allowed = _allowed(field, L)
        kept, bad = [], []
        for v in [p.strip() for p in out[field].split(";") if p.strip()]:
            m = _match(v, allowed)
            (kept if m else bad).append(m or v)
        out[field] = "; ".join(dict.fromkeys(kept))
        if bad and field not in ("country", "keywords"):   # an unknown keyword is just dropped
            flags.append(f"{field}: '{', '.join(bad)}' is not a SYNM label")
        if bad and field == "country" and not any("outside synm" in f.lower() for f in flags):
            flags.append(f"Outside SYNM's countries ({', '.join(bad)})")
    for k in DATE_FIELDS:
        if out[k]:
            try:
                date.fromisoformat(out[k])
            except ValueError:
                flags.append(f"{k} '{out[k]}' is not a valid date")
                out[k] = ""
    if not out["deadline"]:
        flags.append("No deadline found")
    a = out["amount_eur"]
    if isinstance(a, (int, float)) and a > L["amount_slider_max_eur"] and "slider" not in " ".join(flags).lower():
        flags.append(f"Over SYNM's €{L['amount_slider_max_eur']:,} slider maximum; set the slider to max")
    out["flags"] = "; ".join(dict.fromkeys(flags))
    return {k: out[k] for k in FIELDS}
