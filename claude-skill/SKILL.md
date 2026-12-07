---
name: synm-opportunities
description: Run the SYNM opportunities pipeline from this repository and review its digest, or fill SYNM's Contribute form from items.json. Use when asked for "the SYNM digest", "new arts opportunities for SYNM", or to post SYNM items.
---

# SYNM opportunities

This skill runs the pipeline in this repository. It does not replace it.

## Daily digest
1. `pip install -r requirements.txt`, then make sure the key for the provider in `extract/config.toml` is
   in the environment (e.g. `DEEPSEEK_API_KEY`). Never write a key into a file.
2. Run `python run_daily.py --no-send`.
3. Open `out/<today>/SYNM email <today>.html` and report: the counts line, the new and changed items, and every
   item with a **Check** flag. Say which sources failed (from `run_report.json`).

## Posting to SYNM (paid plans with browser tools only)
- The user logs in to creativesunite.eu themselves. Never type a password.
- Fill the Contribute form from `out/<today>/items.json`, one item at a time, and **stop before Submit**:
  the user checks the item and clicks Submit.
- Never solve a CAPTCHA; never upload files; follow creativesunite.eu's terms.
