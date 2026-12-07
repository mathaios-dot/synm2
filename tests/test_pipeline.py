"""python -m unittest discover tests"""
import json
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from digest import build_digest as bd  # noqa: E402
from extract.schema import normalise, validate  # noqa: E402
from extract.state import State  # noqa: E402

SEED = json.loads((ROOT / "sources" / "seed_items.json").read_text(encoding="utf-8"))


class Digest(unittest.TestCase):
    def test_status(self):
        t = date(2026, 12, 4)
        self.assertEqual(bd.status_for({"deadline": "2026-12-01"}, t), "Expired")
        self.assertEqual(bd.status_for({"deadline": "2026-12-10"}, t), "Expiring soon")
        self.assertEqual(bd.status_for({"deadline": "2027-02-01"}, t), "Available")
        self.assertEqual(bd.status_for({"deadline": "2027-02-01", "opens": "2027-01-01"}, t), "Expected")
        self.assertEqual(bd.status_for({"deadline": ""}, t), "Check date")

    def test_seed_builds(self):
        rows = bd.build(SEED, date(2026, 12, 4), 48)
        self.assertEqual(len(rows), 13)
        self.assertEqual([r["deadline"] for r in rows], sorted(r["deadline"] for r in rows))

    def test_dedupe_by_apply_url_and_title(self):
        a = dict(SEED[0], url="https://on-the-move.org/news/x", flags="from an aggregator", change="new")
        b = dict(SEED[0], apply_url="https://sharpe.sk/artist-application", change="unchanged")   # trailing slash differs
        c = dict(SEED[1], apply_url="", url="https://elsewhere.example/amw")                     # same title+org+deadline
        out = bd.dedupe([a, b, c, SEED[1]])
        self.assertEqual(len(out), 2)
        sharpe = next(r for r in out if r["title"].startswith("SHARPE"))
        self.assertEqual(sharpe["change"], "new")
        self.assertIn("on-the-move.org", sharpe["also_listed_at"])

    def test_non_european_exclude(self):
        it = dict(SEED[0], flags="Outside SYNM's countries (Japan)")
        self.assertEqual(len(bd.build([it], date(2026, 12, 4), 48, non_european="exclude")), 0)
        self.assertEqual(len(bd.build([it], date(2026, 12, 4), 48, non_european="include")), 1)


class Schema(unittest.TestCase):
    def test_labels_snapped_and_flagged(self):
        it = dict(SEED[0], activity_type="Showcase / festival slot; residency", country="Japan",
                  why_money="mobility", keywords="Music; Festival; Made up keyword")
        n = normalise(it, it["url"])
        self.assertEqual(n["activity_type"], "Residency")
        self.assertEqual(n["why_money"], "Mobility")
        self.assertEqual(n["country"], "")
        self.assertIn("Outside SYNM's countries (Japan)", n["flags"])
        self.assertIn("not a SYNM label", n["flags"])
        self.assertEqual(n["keywords"], "Music")

    def test_amount_over_slider(self):
        n = normalise(dict(SEED[0], amount_eur=127500, flags=""), SEED[0]["url"])
        self.assertIn("slider", n["flags"])

    def test_validate(self):
        self.assertEqual(validate({"is_opportunity_page": True, "items": [dict(SEED[0], opens="")]}), [])
        self.assertTrue(validate({"items": [dict(SEED[0], deadline="30/12/2026")]}))
        self.assertTrue(validate({"items": "nope"}))


class Changes(unittest.TestCase):
    def test_page_change(self):
        s = State(Path(ROOT / "state" / "_test_state.json"))
        self.assertEqual(s.page_change("u", "h1"), "new")
        self.assertEqual(s.page_change("u", "h1"), "unchanged")
        self.assertEqual(s.page_change("u", "h2"), "changed")
        self.assertEqual(s.new_listing_ids("L", ["a", "b"]), ["a", "b"])
        s.mark_listing_seen("L", ["a"])
        self.assertEqual(s.new_listing_ids("L", ["a", "b"]), ["b"])


if __name__ == "__main__":
    unittest.main()
