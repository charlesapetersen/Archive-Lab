#!/usr/bin/env python3
"""Offline tests for source_harvest.py: reading catalogue text, matching gaps, and sharing batches."""

from __future__ import annotations

import pathlib
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import source_harvest as sh  # noqa: E402


def gap(gid: str, tier: str, language: str, **extra: object) -> dict:
    return {"id": gid, "tier": tier, "language": language, "title": gid, "modality": "", "script": "", "years": None, **extra}


def cand(cid: str, *languages: str, **extra: object) -> dict:
    return {"id": f"zenodo:{cid}", "portal": "zenodo", "title": cid, "url": cid, "keys": [cid], "languages": list(languages), **extra}


class FakeSeen:
    def __init__(self, **status: str) -> None:
        self.by_key = status

    def status(self, keys: list[str]) -> str:
        return self.by_key.get(keys[0], "new")


class SourceHarvestTests(unittest.TestCase):
    def test_reads_dates_languages_and_medium(self) -> None:
        self.assertEqual(sh.years_in("letters of the 18th and 19th centuries, 1743"), [1700, 1899])
        self.assertEqual(sh.years_in("15th-17th century charters"), [1400, 1699])
        self.assertEqual(sh.years_in("প্রকাশ ১৮৬০"), [1860, 1860])
        self.assertIsNone(sh.years_in("released 2023, zenodo.1375744, 1200x1800px, 1500 handwritten pages, 1600 lines, 1.1450"))
        self.assertEqual(sh.years_in("1840s-1862"), [1840, 1862])
        self.assertEqual(sh.languages_in("Ottoman court records; colaoed text"), ["tr"])
        self.assertEqual(sh.languages_from_codes(["ota", "xyz", "mul"]), ["other:xyz", "tr"])
        self.assertEqual((sh.modality_in("handwritten letters"), sh.modality_in("newspapers"), sh.modality_in("manuscript and print")),
                         ("handwriting", "type", ""))
        self.assertFalse(sh.wanted("speech transcription corpus"))

    def test_match_rejects_contradictions_and_keeps_unknowns(self) -> None:
        gaps = [gap("ja-hw", "1.a", "ja", modality="handwriting", script="Jpan", years=(1870, 1925)),
                gap("pl-hw", "1.b", "pl", modality="handwriting", script="Latn", years=(1840, 1935))]
        self.assertEqual(sh.match(cand("a", "ja", "pl", years=[1900, 1910]), gaps), [("ja-hw", "1.a", True), ("pl-hw", "1.b", True)])
        self.assertEqual(sh.match(cand("b", "ja"), gaps), [("ja-hw", "1.a", False)])
        for wrong in ({"years": [1600, 1700]}, {"modality": "type"}, {"scripts": ["Latn"]}):
            self.assertEqual(sh.match(cand("c", "ja", **wrong), gaps), [])
        self.assertEqual(sh.match(cand("d", "other:xyz"), gaps), [("tier3:xyz", "3", False)])
        self.assertEqual(sh.match({"id": "zenodo:e", "title": "a record that names no language"}, gaps), [])

    def test_nominees_put_core_first_but_keep_every_tier(self) -> None:
        gaps = [gap("a1", "1.a", "ja"), gap("b1", "1.b", "pl"), gap("tier2:yo", "2", "yo")]
        rows = [cand("yoruba", "yo"), cand("polish", "pl"), cand("japan", "ja"), cand("tiny", "ja", pages=4),
                cand("frozen", "ja"), cand("dead", "ja"), cand("noted", "ja"), cand("nothing", "en"), cand("held", "ja")]
        seen = FakeSeen(frozen="used", dead="ruled-out", noted="mentioned")
        got = [r["title"] for r in sh.nominate(rows, gaps, seen, {"zenodo:held"})]
        self.assertEqual(got, ["japan", "noted", "polish", "yoruba"])

    def test_gaps_on_the_work_sheet_are_still_offered_and_marked(self) -> None:
        state = {"tier1": {"languages": [{"id": "ja", "tier": "1.a", "slots": [
                    {"slot_id": "ja-1", "status": "open", "held": {"book": "requested"}, "title": "", "modality": "", "script": "", "period": "1900"},
                    {"slot_id": "ja-2", "status": "covered", "title": "", "modality": "", "script": "", "period": "1900"}]}]},
                 "tier2": {"top_40_languages": [], "un_national_languages": [
                    {"id": "tg", "name": "Tajik", "covered": False, "held": {"ayni": "requested"}}]}}
        gaps = sh.open_gaps(state)
        self.assertEqual([g["id"] for g in gaps], ["ja-1", "tier2:tg"])
        got = sh.nominate([cand("ready", "ja")], gaps, FakeSeen())
        self.assertIn("also on the work sheet", sh.describe(got[0]))

    def test_batch_spreads_over_gaps_and_deposits_are_listed_once(self) -> None:
        gaps = [gap("a1", "1.a", "ja"), gap("b1", "1.b", "pl")]
        rows = [cand("j1", "ja"), cand("j2", "ja"), cand("j3", "ja"), cand("p1", "pl")]
        self.assertEqual([r["title"] for r in sh.spread(sh.nominate(rows, gaps, FakeSeen()), 3)], ["j1", "p1", "j2"])
        rows[3]["historical"] = True
        self.assertEqual(sh.nominate(rows, gaps, FakeSeen())[0]["title"], "p1")
        twin = {**cand("j1", "ja"), "id": "htr-united:j1", "portal": "htr-united"}
        self.assertEqual([r["id"] for r in sh.dedupe([rows[0], twin])], ["htr-united:j1"])

    def test_two_sessions_do_not_get_the_same_candidate_until_it_expires(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            path = pathlib.Path(td) / "taken.json"
            self.assertEqual(sh.taken(path, ["x"], now=1000), set())
            self.assertEqual(sh.taken(path, ["x", "y"], now=1010), {"x"})
            self.assertEqual(sh.taken(path, now=1000 + sh.TAKE_SECONDS + 5), {"y"})

    def test_an_interrupted_harvest_never_drops_earlier_records(self) -> None:
        old = {r["id"]: {**r, "first_seen": "2026-12-01"} for r in (cand("a", "ja"), cand("b", "ja"))}
        new = {"zenodo:b": cand("b", "ja"), "zenodo:c": cand("c", "ja")}
        cut = sh.merge(old, "zenodo", new, False, "2026-12-23")
        self.assertEqual(set(cut), {"zenodo:a", "zenodo:b", "zenodo:c"})
        full = sh.merge(old, "zenodo", new, True, "2026-12-23")
        self.assertEqual({k: v["first_seen"] for k, v in full.items()}, {"zenodo:b": "2026-12-01", "zenodo:c": "2026-12-23"})

    def test_wikisource_counts_validated_pages_per_work(self) -> None:
        titles = [f"Page:Book.djvu/{i}" for i in range(10)] + ["Page:Short.pdf/1", "Page:Loose scan.jpg"]
        self.assertEqual(sh.wikisource_works(titles), {"Book.djvu": 10})

    def test_long_titles_are_split_across_requests(self) -> None:
        works = [("\u0985" * 60 + str(i), 10) for i in range(30)] + [(f"b{i}", 10) for i in range(120)]
        blocks = list(sh.title_blocks(works))
        self.assertEqual(sum(len(b) for b in blocks), 150)
        self.assertTrue(all(len(b) <= 50 and len(sh.urllib.parse.quote("|".join(b))) < 7000 for b in blocks))

    def test_covered_languages_are_not_offered_as_new_ones(self) -> None:
        rows = [cand("slovak", *sh.languages_from_codes(["slk"])), cand("corsican", *sh.languages_from_codes(["cos"]))]
        self.assertEqual([r["title"] for r in sh.nominate(rows, [], FakeSeen(), covered={"sk"})], ["corsican"])

    def test_paradisec_keeps_written_collections(self) -> None:
        def coll(key: str, about: str) -> str:
            return (f"<collection><name><namePart>{key}</namePart></name><description>{about}</description>"
                    f"<identifier>https://catalog.example/repository/{key}</identifier><subject type='iso639'>knx</subject><subject type='iso639'>hin</subject>"
                    "<coverage><temporal><date>1951-02-01T00:00:00</date></temporal></coverage></collection>")
        xml = ("<OAI-PMH xmlns='http://www.openarchives.org/OAI/2.0/'><registryObjects xmlns='http://ands.org.au/standards/rif-cs/registryObjects'>"
               + coll("AB1", "Songs on tape, with transcriptions") + coll("AB2", "Field notebooks")
               + "</registryObjects><resumptionToken>next:2</resumptionToken></OAI-PMH>")
        rows, token = sh.paradisec_rows(xml)
        self.assertEqual(([r["title"] for r in rows], rows[0]["languages"], rows[0]["years"], token), (["AB2"], ["other:knx"], [1951, 1951], "next:2"))

    def test_datacite_joins_versions_and_drops_modern_data(self) -> None:
        def doi(name: str, title: str, about: str = "", **extra: object) -> dict:
            return {"id": name, "attributes": {"titles": [{"title": title}], "descriptions": [{"description": about}], **extra}}
        old = "Page XML ground truth for handwritten Ukrainian documents of the 19th century from a historical archive"
        rows = [sh.datacite_row(doi(name, "Ukrainian HTR", old)) for name in ("10.6084/m9.figshare.34855710", "10.6084/m9.figshare.34855710.v2")]
        self.assertEqual({r["id"] for r in rows}, {"datacite:10.6084/m9.figshare.34855710"})
        self.assertEqual((rows[0]["languages"], rows[0]["years"], rows[0]["keys"][1]), (["uk"], [1800, 1899], "34855710"))
        ids = [sh.datacite_row(doi(name, "Letters", old))["id"][9:] for name in
               ("10.17632/abcdef1234.2", "10.7910/DVN/PNTOAF/QWERTY", "10.18738/t8/o01jh8", "10.25500/edata.bham.00001273")]
        self.assertEqual(ids, ["10.17632/abcdef1234", "10.7910/dvn/pntoaf", "10.18738/t8/o01jh8", "10.25500/edata.bham.00001273"])
        self.assertIsNone(sh.datacite_row(doi("10.1/x", "Ground truth for drone images of Chinese crops")))
        self.assertIsNone(sh.datacite_row(doi("10.1/y", "", "")))
        self.assertIsNone(sh.datacite_row(doi("10.5281/zenodo.12", "Letters", old)))
        self.assertIsNone(sh.datacite_row(doi("10.1/z", "Supplementary data of the manuscript on ancient genes", "RNA transcription")))

    def test_kaggle_keeps_old_material_and_drops_character_sets(self) -> None:
        def data(title: str, subtitle: str = "", **extra: object) -> dict:
            return {"ref": "someone/set-1", "title": title, "subtitle": subtitle, "url": "https://k.example/1", "totalBytes": 2_000_000, **extra}
        row = sh.kaggle_row(data("NomNaOCR", "Old Vietnamese handwritten historical documents"))
        self.assertEqual((row["languages"], row["modality"], row["size_mb"]), (["vi"], "handwriting", 2))
        for title, subtitle in (("Kuzushiji-MNIST", "Japanese handwritten"), ("Handwritten Bangla characters", ""), ("Advertising Sales", "Newspaper spend"),
                                ("Georgian words OCR", "Synthetic dataset"), ("Handwritten Urdu lines", "OCR data")):
            self.assertIsNone(sh.kaggle_row(data(title, subtitle)), title)
        self.assertIsNone(sh.kaggle_row(data("Urdu manuscript", isPrivate=True)))

    def test_reserved_sources_are_dropped_and_a_broken_denylist_stops_the_harvest(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            private = pathlib.Path(td)
            deny = {"schema_version": 1, "titles": ["The Invented Lantern Ledger"], "urls": [], "shelfmarks": [], "page_ids": [], "hashes": []}
            (private / "denylist.json").write_text(sh.json.dumps(deny), encoding="utf-8")
            text = "Pages of the invented lantern ledger" + " and more" * 60
            rows = [sh.record("zenodo", "1", "Kept", "https://a.example/1", "Other text", languages=["ja"], keys=["1"]),
                    sh.record("zenodo", "2", "Neutral title", "https://a.example/2", "x" * 300 + text, languages=["ja"], keys=["2"])]
            kept = list(sh.drop_reserved(rows, private))
            self.assertEqual([r["title"] for r in kept], ["Kept"])
            self.assertNotIn("_text", kept[0])
            (private / "denylist.json").write_text("not json", encoding="utf-8")
            with self.assertRaises(Exception):
                list(sh.drop_reserved(rows, private))

    def test_the_candidate_list_is_kept_out_of_the_repository(self) -> None:
        self.assertFalse(sh.DEFAULT_OUT.is_relative_to(sh.bp.REPO_ROOT))

    def test_every_plan_language_with_a_gap_can_be_searched(self) -> None:
        missing = {g["language"] for g in sh.open_gaps(sh.bp.build_state())} - set(sh.LANGUAGES)
        self.assertEqual(missing, set())


if __name__ == "__main__":
    unittest.main()
