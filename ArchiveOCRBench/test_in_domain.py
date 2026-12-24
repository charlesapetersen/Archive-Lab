"""The in-domain candidate ledger and its two views (W52.bench-indomain-candidate-recs)."""
import copy
import json
import re
from pathlib import Path
import unittest

import in_domain

HERE = Path(__file__).resolve().parent


def entry(**changes):
    base = {"id": "a", "model": "m", "material": "Printed books", "scripts": ["greek"], "languages": [], "years": None, "media": ["print"],
            "exposed_strata": ["X1"], "exposure": "internal reason", "transfer": "transfer-verified",
            "checks": [{"stratum": "X2", "reader": "M (T4)", "nes": 80.0, "ci95": None, "pages": 40, "report": "r.md",
                        "best_other_local": {"reader": "Other", "nes": 84.0}}], "queued": [], "note": None}
    return {**base, **changes}


def ledger(*entries, **model):
    return {"models": {"m": {"name": "M", "url": "https://example.org/m", "licence": "CC BY-NC 4.0",
                             "terms": "non-commercial", **model}}, "entries": list(entries)}


SCORES = [{"stratum": "X2", "reader": "M (T4)", "nes": 0.8, "pages": 40, "report": "r.md"},
          {"stratum": "X2", "reader": "Other", "nes": 0.84, "pages": 40, "report": "o.md"}]


class Rule(unittest.TestCase):
    def test_every_check_must_pass_both_marks(self):
        good = entry()["checks"][0]
        self.assertEqual(in_domain.verdict(entry(checks=[]), {}), in_domain.UNVERIFIED)
        self.assertEqual(in_domain.verdict(entry(), {}), in_domain.VERIFIED)
        self.assertEqual(in_domain.verdict(entry(checks=[{**good, "best_other_local": None}]), {}), in_domain.VERIFIED)
        for bad in ({"nes": 49.9, "best_other_local": None}, {"nes": 78.9}):
            self.assertEqual(in_domain.verdict(entry(checks=[good, {**good, **bad}]), {}), in_domain.FAILED)

    def test_a_sound_ledger_has_no_problems(self):
        self.assertEqual(in_domain.problems(ledger(entry()), SCORES, []), [])

    def test_problems_are_caught(self):
        check = entry()["checks"][0]
        cases = {
            "exposed for this model": ledger(entry(exposed_strata=["X2"])),
            "its checks give": ledger(entry(transfer="unverified-transfer")),
            "is not in the results": ledger(entry(checks=[{**check, "nes": 82.0}])),
            "languages and years when the script is the Latin": ledger(entry(scripts=["latin"])),
            "do not match": ledger(entry(), terms="open"),
            "listed twice": ledger(entry(), entry()),
            "known terms": ledger(entry(), licence=""),
        }
        for phrase, broken in cases.items():
            with self.subTest(phrase):
                self.assertTrue(any(phrase in line for line in in_domain.problems(broken, SCORES, [])))

    def test_exposure_counts_across_a_models_entries(self):
        other = entry(id="b", exposed_strata=["X2"], checks=[], transfer="unverified-transfer")
        self.assertTrue(any("a: X2 is exposed" in line for line in in_domain.problems(ledger(entry(), other), SCORES, [])))

    def test_best_other_local_must_be_strongest_eligible_local_reader(self):
        stronger = SCORES + [{"stratum": "X2", "reader": "LightOnOCR-3 (Sherlock L40S)", "nes": 0.91, "pages": 40, "report": "lo.md"}]
        probs = in_domain.problems(ledger(entry()), stronger, [])
        self.assertTrue(any("strongest eligible local reader is LightOnOCR-3 (Sherlock L40S) at 91.00" in line for line in probs), probs)

        missing_other = entry(checks=[{**entry()["checks"][0], "best_other_local": None}])
        probs = in_domain.problems(ledger(missing_other), SCORES, [])
        self.assertTrue(any("missing best_other_local on X2" in line for line in probs), probs)

    def test_ineligible_readers_do_not_displace_best_other_local(self):
        extra_scores = SCORES + [
            {"stratum": "X2", "reader": "Gemini 4 Hydrogen (Low, Antigravity subscription)", "nes": 0.98, "pages": 40, "report": "g.md"},
            {"stratum": "X2", "reader": "RecallOnly (Colab T4)", "nes": 0.95, "pages": 40, "eligibility": "recall-diagnostic", "report": "r2.md"},
            {"stratum": "X2", "reader": "PartialDraw (Colab T4)", "nes": 0.96, "pages": 20, "report": "p.md"},
        ]
        extra_baseline = [
            {"stratum": "X2", "route": "contam-spec", "nes": 0.94, "n": 40, "contaminated": "source-overlap"},
            {"stratum": "X2", "route": "cloud-route", "nes": 0.97, "n": 40, "mode": "cloud"},
            {"stratum": "X2", "route": "churro-3b", "nes": 0.93, "n": 40},
        ]
        # Expose churro-3b on X2 via a second model in the ledger so churro-3b is ineligible as a comparator on X2.
        data = ledger(entry())
        data["models"]["churro-3b"] = {"name": "CHURRO-3B", "url": "https://example.org/c", "licence": "Qwen research licence", "terms": "non-commercial"}
        data["entries"].append(entry(id="c", model="churro-3b", exposed_strata=["X2"], checks=[], transfer="unverified-transfer"))
        self.assertEqual(in_domain.problems(data, extra_scores, extra_baseline), [])


class Views(unittest.TestCase):
    ITEMS = [{"id": name, "script": script, "languages": "Greek", "medium": medium, "period_detail": "1850"}
             for name, script, medium in (("X1", "Greek", "print"), ("X2", "Greek", "print"), ("X3", "Greek", "print"),
                                          ("X4", "Greek", "handwriting"), ("X5", "Hebrew", "print"))]

    def test_public_view_does_not_say_which_strata_were_seen(self):
        row = in_domain.public_view(ledger(entry()), {}, self.ITEMS)[0]
        self.assertEqual(row["strata"], ["X1", "X2", "X3"])
        unseen = entry(exposed_strata=[], queued=[{"stratum": "X5"}])
        self.assertEqual(in_domain.public_view(ledger(unseen), {}, self.ITEMS)[0]["strata"], row["strata"])
        self.assertNotIn("internal reason", json.dumps(row))
        self.assertFalse({"exposed_strata", "exposure", "checks", "queued"} & set(row))

    def test_a_name_that_gives_a_sealed_source_away_is_not_attached_to_it(self):
        row = in_domain.public_view(ledger(entry(), names_source=True), {"X2"}, self.ITEMS)[0]
        self.assertEqual(row["strata"], ["X2"])

    def test_a_failed_reader_is_linked_to_no_stratum(self):
        self.assertEqual(in_domain.public_view(ledger(entry(transfer="did-not-hold-up")), {"X1"}, self.ITEMS)[0]["strata"], [])

    def test_periods(self):
        for period, years in {"1816–1879": (1816, 1879), "9th–10th c. CE": (800, 1000), "310–3 BCE": (-310, -3),
                              "3rd c. BCE": (-300, -200), "Undated codices": None}.items():
            self.assertEqual(in_domain._years(period), years, period)

    def test_app_view_leaves_out_what_did_not_hold_up(self):
        failed = entry(id="b", transfer="did-not-hold-up")
        rows = in_domain.app_view(ledger(entry(), failed))
        self.assertEqual([row["id"] for row in rows], ["a"])
        self.assertEqual((rows[0]["tested_pages"], rows[0]["nes_low"], rows[0]["click_through"]), (40, 80.0, True))
        self.assertEqual(rows[0]["media"], ["print"])

    def test_unknown_training_overlap_retains_scores_without_verifying_transfer(self):
        note = "Edition overlap is unknown."
        model = {"training_overlap": note}
        self.assertEqual(in_domain.verdict(entry(), model), in_domain.OVERLAP_UNKNOWN)
        self.assertEqual(in_domain.verdict(entry(checks=[]), model), in_domain.UNVERIFIED)
        self.assertTrue(in_domain.problems(ledger(entry(), **model), SCORES, []))
        data = ledger(entry(transfer=in_domain.OVERLAP_UNKNOWN), **model)
        self.assertEqual(in_domain.problems(data, SCORES, []), [])
        rows = in_domain.public_view(data, {}, self.ITEMS) + in_domain.app_view(data)
        for row in rows:
            self.assertEqual((row["transfer"], row["training_overlap"], row["tested_pages"], row["nes_low"]),
                             (in_domain.OVERLAP_UNKNOWN, note, 40, 80.0))


class Committed(unittest.TestCase):
    """The figures are checked against the results in build.py, which stops on any problem."""

    def test_no_check_is_on_an_exposed_stratum(self):
        real = in_domain.load()
        structural = [line for line in in_domain.problems(real, [], []) if "is not in the results" not in line]
        self.assertEqual(structural, [])
        self.assertTrue(any(row["model"] == "churro-3b" for row in real["entries"]))

    def test_script_and_language_ids_are_the_processors(self):
        catalog = (HERE.parent / "ArchiveProcessor/ProcessorCore/Sources/ProcessorCore/WritingCatalog.swift").read_text()
        named = set(re.findall(r'Entry\("(\w+)",', catalog))
        codes = set(re.search(r'let codes = """(.*?)"""', catalog, re.S).group(1).split())
        for row in in_domain.load()["entries"]:
            self.assertLessEqual(set(row["scripts"]), named | codes, row["id"])
            self.assertTrue(all(re.fullmatch(r"[a-z]{2,3}", code) for code in row["languages"]), row["id"])

    @staticmethod
    def every_script(real):
        """One map row a medium, so every script and language id the ledger uses has a pattern."""
        return [{"id": medium, "script": "Latin", "languages": "German", "medium": medium, "period_detail": ""}
                for medium in {medium for row in real["entries"] for medium in row["media"]}]

    def test_every_id_has_a_pattern(self):
        for row in in_domain.load()["entries"]:
            self.assertLessEqual(set(row["scripts"]), set(in_domain.SCRIPTS), row["id"])
            self.assertLessEqual(set(row["languages"]), set(in_domain.LANGUAGES), row["id"])

    def test_views_leave_the_ledger_alone_and_each_page_reads_it_once(self):
        real = in_domain.load()
        before = copy.deepcopy(real)
        in_domain.public_view(real, set(), self.every_script(real))
        in_domain.app_view(real)
        self.assertEqual(real, before)
        for name in ("appendix-template.html", "global-template.html"):
            uses = [line for line in (HERE / "public" / name).read_text().splitlines() if "in_domain_candidates" in line]
            self.assertEqual(len(uses), 1, name)


if __name__ == "__main__":
    unittest.main()
