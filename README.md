# SYNM opportunities pipeline

**Not technical? Start with [docs/GUIDE.md](docs/GUIDE.md)**: the one-time setup and the daily routine, step by step.
**Στα ελληνικά:** [docs/odigos.html](docs/odigos.html), also published on each copy's web page as `odigos.html`.

Finds arts and culture opportunities (open calls, residencies, grants, funding schemes, mentoring and
training programmes, showcases) on European websites, extracts each into a fixed record that uses
[SYNM](https://creativesunite.eu/synm/)'s labels, and delivers a reviewed list every day: email, a phone
notification and a [web table](https://talws.github.io/SYNM/). A userscript then helps a person fill
SYNM's Contribute form, one item at a time.

It runs from this repository with your own accounts. It doesn't depend on any one machine or paid service:
the LLM is pluggable, and a local model works too.

```
sources/   candidates.csv (what to check) -> sources.csv, sources.opml, unresponsive.csv/.md (verified)
extract/   config.toml, labels.json (SYNM's labels), fetching, change detection, LLM extraction
digest/    build_digest.py (CSV + HTML email + items.json), notify.py (email + ntfy)
userscript/synm-filler.user.js (fills the Contribute form; never submits)
state/     state.json: what earlier runs saw (committed, so any machine can continue)
out/       dated outputs
docs/      POSTING_OPTIONS.md (every way to get items onto SYNM, with pros and cons)
```

## From a new copy to the first digest (about 20 minutes, all in the browser)

Nothing needs to run on your own computer: GitHub Actions does the work. Keep your copy **public**: daily runs
and GitHub Pages are then free. A private copy uses your Actions minutes, and GitHub Pages on a private
repository needs a paid plan.

1. **Copy** this repository: click **Use this template** → *Create a new repository*. This is a template, so
   your copy is independent and scheduled runs work in it straight away (forks start with them switched off).
2. **Pick an LLM.** Edit `extract/config.toml` → `[llm] provider`. The default is `deepseek` because it's cheap.
   Get a key from that provider.
3. **Add secrets.** Go to Settings → Secrets and variables → Actions → New repository secret:
   - the key: `DEEPSEEK_API_KEY` (or `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`, `MISTRAL_API_KEY`,
     `OPENROUTER_API_KEY`);
   - email (optional): `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_TO`. For Gmail use
     `smtp.gmail.com`, `465`, the address, and an [app password](https://myaccount.google.com/apppasswords),
     not the account password;
   - phone (optional): `NTFY_TOPIC`, a long random name such as `synm-7f3k9q2x`. Install the
     [ntfy app](https://ntfy.sh) and subscribe to that topic. Anyone who knows the name can read it, so make it unguessable.
4. **Turn on Pages.** Go to Settings → Pages → Source: *GitHub Actions*. The address
   (`https://<you>.github.io/<repo>/`) is worked out automatically.
5. **Run it.** Go to Actions → *Daily SYNM run* → *Run workflow*. After that it runs every day at 06:00 UTC.
   The first run reads every source, so it takes longer and costs more than later runs.
6. **Post items.** Open `https://<you>.github.io/<repo>/install.html` and drag the button to the bookmarks bar.
   The userscript alternative ([docs/POSTING_OPTIONS.md](docs/POSTING_OPTIONS.md)) points at `talws/SYNM`; in
   another copy, change `@require`, `@updateURL` and `@downloadURL` to your own addresses.

## Run modes

**(A) Local run, then email the digest**

```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
export DEEPSEEK_API_KEY=...                       # Windows PowerShell: $env:DEEPSEEK_API_KEY="..."
python run_daily.py --no-send                     # builds out/<date>/ and site/, sends nothing
python run_daily.py                               # same, then email + ntfy if those variables are set
```

Useful flags: `--dry-run` (fetch and detect changes, no LLM calls), `--only sharpe.sk` (one source),
`--date 2026-12-04`. Run the digest on its own with
`python digest/build_digest.py out/<date>/items_raw.json out/<date> --window-hours 48`.

**(B) GitHub Actions on a schedule.** `.github/workflows/daily.yml` runs every day and commits `state/` and `out/`.
It sends email and ntfy when those secrets exist, and publishes the table to GitHub Pages.
`verify-sources.yml` re-checks every source on Mondays.

**(C) As a Claude skill.** `claude-skill/SKILL.md` lets a Claude user run the pipeline and review the digest.
Skills work on Free plans. Plugins installed from a GitHub marketplace, and Claude's browser tools
(needed to fill the form), need a paid plan.

## How it works

1. **Sources** (`sources/sources.csv`). Each source is a `single_call` page or a `listing`/`feed` that yields many
   calls. `verify_sources.py` checks each candidate: robots.txt, HTTP status, feeds (`<link rel="alternate">`,
   `/feed`, `/rss`, WordPress). It writes the CSV and OPML, plus `unresponsive.csv`/`.md` with the reason
   each failure happened and what to do instead.
2. **Fetch.** At most one request every 4 seconds per host, robots.txt respected, an honest user-agent, and
   pages cached on disk. Blocks, logins and CAPTCHAs are never bypassed: they are recorded.
3. **Change detection** (`state/state.json`). A content hash per page and the item URLs seen on each
   listing. Each item is marked `new`, `changed` or `unchanged`. Only new or changed pages go to the LLM,
   so later runs are cheap. Each listing sends at most `max_new_items_per_listing` pages per run.
4. **Extraction.** The same prompt and JSON schema go to every provider. Every answer is validated, retried
   once, then flagged. Categorical values are snapped to SYNM's labels (`extract/labels.json`, read from
   SYNM's public filters); anything else is dropped and flagged. The rules: never invent a value, and paraphrase summaries.
5. **Digest.** Duplicates are merged, by apply URL first and then by title + organiser + deadline.
   Status: Expected / Expired / Expiring soon (14 days) / Available, or "Check date" when there is no
   deadline. Outputs are the CSV, the HTML email and `items.json`.

## Record format

`title, organizer, summary, url, apply_url, published, deadline, opens, location, country, sector,
activity_type, why_money, who, phase, amount_eur, amount_note, keywords, flags`. The pipeline adds
`change, first_seen, source, also_listed_at` and computes `status`.

- Dates are ISO, and deadlines are converted to CET.
- Categorical fields use SYNM labels only, several joined by `; `.
- `amount_eur` is a number, or null if the amount isn't stated or isn't in euros.
- `flags` lists everything a person must check.

## LLM providers

| provider | key | notes |
|---|---|---|
| `deepseek` | `DEEPSEEK_API_KEY` | default; cheap |
| `anthropic` | `ANTHROPIC_API_KEY` | official SDK, structured outputs; default model `claude-opus-5-5`, set `model = "claude-haiku-5-5"` for a much cheaper run |
| `openai` | `OPENAI_API_KEY` | JSON schema |
| `gemini` | `GEMINI_API_KEY` | response schema |
| `mistral` | `MISTRAL_API_KEY` | EU-based |
| `openrouter` | `OPENROUTER_API_KEY` | one key, many models |
| `ollama`, `lmstudio`, `llamacpp` | none | local; nothing leaves the machine; slower, weaker on long pages |

Each run's report (`out/<date>/run_report.json`) records the LLM calls, tokens and an estimated cost.

## Rules this pipeline keeps

- Summaries are paraphrased; page text is never copied wholesale or published.
- robots.txt and rate limits are respected, and the crawler identifies itself.
- Credentials stay in each user's own environment or GitHub Secrets.
- Posting to SYNM is always done by a person.
- Compendium (the original author's own app) is optional. Its output can be converted into the records
  above, but nothing here depends on it.
