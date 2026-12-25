#!/usr/bin/env python3
"""Unit tests for bench_progress.py and live bench_coverage_plan.json audit."""

from __future__ import annotations

import contextlib
import fcntl
import io
import json
import os
import pathlib
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import bench_progress as bp  # noqa: E402


def _write_jsonl(path: pathlib.Path, rows: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")


class BenchProgressUnitTests(unittest.TestCase):
    def _make_fixture(self, tmp: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path]:
        bench = tmp / "bench"
        bench.mkdir()
        _write_jsonl(bench / "manifest.jsonl", [
            {"stratum": "L1", "script": "Latn", "kind": "handwritten", "era": "1860s", "source": "btp"},
        ])
        _write_jsonl(bench / "manifest-ext-v1.jsonl", [
            {"stratum": "E1", "language": "English", "script": "Latn", "kind": "print", "era": "1650", "source": "eebo"},
            {"stratum": "N10", "language": "Urdu", "script": "Aran", "kind": "print", "era": "1860", "source": "duti"},
            {"stratum": "N25", "language": "Javanese", "script": "Java", "kind": "print", "era": "1922", "source": "jv"},
            {"stratum": "N42", "language": "Cherokee", "script": "Cher", "kind": "handwritten", "era": "1900", "source": "ch"},
        ])
        (bench / "ext-scores-helium.json").write_text(json.dumps({
            "rows": [
                {"stratum": "E1", "reader": "Gemini Helium (Low, Antigravity subscription)", "nes": 0.99, "pages": 40},
                {"stratum": "N10", "reader": "Gemini Helium (Low, Antigravity subscription)", "nes": 0.94, "pages": 40},
                {"stratum": "N25", "reader": "Gemini Helium (Low, Antigravity subscription)", "nes": 0.04, "pages": 40},
                {"stratum": "N42", "reader": "Gemini Helium (Low, Antigravity subscription)", "nes": 0.41, "pages": 40},
            ]
        }), encoding="utf-8")
        (bench / "ext-scores-sol.json").write_text(json.dumps({
            "rows": [
                {"stratum": "E1", "reader": "GPT-6.2 Sol (Codex subscription)", "nes": 0.99, "pages": 40},
            ]
        }), encoding="utf-8")

        top40 = [
            {"rank": i, "id": f"l{i}", "name": f"Lang{i}", "script": "Latn", "region": "Global",
             "tier1_ref": "en" if i == 1 else None, "strata": ["N25"] if i == 2 else [], "lead": f"open {i}"}
            for i in range(1, 41)
        ]
        plan = {
            "schema_version": 1,
            "policy": {
                "saturation_nes_threshold": 0.94,
                "hard_script_nes_threshold": 0.50,
                "exclusions": {"withdrawn_strata": ["N70"]},
            },
            "tier1": {
                "languages": [
                    {
                        "id": "en", "name": "English", "tier": "1.a", "subgroup": "core",
                        "scripts": ["Latn"], "regions": ["Europe"],
                        "slots": [
                            {"slot_id": "en-1", "title": "Print", "modality": "type", "script": "Latn", "period": "1650", "strata": ["E1"]},
                            {"slot_id": "en-2", "title": "HW", "modality": "handwriting", "script": "Latn", "period": "1860s", "strata": ["L1"]},
                        ],
                    },
                    {
                        "id": "ur", "name": "Urdu", "tier": "1.b", "subgroup": "owner_specified",
                        "scripts": ["Aran"], "regions": ["South Asia"],
                        "slots": [
                            {"slot_id": "ur-1", "title": "Print", "modality": "type", "script": "Aran", "period": "1860", "strata": ["N10"]},
                            {"slot_id": "ur-2", "title": "HW", "modality": "handwriting", "script": "Aran", "period": "1900", "strata": [], "lead": "open ur hw"},
                        ],
                    },
                ]
            },
            "tier2": {
                "top_40_languages": top40,
                "un_national_languages": [
                    {"id": "fi", "name": "Finnish", "polities": ["Finland"], "script": "Latn", "region": "Europe", "strata": [], "priority": True, "lead": "fi"},
                ],
            },
            "tier3": {
                "priority_regions": ["Sub-Saharan Africa", "North America"],
                "strata": [
                    {"stratum": "N42", "language": "Cherokee", "script": "Cher", "region": "North America", "country": "United States"},
                ],
            },
            "stratum_assignments": {
                "L1": {"tier": "1.a", "language_id": "en", "language_name": "English"},
                "E1": {"tier": "1.a", "language_id": "en", "language_name": "English"},
                "N10": {"tier": "1.b", "language_id": "ur", "language_name": "Urdu"},
                "N25": {"tier": "2", "language_id": "l2", "language_name": "Lang2"},
                "N42": {"tier": "3", "language_id": "cherokee", "language_name": "Cherokee"},
            },
        }
        plan_path = tmp / "plan.json"
        plan_path.write_text(json.dumps(plan), encoding="utf-8")
        return plan_path, bench

    def test_rollover_from_complete_1a_to_1b(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            plan_path, bench = self._make_fixture(pathlib.Path(td))
            state = bp.build_state(plan_path, bench)
            nxt = bp.pick_next(state, "tier1")
            self.assertEqual(nxt["selected_tier"], "1.b")
            self.assertTrue(nxt["rolled_over"])
            self.assertEqual(nxt["slot_id"], "ur-2")

    def test_rollover_from_complete_1b_to_tier2(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            plan_path, bench = self._make_fixture(pathlib.Path(td))
            data = json.loads(plan_path.read_text(encoding="utf-8"))
            data["tier1"]["languages"][1]["slots"][1]["strata"] = ["N10"]
            plan_path.write_text(json.dumps(data), encoding="utf-8")
            state = bp.build_state(plan_path, bench)
            nxt = bp.pick_next(state, "tier1")
            self.assertEqual(nxt["selected_tier"], "2")
            self.assertTrue(nxt["rolled_over"])
            self.assertEqual(nxt["subgroup"], "top_40")

    def test_every_gap_gets_one_try_before_any_gets_a_second(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            plan_path, bench = self._make_fixture(pathlib.Path(td))
            data = json.loads(plan_path.read_text(encoding="utf-8"))
            english, urdu = data["tier1"]["languages"]
            english["slots"].append({"slot_id": "en-3", "title": "Core", "modality": "type", "script": "Latn", "period": "1900", "strata": []})
            tier2 = [e for k in ("top_40_languages", "un_national_languages") for e in data["tier2"][k]]
            plan_path.write_text(json.dumps(data), encoding="utf-8")

            def pick(tier: str = "tier1") -> str:
                nxt = bp.pick_next(bp.build_state(plan_path, bench), tier)
                return nxt.get("slot_id") or nxt.get("language_id") or nxt["selected_tier"]

            def fail(gap: str) -> int:
                return bp.record_try(plan_path, gap, "looked", "scans appear", "2026-12-24")

            order = []
            while pick() != "4":
                order.append(pick())
                fail(order[-1] if order[-1] in ("en-3", "ur-2") else f"tier2:{order[-1]}")
            once = order[:len(order) // 3]
            self.assertEqual(once[:2], ["en-3", "ur-2"])  # core, secondary, then Tier 2
            self.assertGreater(len(once), 2)
            self.assertEqual((order, len(set(once))), (once * 3, len(once)))
            self.assertLessEqual(len(once) - 2, len(tier2))

            state = bp.build_state(plan_path, bench)
            self.assertEqual(set(bp.tried_out(state)[:2]), {"en-3", "ur-2"})
            self.assertEqual((pick("tier2"), state["tier1"]["summary"]["1.b"]["complete"]), ("4", 0))  # still open gaps
            self.assertIn("try 3, 2026-12-24: looked", bp.format_language(state, "ur"))
            self.assertTrue(bp.audit_plan(plan_path, bench)["ok"])

            # A source found later brings a gap back whatever its count.
            data = json.loads(plan_path.read_text(encoding="utf-8"))
            data["tier1"]["languages"][1]["slots"][1]["known_source"] = {"date": "2026-12-24", "url": "https://example.org", "evidence": "x"}
            plan_path.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(pick(), "ur-2")
            with self.assertRaises(SystemExit):
                fail("no-such-gap")
            with self.assertRaises(SystemExit):
                bp.record_try(plan_path, "ur-2", "looked", " ", "2026-12-24")

    def test_audit_checks_tries_and_the_retired_record(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            plan_path, bench = self._make_fixture(pathlib.Path(td))
            data = json.loads(plan_path.read_text(encoding="utf-8"))
            slot = data["tier1"]["languages"][1]["slots"][1]
            note = {"date": "2026-12-23", "reason": "no source", "reopen": "scans appear"}

            def audit() -> dict:
                plan_path.write_text(json.dumps(data), encoding="utf-8")
                return bp.audit_plan(plan_path, bench)

            slot["set_aside"] = note  # a session working from the old rule: one try, and a warning
            res = audit()
            self.assertTrue(res["ok"] and any("ur-2" in w for w in res["warnings"]))
            self.assertEqual(len(bp.build_state(plan_path, bench)["tier1"]["languages"][1]["slots"][1]["tries"]), 1)
            del slot["set_aside"]
            slot["tries"] = [{**note, "reopen": ""}]
            self.assertIn("ur-2", " ".join(audit()["errors"]))
            slot["tries"] = [note]
            gone = {"id": "ur-9", "title": "Old", "date": "2027-01-05", "reason": "no scans", "tries": [note] * 3, "replaced_by": "ur-2"}
            data["retired_gaps"] = [gone]
            self.assertTrue(audit()["ok"])
            data["retired_gaps"] = [{**gone, "id": "ur-2"}, {k: v for k, v in gone.items() if k != "tries"}]
            self.assertEqual(len(audit()["errors"]), 2)

    def test_known_source_orders_slots_within_a_subtier_only(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            plan_path, bench = self._make_fixture(pathlib.Path(td))
            data = json.loads(plan_path.read_text(encoding="utf-8"))
            english, urdu = data["tier1"]["languages"]
            known = {"date": "2026-12-23", "url": "https://example.org/a", "evidence": "paired pages"}

            def slot(slot_id: str, **extra: object) -> dict:
                return {"slot_id": slot_id, "title": slot_id, "modality": "type", "script": "Latn", "period": "1900", "strata": [], **extra}

            def pick() -> dict:
                plan_path.write_text(json.dumps(data), encoding="utf-8")
                return bp.pick_next(bp.build_state(plan_path, bench), "tier1")

            # A known source in 1.b does not pass an open 1.a slot without one.
            urdu["slots"][1]["known_source"] = known
            english["slots"].append(slot("en-3"))
            self.assertEqual(pick()["slot_id"], "en-3")

            # Within 1.a it goes first, even in a later language; ties keep plan order.
            data["tier1"]["languages"].insert(1, {
                **english, "id": "la", "name": "Latin",
                "slots": [slot("la-1"), slot("la-2", known_source=known), slot("la-3", known_source=known)],
            })
            nxt = pick()
            self.assertEqual((nxt["slot_id"], nxt["selected_tier"], nxt["rolled_over"]), ("la-2", "1.a", False))
            self.assertEqual(nxt["known_source"], known)
            self.assertIn("https://example.org/a", bp.format_language(bp.build_state(plan_path, bench), "la"))

            # A failed try (with its note deleted) or covering it moves on to the next one.
            latin = data["tier1"]["languages"][1]["slots"]
            del latin[1]["known_source"]
            latin[1]["tries"] = [{"date": "2026-12-23", "reason": "no", "reopen": "yes"}]
            self.assertEqual(pick()["slot_id"], "la-3")
            latin[2]["strata"] = ["E1"]
            self.assertEqual(pick()["slot_id"], "en-3")
            self.assertTrue(bp.audit_plan(plan_path, bench)["ok"])

            latin[1]["known_source"] = {"date": "2026-12-23", "url": " ", "evidence": "x"}
            plan_path.write_text(json.dumps(data), encoding="utf-8")
            self.assertIn("la-2", " ".join(bp.audit_plan(plan_path, bench)["errors"]))

    def test_handed_off_gap_is_held_until_the_lead_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            plan_path, bench = self._make_fixture(tmp)
            leads = tmp / "leads"
            leads.mkdir()
            data = json.loads(plan_path.read_text(encoding="utf-8"))
            slot = data["tier1"]["languages"][1]["slots"][1]
            slot["handed_off"] = ["ur-album", "ur-second"]
            data["tier2"]["top_40_languages"][2]["handed_off"] = ["l3-book"]
            plan_path.write_text(json.dumps(data), encoding="utf-8")

            def lead(name: str, **doc: object) -> None:
                (leads / f"{name}.json").write_text(json.dumps({"id": name, **doc}), encoding="utf-8")

            def state() -> dict:
                return bp.build_state(plan_path, bench, leads)

            lead("ur-album", status="pending", high_confidence_hold=True)
            lead("ur-second", status="dropped")
            lead("l3-book", status="requested", high_confidence_hold=True)
            urdu = state()["tier1"]["languages"][1]
            self.assertEqual((urdu["slots"][1]["status"], urdu["complete"], urdu["covered_slots"]), ("open", False, 1))
            # Owner rule (2026-12-24): pending/requested leads hold ONLY when high-confidence AND >=3 tries.
            self.assertEqual(bp.pick_next(state(), "tier1")["slot_id"], "ur-2")
            self.assertTrue(bp.audit_plan(plan_path, bench, leads)["ok"])

            # Give ur-2 three tries and l3 three tries so high-confidence pending/requested holds activate.
            data = json.loads(plan_path.read_text(encoding="utf-8"))
            note = {"date": "2026-12-24", "reason": "searched", "reopen": "new scans"}
            data["tier1"]["languages"][1]["slots"][1]["tries"] = [note, note, note]
            data["tier2"]["top_40_languages"][2]["tries"] = [note, note, note]
            plan_path.write_text(json.dumps(data), encoding="utf-8")

            # Both the Tier 1 slot and the third Tier 2 language are held, so the fourth is next.
            self.assertEqual(bp.pick_next(state(), "tier1")["language_id"], "l4")
            self.assertIn("temporarily filled: click-through lead ur-album is pending", bp.format_language(state(), "ur"))
            self.assertTrue(bp.audit_plan(plan_path, bench, leads)["ok"])

            for held in (
                {"status": "requested", "high_confidence_hold": True},
                {"status": "downloaded"},
                {"status": "downloaded", "triage": {"bucket": "ready"}},
            ):
                lead("ur-album", **held)
                self.assertNotEqual(bp.pick_next(state(), "tier1").get("slot_id"), "ur-2", held)
            # Low-confidence pending/requested leads do not hold even with >=3 tries.
            for unheld in ({"status": "pending"}, {"status": "requested"}):
                lead("ur-album", **unheld)
                self.assertFalse(state()["tier1"]["languages"][1]["slots"][1].get("held"), unheld)
            # Clear tries back to 0 so unheld slot ur-2 is selected again for over/missing checks.
            data["tier1"]["languages"][1]["slots"][1]["tries"] = []
            plan_path.write_text(json.dumps(data), encoding="utf-8")
            for over in ({"status": "dropped"}, {"status": "rejected"}, {"status": "frozen"},
                         {"status": "downloaded", "triage": {"bucket": "needs_pair"}}):
                lead("ur-album", **over)
                self.assertEqual(bp.pick_next(state(), "tier1")["slot_id"], "ur-2", over)

            # A missing lead must not hold a gap silently.
            (leads / "ur-album.json").unlink()
            self.assertEqual(bp.pick_next(state(), "tier1")["slot_id"], "ur-2")
            self.assertIn("ur-album", " ".join(bp.audit_plan(plan_path, bench, leads)["errors"]))

    def test_next_cloud_eow_prioritizes_weak_gemini_and_skips_scored(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            plan_path, bench = self._make_fixture(pathlib.Path(td))
            state = bp.build_state(plan_path, bench)
            codex_list = bp.next_cloud_eow(state, "codex", limit=10)
            ids = [x["stratum"] for x in codex_list]
            # E1 already scored by Sol -> excluded. N25 (0.04) and N42 (0.41) are weak -> before N10 (0.94).
            self.assertNotIn("E1", ids)
            self.assertEqual(ids[:2], ["N25", "N42"])
            self.assertEqual(ids[2], "N10")

    def test_audit_catches_unmapped_ghost_and_withdrawn(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            plan_path, bench = self._make_fixture(pathlib.Path(td))
            ok_res = bp.audit_plan(plan_path, bench)
            self.assertTrue(ok_res["ok"])

            # Add N70 (withdrawn) to live manifest and a ghost to plan
            with (bench / "manifest-ext-v1.jsonl").open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"stratum": "N70", "language": "Syriac", "script": "Syrc"}) + "\n")
            data = json.loads(plan_path.read_text(encoding="utf-8"))
            data["stratum_assignments"]["GHOST1"] = {"tier": "3", "language_id": "g"}
            plan_path.write_text(json.dumps(data), encoding="utf-8")

            bad_res = bp.audit_plan(plan_path, bench)
            self.assertFalse(bad_res["ok"])
            joined = " ".join(bad_res["errors"])
            self.assertIn("N70", joined)
            self.assertIn("GHOST1", joined)

    def test_live_repo_plan_audit_and_cli_modes(self) -> None:
        res = bp.audit_plan()
        self.assertTrue(res["ok"], f"Live audit failed: {res['errors']}")
        self.assertEqual(res["errors"], [])
        state = bp.build_state()
        pub = bp.public_state(state)
        self.assertFalse(any(k.startswith("_") for k in pub))
        self.assertNotIn("ai_index_hints", pub)
        self.assertEqual(len(state["tier1"]["languages"]), 49)
        self.assertEqual(state["tier2"]["top_40_total"], 40)
        self.assertIn("ArchiveOCRBench Coverage Progress", bp.format_summary(state))
        self.assertIn("Turkish", bp.format_language(state, "tr"))

    def test_ai_index_hints_separate_from_build_state(self) -> None:
        import io
        from contextlib import redirect_stdout

        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            plan_path, bench = self._make_fixture(root)
            targets_path = root / "ai_index_targets.json"
            targets_path.write_text(json.dumps({
                "schema_version": 2,
                "categories": {
                    "2_degraded_microfilm": {
                        "label": "Degraded & Microfilm Sources",
                        "conditional": False,
                        "target_clusters": 15,
                        "normal_minimum": 12,
                        "hard_floor": 10,
                        "eligible_clusters_10plus_pages_capped_by_script": 0,
                        "pending_clusters_10plus_pages": 2,
                        "shortfall_to_target": 15,
                        "shortfall_to_normal_min": 12,
                        "shortfall_to_hard_floor": 10,
                        "meets_difficulty_floors": False,
                        "difficulty_pending_clusters_10plus_pages": 0,
                        "category_status": "below_floor",
                    },
                    "3_tables_ledgers": {
                        "label": "Tables & Ledgers",
                        "conditional": True,
                        "target_clusters": 15,
                        "normal_minimum": 12,
                        "hard_floor": 10,
                        "eligible_clusters_10plus_pages_capped_by_script": 1,
                        "pending_clusters_10plus_pages": 0,
                        "shortfall_to_target": 14,
                        "shortfall_to_normal_min": 11,
                        "shortfall_to_hard_floor": 9,
                        "meets_difficulty_floors": False,
                        "difficulty_pending_clusters_10plus_pages": 1,
                        "category_status": "pilot_pending",
                    },
                },
            }), encoding="utf-8")
            meta_path = root / "strata_index_meta.json"
            meta_path.write_text(json.dumps({
                "clusters": {
                    "A:1": {
                        "page_count": 12,
                        "eligibility": {"status": "eligible"},
                        "convention_flags": {"include_marginalia": True},
                        "convention_flags_status": "verified",
                        "fineweb2_pairs": ["tam_Taml", "eng_Latn"],
                    },
                    "A:2": {
                        "page_count": 12,
                        "eligibility": {"status": "eligible"},
                        "convention_flags": {"include_marginalia": None},
                        "convention_flags_status": "pending_audit",
                        "fineweb2_pairs": ["mfe_Latn", "fra_Latn"],
                    },
                },
            }), encoding="utf-8")

            state = bp.build_state(plan_path, bench)
            self.assertNotIn("ai_index_hints", state)
            self.assertNotIn("ai_index_hints", bp.public_state(state))

            hints = bp.load_ai_index_hints(targets_path, meta_path)
            self.assertIsNotNone(hints)
            assert hints is not None
            self.assertEqual([c["category_id"] for c in hints["categories"]], ["2_degraded_microfilm", "3_tables_ledgers"])
            pg = hints["priority_gaps"]
            self.assertEqual(pg["marginalia_commentaries"]["flagged_clusters"], 1)
            self.assertEqual(pg["marginalia_commentaries"]["pending_audit_clusters"], 1)
            self.assertEqual(pg["mixed_script"]["clusters_total"], 1)
            self.assertEqual(pg["mixed_script"]["bilingual_multi_pair_clusters"], 2)
            self.assertEqual(pg["typed_with_handwritten_edits"]["status"], "tracked")
            self.assertEqual(pg["typed_with_handwritten_edits"]["tagged_clusters"], 0)

            # CLI --next --json keeps pick_next keys and adds sibling ai_index_hints
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = bp.main([
                    "--plan", str(plan_path),
                    "--bench-dir", str(bench),
                    "--ai-targets", str(targets_path),
                    "--ai-meta", str(meta_path),
                    "--next", "tier1",
                    "--json",
                ])
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["slot_id"], "ur-2")
            self.assertIn("ai_index_hints", payload)

            # CLI --next text mode prints JSON pick_next plus separate hints panel
            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                rc2 = bp.main([
                    "--plan", str(plan_path),
                    "--bench-dir", str(bench),
                    "--ai-targets", str(targets_path),
                    "--ai-meta", str(meta_path),
                    "--next", "tier1",
                ])
            self.assertEqual(rc2, 0)
            text = buf2.getvalue()
            self.assertIn("Acquisition Hints", text)
            self.assertIn("degraded/microfilm", text)
            self.assertIn("Tables & Ledgers", text)
            self.assertIn("marginalia/commentaries", text)
            self.assertIn("typed-with-handwritten-edits", text)
            self.assertIn("mixed-script", text)

            # Missing targets file degrades cleanly
            self.assertIsNone(bp.load_ai_index_hints(root / "missing.json", meta_path))

    def test_ready_downloaded_leads_surfaced_first_in_next_and_json(self) -> None:
        import io
        from contextlib import redirect_stdout

        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            plan_path, bench = self._make_fixture(root)
            ct_dir = root / "clickthroughs"
            ct_cache = root / "clickthroughs-cache"
            ct_dir.mkdir()
            ct_cache.mkdir()

            # 1) Ready downloaded lead with local cached file -> INCLUDED
            (ct_dir / "ready-one.json").write_text(json.dumps({
                "id": "ready-one",
                "status": "downloaded",
                "triage_bucket": "ready",
                "stratum": "unassigned",
                "language_script": "Old Nubian (Nubian)",
                "title": "Qasr Ibrim III",
            }), encoding="utf-8")
            (ct_cache / "ready-one").mkdir()
            (ct_cache / "ready-one" / "scan.pdf").write_bytes(b"%PDF-1.4")

            # 2) Downloaded lead marked triage_bucket == "drop" -> EXCLUDED
            (ct_dir / "dropped-one.json").write_text(json.dumps({
                "id": "dropped-one",
                "status": "downloaded",
                "triage_bucket": "drop",
                "stratum": "unassigned",
                "language_script": "Test",
                "title": "Dropped Lead",
            }), encoding="utf-8")
            (ct_cache / "dropped-one").mkdir()
            (ct_cache / "dropped-one" / "scan.pdf").write_bytes(b"%PDF")

            # 3) Downloaded lead already frozen in manifest (E1) -> EXCLUDED
            (ct_dir / "frozen-one.json").write_text(json.dumps({
                "id": "frozen-one",
                "status": "downloaded",
                "stratum": "E1",
                "language_script": "English",
                "title": "Already Frozen",
            }), encoding="utf-8")
            (ct_cache / "frozen-one").mkdir()
            (ct_cache / "frozen-one" / "scan.pdf").write_bytes(b"%PDF")

            # 4) Downloaded lead with NO cached local files -> EXCLUDED
            (ct_dir / "empty-cache.json").write_text(json.dumps({
                "id": "empty-cache",
                "status": "downloaded",
                "stratum": "unassigned",
                "language_script": "Coptic",
                "title": "No Files Yet",
            }), encoding="utf-8")

            # 5) Pending lead with files -> EXCLUDED (not downloaded)
            (ct_dir / "pending-one.json").write_text(json.dumps({
                "id": "pending-one",
                "status": "pending",
                "stratum": "unassigned",
                "language_script": "Greek",
                "title": "Pending",
            }), encoding="utf-8")

            # --next tier1 --json includes ready_downloaded_leads
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = bp.main([
                    "--plan", str(plan_path),
                    "--bench-dir", str(bench),
                    "--ai-targets", str(root / "missing-targets.json"),
                    "--clickthroughs-dir", str(ct_dir),
                    "--clickthroughs-cache", str(ct_cache),
                    "--next", "tier1",
                    "--json",
                ])
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual([l["id"] for l in payload["ready_downloaded_leads"]], ["ready-one"])
            self.assertEqual(payload["ready_downloaded_leads"][0]["cached_files_count"], 1)

            # --next tier1 text mode surfaces ready leads prominently at the TOP before pick_next JSON
            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                rc2 = bp.main([
                    "--plan", str(plan_path),
                    "--bench-dir", str(bench),
                    "--ai-targets", str(root / "missing-targets.json"),
                    "--clickthroughs-dir", str(ct_dir),
                    "--clickthroughs-cache", str(ct_cache),
                    "--next", "tier1",
                ])
            self.assertEqual(rc2, 0)
            text = buf2.getvalue()
            self.assertTrue(text.startswith("Ready Downloaded Click-Through Leads"))
            self.assertLess(text.index("ready-one"), text.index('"slot_id"'))

    def test_needs_pair_leads_are_not_listed_as_ready(self) -> None:
        ready = {"id": "ready-one", "triage_bucket": "ready", "cached_files_count": 1, "cache_dir": "d"}
        blocked = {"id": "pair-one", "triage_bucket": "needs_pair", "cached_files_count": 1, "cache_dir": "d"}

        only_blocked = bp.format_ready_downloaded_leads([blocked])
        self.assertNotIn("Ready Downloaded", only_blocked)
        self.assertIn("pair-one", only_blocked)

        mixed = bp.format_ready_downloaded_leads([ready, blocked])
        self.assertIn("(1 ready locally", mixed)
        self.assertNotIn("- pair-one", mixed)
        self.assertIn("not ready): pair-one", mixed)

    def test_requested_leads_are_listed_and_go_overdue(self) -> None:
        def lead(name: str, status: str, **req: object) -> None:
            (root / f"{name}.json").write_text(json.dumps(
                {"id": name, "status": status, "language_script": "X", "request": req}), encoding="utf-8")

        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            lead("dated", "requested", numbers=["1"], route="stanford-scan", placed="2026-12-22", expected="2027-01-05")
            lead("undated", "requested", numbers=["2", "3"], route="interlibrary-scan", placed="2026-12-22", expected=None)
            lead("no-record", "requested")
            lead("open", "pending")
            day = bp.datetime.date
            late = lambda d: {x["id"] for x in bp.load_requested_leads(root, today=d) if x["overdue"]}  # noqa: E731
            self.assertEqual(late(day(2027, 1, 21)), {"no-record"})
            self.assertEqual(late(day(2027, 1, 22)), {"no-record", "undated"})
            self.assertEqual(late(day(2027, 2, 5)), {"no-record", "undated", "dated"})
            text = bp.format_requested_leads(bp.load_requested_leads(root, today=day(2027, 1, 1)))
            self.assertIn("(3; do not hunt", text)
            self.assertIn("#2, #3; no delivery date)", text)
            self.assertNotIn("open", text)

    def test_live_requested_leads_carry_a_complete_request(self) -> None:
        for path in bp.DEFAULT_CLICKTHROUGHS_DIR.glob("*.json"):
            doc = json.loads(path.read_text(encoding="utf-8"))
            if doc.get("status") == "requested":
                req = doc.get("request") or {}
                self.assertTrue(req.get("numbers") and req.get("route") and req.get("placed"), path.name)

    def test_off_list_finds_are_recorded_shown_audited_and_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            plan, bench = self._make_fixture(root)
            finds = root / "off-list-finds.jsonl"
            fields = {k: "x" for k in (*bp.FIND_FIELDS, *bp.FIND_TESTS)} | {"url": "https://example.org/a", "what": "Free source"}

            def run(*args: str) -> str:
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    bp.main(["--plan", str(plan), "--bench-dir", str(bench), "--finds-file", str(finds),
                             "--clickthroughs-dir", str(root), "--clickthroughs-cache", str(root), *args])
                return out.getvalue()

            before = json.loads(run("--next", "tier1", "--json"))
            find_id = run("--record-find", json.dumps(fields)).strip()
            run("--record-find", json.dumps(fields | {"url": "https://example.org/b", "what": "Capped source",
                                                      "blocked_by": "print cap"}))
            after = json.loads(run("--next", "tier1", "--json"))
            self.assertEqual([f["id"] for f in after.pop("off_list_finds")], [find_id])
            before.pop("off_list_finds")
            self.assertEqual(before, after)  # finds never change which gap is offered
            text = run("--next", "tier1")
            self.assertIn("Free source", text)
            self.assertNotIn("Capped source", text)
            self.assertIn("Capped source", run("--finds"))
            with self.assertRaises(SystemExit):
                bp.record_find(finds, fields, "2026-12-24")  # same URL twice
            with self.assertRaises(SystemExit):
                bp.record_find(finds, {"url": "https://example.org/c"}, "2026-12-24")

            def find_errors() -> list[str]:
                res = bp.audit_plan(plan, bench, root, finds)
                return [e for e in res["errors"] if e.startswith("Find ")]

            self.assertEqual(find_errors(), [])
            saved = finds.read_text(encoding="utf-8")
            for key in bp.FIND_TESTS:  # an open find must answer all three tests of a good find
                with self.assertRaises(SystemExit):
                    bp.record_find(finds, fields | {"url": "https://example.org/d", key: " "}, "2026-12-24")
                rows = bp.load_finds(finds)
                del rows[0][key]
                bp._write_finds(finds, rows)
                self.assertEqual(len(find_errors()), 1, key)
                finds.write_text(saved, encoding="utf-8")
            with self.assertRaises(SystemExit):
                bp.close_find(finds, find_id, "frozen", "", "")
            with self.assertRaises(SystemExit):
                bp.close_find(finds, find_id, "rejected", "", "")
            bp.close_find(finds, find_id, "frozen", "", "N999")
            self.assertEqual(len(find_errors()), 1)  # not a live stratum
            bp.close_find(finds, find_id, "frozen", "", "N10")
            self.assertEqual(find_errors(), [])

    def test_compute_effective_weights_all_regimes(self) -> None:
        note = {"date": "2026-12-24", "reason": "searched", "reopen": "new scans"}

        def make_plan_with_state(
            tmp: pathlib.Path,
            *,
            t1_tries: int | None,
            t2_tries: int | None,
        ) -> tuple[pathlib.Path, pathlib.Path]:
            plan_path, bench = self._make_fixture(tmp)
            data = json.loads(plan_path.read_text(encoding="utf-8"))
            # Configure Tier 1 open slot ur-2
            ur2 = data["tier1"]["languages"][1]["slots"][1]
            if t1_tries is None:
                ur2["strata"] = ["N10"]
            elif t1_tries > 0:
                ur2["tries"] = [note] * t1_tries
            # Configure all open Tier 2 entries
            for key in ("top_40_languages", "un_national_languages"):
                for entry in data["tier2"][key]:
                    if entry.get("tier1_ref") or entry.get("strata"):
                        continue
                    if t2_tries is None:
                        entry["strata"] = ["N25"]
                    elif t2_tries > 0:
                        entry["tries"] = [note] * t2_tries
            plan_path.write_text(json.dumps(data), encoding="utf-8")
            return plan_path, bench

        cases = [
            ("all_active_0_tries", 0, 0, {"tier1": 0.7, "tier2": 0.05, "tier3": 0.05, "tier4": 0.2}),
            ("t2_exhausted_t1_0", 0, None, {"tier1": 0.7, "tier2": 0.0, "tier3": 0.05, "tier4": 0.25}),
            ("t2_exhausted_t1_1_no_taper", 1, None, {"tier1": 0.7, "tier2": 0.0, "tier3": 0.05, "tier4": 0.25}),
            ("t2_exhausted_t1_2_no_taper", 2, None, {"tier1": 0.7, "tier2": 0.0, "tier3": 0.05, "tier4": 0.25}),
            ("t1_1_t2_0_no_taper", 1, 0, {"tier1": 0.7, "tier2": 0.05, "tier3": 0.05, "tier4": 0.2}),
            ("t1_exhausted_t2_0", None, 0, {"tier1": 0.0, "tier2": 0.05, "tier3": 0.05, "tier4": 0.9}),
            ("both_exhausted", None, None, {"tier1": 0.0, "tier2": 0.0, "tier3": 0.05, "tier4": 0.95}),
            ("t1_tried_out_t2_tried_out", 3, 3, {"tier1": 0.0, "tier2": 0.0, "tier3": 0.05, "tier4": 0.95}),
        ]
        for label, t1_tries, t2_tries, expected in cases:
            with self.subTest(label), tempfile.TemporaryDirectory() as td:
                plan_path, bench = make_plan_with_state(pathlib.Path(td), t1_tries=t1_tries, t2_tries=t2_tries)
                state = bp.build_state(plan_path, bench)
                res = bp.compute_effective_weights(state)
                self.assertEqual(res["effective_weights"], expected, label)
                self.assertAlmostEqual(sum(res["effective_weights"].values()), 1.0, places=4)
                self.assertTrue(res["reasons"])

    def test_effort_controller_legacy_mapping_claims_and_leases(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            plan_path, bench = self._make_fixture(root)
            data = json.loads(plan_path.read_text(encoding="utf-8"))
            # Add 5 distinct Tier 1 open slots and exhaust Tier 2 so effective weights = 85/0/15
            en_slots = data["tier1"]["languages"][0]["slots"]
            for idx in range(3, 8):
                en_slots.append({
                    "slot_id": f"en-open-{idx}",
                    "title": f"Open {idx}",
                    "modality": "handwriting",
                    "script": "Latn",
                    "period": "18c",
                    "strata": [],
                    "lead": f"lead {idx}",
                })
            for key in ("top_40_languages", "un_national_languages"):
                for entry in data["tier2"][key]:
                    if not entry.get("tier1_ref") and not entry.get("strata"):
                        entry["strata"] = ["N25"]
            plan_path.write_text(json.dumps(data), encoding="utf-8")

            state_dir = root / "state"
            state_dir.mkdir()
            ledger = state_dir / "ledger.jsonl"
            effort_log = state_dir / "bench-expand-effort.jsonl"
            leases_dir = state_dir / "bench-gap-claims"

            now = 1800000000.0
            # Legacy ledger heavily skewed to Tier 3 -> next claim must steer to Tier 1
            _write_jsonl(ledger, [
                {"item": "W52.bench-expand-strata-africa", "started": now - 7200, "duration": 3600.0},
                {"item": "W52.bench-expand-strata-ancient", "started": now - 6000, "duration": 1800.0},
                {"item": "W52.bench-expand-depth", "started": now - 5000, "duration": 600.0},
                # Outside 48h window -> ignored
                {"item": "W52.bench-expand-depth", "started": now - 60 * 3600, "duration": 9999.0},
            ])
            state = bp.build_state(plan_path, bench)
            effort = bp.measure_recent_effort(
                ledger_path=ledger,
                effort_log_path=effort_log,
                leases_dir=leases_dir,
                state_dir=state_dir,
                window_hours=48,
                now=now,
            )
            self.assertEqual(effort["sessions"], {"tier1": 1, "tier2": 1, "tier3": 1, "tier4": 0})
            self.assertAlmostEqual(effort["completed_hours"]["tier1"], 600.0 / 3600.0, places=3)
            self.assertAlmostEqual(effort["completed_hours"]["tier2"], 0.5, places=3)
            self.assertAlmostEqual(effort["completed_hours"]["tier3"], 1.0, places=3)

            # --next auto previews Tier 1 WITHOUT creating a lease or effort log
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = bp.main([
                    "--plan", str(plan_path),
                    "--bench-dir", str(bench),
                    "--state-dir", str(state_dir),
                    "--clickthroughs-dir", str(root / "no-ct"),
                    "--clickthroughs-cache", str(root / "no-cache"),
                    "--finds-file", str(root / "no-finds.jsonl"),
                    "--ai-targets", str(root / "no-ai.json"),
                    "--next", "auto",
                    "--json",
                ])
            self.assertEqual(rc, 0)
            preview = json.loads(buf.getvalue())
            self.assertEqual(preview["chosen_tier"], "tier1")
            self.assertEqual(preview["slot_id"], "en-open-3")
            self.assertFalse(leases_dir.exists())
            self.assertFalse(effort_log.exists())

            # Clear ledger -> 5 concurrent workers converge to 85/15 (4 Tier 1 + 1 Tier 3) with 5 distinct gaps
            ledger.unlink()
            claims = []
            for i in range(1, 6):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    rc = bp.main([
                        "--plan", str(plan_path),
                        "--bench-dir", str(bench),
                        "--state-dir", str(state_dir),
                        "--clickthroughs-dir", str(root / "no-ct"),
                        "--clickthroughs-cache", str(root / "no-cache"),
                        "--finds-file", str(root / "no-finds.jsonl"),
                        "--ai-targets", str(root / "no-ai.json"),
                        "--claim", f"W52.bench-expand-acquire-{i}",
                        "--json",
                    ])
                self.assertEqual(rc, 0)
                claims.append(json.loads(out.getvalue()))

            gap_ids = [c["gap_id"] for c in claims]
            self.assertEqual(len(set(gap_ids)), 5, f"Expected 5 distinct gaps, got {gap_ids}")
            tier_counts = bp.collections.Counter(c["chosen_tier"] for c in claims)
            self.assertEqual(tier_counts, {"tier1": 3, "tier4": 1, "tier3": 1})

            # Same worker re-claiming replaces its own prior lease
            old_w1_gap = claims[0]["gap_id"]
            reclaimed = bp.claim_next(
                state,
                "W52.bench-expand-acquire-1",
                state_dir=state_dir,
            )
            active_after = bp.load_active_leases(state_dir=state_dir)
            w1_leases = [l for l in active_after if l["worker_tag"] == "W52.bench-expand-acquire-1"]
            self.assertEqual(len(w1_leases), 1)
            self.assertEqual(w1_leases[0]["gap_id"], reclaimed["gap_id"])
            self.assertEqual(len(active_after), 5)
            self.assertEqual(old_w1_gap, "en-open-3")

            # --release-lease removes lease cleanly
            out_rel = io.StringIO()
            with contextlib.redirect_stdout(out_rel):
                rc_rel = bp.main([
                    "--state-dir", str(state_dir),
                    "--release-lease", "W52.bench-expand-acquire-1",
                    "--json",
                ])
            self.assertEqual(rc_rel, 0)
            rel_payload = json.loads(out_rel.getvalue())
            self.assertEqual(rel_payload["released"], [reclaimed["gap_id"]])
            self.assertEqual(len(bp.load_active_leases(state_dir=state_dir)), 4)

            # --effort-status works in both JSON and text mode
            out_es_json = io.StringIO()
            with contextlib.redirect_stdout(out_es_json):
                rc_es = bp.main([
                    "--plan", str(plan_path),
                    "--bench-dir", str(bench),
                    "--state-dir", str(state_dir),
                    "--clickthroughs-dir", str(root / "no-ct"),
                    "--effort-status",
                    "--json",
                ])
            self.assertEqual(rc_es, 0)
            es_data = json.loads(out_es_json.getvalue())
            self.assertEqual(es_data["effective_weights"], {"tier1": 0.7, "tier2": 0.0, "tier3": 0.05, "tier4": 0.25})
            self.assertEqual(len(es_data["active_leases"]), 4)

            out_es_txt = io.StringIO()
            with contextlib.redirect_stdout(out_es_txt):
                bp.main([
                    "--plan", str(plan_path),
                    "--bench-dir", str(bench),
                    "--state-dir", str(state_dir),
                    "--clickthroughs-dir", str(root / "no-ct"),
                    "--effort-status",
                ])
            self.assertIn("Bench-Expand Effort Controller", out_es_txt.getvalue())
            self.assertIn("Active leases (4)", out_es_txt.getvalue())

    def test_stale_leases_and_unified_pool_effort_attribution(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            plan_path, bench = self._make_fixture(root)
            state = bp.build_state(plan_path, bench)
            state_dir = root / "state"
            claims_dir = state_dir / "claims"
            claims_dir.mkdir(parents=True)
            (claims_dir / "W52.bench-expand-acquire-live").mkdir()

            t0 = 1800000000.0
            bp.claim_next(state, "W52.bench-expand-acquire-live", state_dir=state_dir, ttl_seconds=600, now=t0)
            bp.claim_next(state, "W52.bench-expand-acquire-dead", state_dir=state_dir, ttl_seconds=600, now=t0)
            bp.claim_next(state, "W52.bench-expand-acquire-short", state_dir=state_dir, ttl_seconds=30, now=t0)

            # At t0 + 40s: short expired by TTL; dead is <=60s so still alive; live is alive
            active_40 = bp.load_active_leases(state_dir=state_dir, now=t0 + 40.0, prune=True)
            self.assertEqual(
                {l["worker_tag"] for l in active_40},
                {"W52.bench-expand-acquire-live", "W52.bench-expand-acquire-dead"},
            )

            # At t0 + 90s: dead has no engine claim dir and age > 60s -> pruned automatically
            active_90 = bp.load_active_leases(state_dir=state_dir, now=t0 + 90.0, prune=True)
            self.assertEqual([l["worker_tag"] for l in active_90], ["W52.bench-expand-acquire-live"])

            # Unified-pool session in ledger uses actual timestamp spans between claims:
            # [t0, t0+500] -> 500s tier1; [t0+500, t0+1800] -> 1300s tier3
            ledger = state_dir / "ledger.jsonl"
            effort_log = state_dir / "bench-expand-effort.jsonl"
            _write_jsonl(effort_log, [
                {"ts": t0 + 10.0, "worker_tag": "W52.bench-expand-acquire-1", "tier": "tier1", "selected_tier": "1.a", "gap_id": "g1"},
                {"ts": t0 + 500.0, "worker_tag": "W52.bench-expand-acquire-1", "tier": "tier3", "selected_tier": "3", "gap_id": "tier3:Oceania"},
            ])
            _write_jsonl(ledger, [
                {"item": "W52.bench-expand-acquire-1", "started": t0, "duration": 1800.0},
            ])
            bp.release_lease("W52.bench-expand-acquire-live", state_dir=state_dir)
            eff = bp.measure_recent_effort(state_dir=state_dir, window_hours=48, now=t0 + 2000.0)
            self.assertAlmostEqual(eff["completed_hours"]["tier1"], 500.0 / 3600.0, places=4)
            self.assertAlmostEqual(eff["completed_hours"]["tier3"], 1300.0 / 3600.0, places=4)
            self.assertAlmostEqual(eff["actual_shares"]["tier1"], 500.0 / 1800.0, places=4)
            self.assertAlmostEqual(eff["actual_shares"]["tier3"], 1300.0 / 1800.0, places=4)

    def test_substitute_gap_guardrails_and_from_find(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            plan_path, bench = self._make_fixture(root)
            finds_path = root / "off-list-finds.jsonl"
            note = {"date": "2026-12-24", "reason": "no open scans", "reopen": "new collection"}

            # 1) Refuses when old slot has < 3 tries
            with self.assertRaises(SystemExit):
                bp.substitute_gap(
                    plan_path, bench, finds_path, "ur-2",
                    new_slot_id="ur-hw-letters", title="Urdu personal letters",
                    modality="handwriting", script="Aran", period="19c",
                    lead="https://example.org/ur-letters",
                    distinct_from="Cursive personal letters vs print",
                    reason="3 tries exhausted", today="2026-12-24",
                )

            # Give ur-2 three tries (modality=handwriting) and add a tried-out type slot on en
            data = json.loads(plan_path.read_text(encoding="utf-8"))
            data["tier1"]["languages"][1]["slots"][1]["tries"] = [note, note, note]
            data["tier1"]["languages"][0]["slots"].append({
                "slot_id": "en-type-old", "title": "Old Type", "modality": "type",
                "script": "Latn", "period": "19c", "strata": [], "tries": [note, note, note],
            })
            plan_path.write_text(json.dumps(data), encoding="utf-8")

            # 2) Refuses handwriting -> type downgrade
            with self.assertRaises(SystemExit):
                bp.substitute_gap(
                    plan_path, bench, finds_path, "ur-2",
                    new_slot_id="ur-type-news", title="Urdu newspaper",
                    modality="type", script="Aran", period="19c",
                    lead="https://example.org/ur-news",
                    distinct_from="Degraded 19c newspaper",
                    reason="no handwriting scans", today="2026-12-24",
                )

            # 3) Refuses missing distinct_from or invalid slot id or duplicate active slot id
            with self.assertRaises(SystemExit):
                bp.substitute_gap(
                    plan_path, bench, finds_path, "ur-2",
                    new_slot_id="ur-hw-letters", title="Urdu letters",
                    modality="handwriting", script="Aran", period="19c",
                    lead="https://example.org/ur", distinct_from=" ",
                    reason="parked", today="2026-12-24",
                )
            with self.assertRaises(SystemExit):
                bp.substitute_gap(
                    plan_path, bench, finds_path, "ur-2",
                    new_slot_id="ur-1", title="Urdu letters",
                    modality="handwriting", script="Aran", period="19c",
                    lead="https://example.org/ur", distinct_from="Cursive letters",
                    reason="parked", today="2026-12-24",
                )

            # 4) Record one open find and one blocked find; blocked find must be refused
            base_find = {k: "x" for k in (*bp.FIND_FIELDS, *bp.FIND_TESTS)}
            open_fid = bp.record_find(finds_path, base_find | {"url": "https://example.org/open-hw"}, "2026-12-24")
            blocked_fid = bp.record_find(
                finds_path,
                base_find | {"url": "https://example.org/blocked-hw", "blocked_by": "owner hold"},
                "2026-12-24",
            )
            with self.assertRaises(SystemExit):
                bp.substitute_gap(
                    plan_path, bench, finds_path, "ur-2",
                    new_slot_id="ur-hw-letters", title="Urdu letters",
                    modality="handwriting", script="Aran", period="19c",
                    lead="https://example.org/blocked-hw", distinct_from="Cursive shikasta letters",
                    reason="parked", from_find=blocked_fid, today="2026-12-24",
                )

            # 5) Succeeds with --from-find via CLI, keeps slot count identical, archives retired_gaps, passes audit
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = bp.main([
                    "--plan", str(plan_path),
                    "--bench-dir", str(bench),
                    "--finds-file", str(finds_path),
                    "--clickthroughs-dir", str(root / "no-ct"),
                    "--substitute-gap", "ur-2",
                    "--new-slot-id", "ur-hw-letters",
                    "--title", "Urdu shikasta letters",
                    "--modality", "handwriting",
                    "--script", "Aran",
                    "--period", "19c",
                    "--lead", "https://example.org/open-hw",
                    "--distinct-from", "Cursive shikasta correspondence vs lithograph print",
                    "--reason", "3 tries found no open scans for original ur-2",
                    "--from-find", open_fid,
                    "--json",
                ])
            self.assertEqual(rc, 0)
            res = json.loads(out.getvalue())
            self.assertEqual(res["retired_id"], "ur-2")
            self.assertEqual(res["new_slot_id"], "ur-hw-letters")
            self.assertEqual(res["slot_count"], 2)
            self.assertEqual(res["source_find"], open_fid)
            self.assertTrue(bp.audit_plan(plan_path, bench, root / "no-ct", finds_path)["ok"])

            updated = json.loads(plan_path.read_text(encoding="utf-8"))
            ur_slots = updated["tier1"]["languages"][1]["slots"]
            self.assertEqual([s["slot_id"] for s in ur_slots], ["ur-1", "ur-hw-letters"])
            self.assertEqual(ur_slots[1]["source_find"], open_fid)
            self.assertEqual(len(updated["retired_gaps"]), 1)
            self.assertEqual(updated["retired_gaps"][0]["id"], "ur-2")
            self.assertEqual(updated["retired_gaps"][0]["replaced_by"], "ur-hw-letters")
            self.assertEqual(len(updated["retired_gaps"][0]["tries"]), 3)
            # Find remains open until actually frozen
            finds_after = bp.load_finds(finds_path)
            self.assertEqual([f for f in finds_after if f["id"] == open_fid][0]["status"], "open")

            # 6) Refuses reusing a retired slot id
            with self.assertRaises(SystemExit):
                bp.substitute_gap(
                    plan_path, bench, finds_path, "en-type-old",
                    new_slot_id="ur-2", title="Reused",
                    modality="type", script="Latn", period="18c",
                    lead="https://example.org/x", distinct_from="Degraded 18c microfilm newspaper",
                    reason="parked", today="2026-12-24",
                )

            # 7) Structural saturation check: en's covered type slot en-1 (Latn, 1650) has Gemini NES 0.99 (>=0.94).
            # Refuses same (type, Latn, 1650) even when --distinct-from contains keywords like "script" / "period" / "microfilm"!
            with self.assertRaises(SystemExit):
                bp.substitute_gap(
                    plan_path, bench, finds_path, "en-type-old",
                    new_slot_id="en-type-dup-sat", title="Another 1650 Book",
                    modality="type", script="Latn", period="1650",
                    lead="https://example.org/x",
                    distinct_from="Claims distinct script, degraded microfilm newspaper, and earlier period",
                    reason="parked", today="2026-12-24",
                )
            # Succeeds when format_note concretely differs even with same (Latn, 1650)
            ok_fmt = bp.substitute_gap(
                plan_path, bench, finds_path, "en-type-old",
                new_slot_id="en-type-microfilm-1650", title="Degraded 1650 microfilm broadside",
                modality="type", script="Latn", period="1650",
                format_note="microfilm broadside",
                lead="https://example.org/en-1650-mf",
                distinct_from="Degraded microfilm broadside vs clean letterpress",
                reason="parked", today="2026-12-24",
            )
            self.assertTrue(ok_fmt["audit_ok"])
            updated_en = json.loads(plan_path.read_text(encoding="utf-8"))["tier1"]["languages"][0]["slots"]
            self.assertEqual(updated_en[-1]["format_note"], "microfilm broadside")

    def test_regression_plan_lock_in_record_try_and_substitute_gap(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            plan_path, bench = self._make_fixture(root)
            lock_path = plan_path.parent / f".{plan_path.name}.lock"

            # Hold the plan lock in main thread; verify record_try blocks until unlocked
            events: list[str] = []
            started = threading.Event()

            def run_record() -> None:
                started.set()
                bp.record_try(plan_path, "ur-2", "searched", "new scans", "2026-12-24")
                events.append("record_done")

            with lock_path.open("a+", encoding="utf-8") as fh:
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
                t = threading.Thread(target=run_record)
                t.start()
                started.wait(timeout=2.0)
                time.sleep(0.08)
                self.assertEqual(events, [], "record_try must block while plan lock is held")
                events.append("unlocking")
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
                t.join(timeout=2.0)
            self.assertEqual(events, ["unlocking", "record_done"])

            # Give ur-2 3 tries total, then verify substitute_gap also blocks on the same plan lock
            bp.record_try(plan_path, "ur-2", "searched 2", "new scans", "2026-12-24")
            bp.record_try(plan_path, "ur-2", "searched 3", "new scans", "2026-12-24")
            sub_events: list[str] = []
            sub_started = threading.Event()

            def run_sub() -> None:
                sub_started.set()
                bp.substitute_gap(
                    plan_path, bench, root / "no-finds.jsonl", "ur-2",
                    new_slot_id="ur-hw-locked", title="Urdu locked hw",
                    modality="handwriting", script="Aran", period="19c",
                    lead="https://example.org/ur", distinct_from="Cursive letters",
                    reason="parked", today="2026-12-24", clickthroughs_dir=root / "no-ct",
                )
                sub_events.append("sub_done")

            with lock_path.open("a+", encoding="utf-8") as fh:
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
                t2 = threading.Thread(target=run_sub)
                t2.start()
                sub_started.wait(timeout=2.0)
                time.sleep(0.08)
                self.assertEqual(sub_events, [], "substitute_gap must block while plan lock is held")
                sub_events.append("unlocking")
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
                t2.join(timeout=2.0)
            self.assertEqual(sub_events, ["unlocking", "sub_done"])
            self.assertTrue(bp.audit_plan(plan_path, bench, root / "no-ct")["ok"])

    def test_regression_claim_next_rebuilds_state_inside_lease_lock(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            plan_path, bench = self._make_fixture(root)
            state_dir = root / "state"
            leases_dir = state_dir / "bench-gap-claims"
            leases_dir.mkdir(parents=True)
            lock_path = leases_dir / ".lock"

            result: dict[str, object] = {}
            started = threading.Event()

            def run_claim() -> None:
                started.set()
                result["claimed"] = bp.claim_next(
                    None,
                    "W52.bench-expand-acquire-1",
                    plan_path=plan_path,
                    bench_dir=bench,
                    clickthroughs_dir=root / "no-ct",
                    state_dir=state_dir,
                )

            # Hold lease lock while worker waits to claim; fill ur-2 before releasing the lock
            with lock_path.open("a+", encoding="utf-8") as fh:
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
                t = threading.Thread(target=run_claim)
                t.start()
                started.wait(timeout=2.0)
                time.sleep(0.08)
                data = json.loads(plan_path.read_text(encoding="utf-8"))
                data["tier1"]["languages"][1]["slots"][1]["strata"] = ["N10"]
                plan_path.write_text(json.dumps(data), encoding="utf-8")
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
                t.join(timeout=2.0)

            claimed = result["claimed"]
            assert isinstance(claimed, dict)
            # Because state was rebuilt INSIDE the lease lock, ur-2 is already covered and cannot be leased!
            # With Tier 1 exhausted, its 70% spills over to Tier 4 (90% effective weight).
            self.assertNotEqual(claimed.get("gap_id"), "ur-2")
            self.assertEqual(claimed.get("chosen_tier"), "tier4")

    def test_regression_no_duplicate_tier3_lease_and_no_unclaimed_work(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            plan_path, bench = self._make_fixture(root)
            data = json.loads(plan_path.read_text(encoding="utf-8"))
            # Exhaust Tier 2; keep 1 open Tier 1 slot (ur-2), 2 Tier 3 priority regions, and 1 Tier 4 track
            for key in ("top_40_languages", "un_national_languages"):
                for entry in data["tier2"][key]:
                    if not entry.get("tier1_ref") and not entry.get("strata"):
                        entry["strata"] = ["N25"]
            data["tier4"] = {"tracks": [{"id": "tables-ledgers", "title": "Tables", "lead": "Tables"}], "track_tries": {}}
            plan_path.write_text(json.dumps(data), encoding="utf-8")

            state_dir = root / "state"
            effort_log = state_dir / "bench-expand-effort.jsonl"
            t0 = 1800000000.0
            c1 = bp.claim_next(None, "W52.bench-expand-acquire-1", plan_path=plan_path, bench_dir=bench, clickthroughs_dir=root / "no-ct", state_dir=state_dir, now=t0)
            c2 = bp.claim_next(None, "W52.bench-expand-acquire-2", plan_path=plan_path, bench_dir=bench, clickthroughs_dir=root / "no-ct", state_dir=state_dir, now=t0 + 1)
            c3 = bp.claim_next(None, "W52.bench-expand-acquire-3", plan_path=plan_path, bench_dir=bench, clickthroughs_dir=root / "no-ct", state_dir=state_dir, now=t0 + 2)
            c4 = bp.claim_next(None, "W52.bench-expand-acquire-4", plan_path=plan_path, bench_dir=bench, clickthroughs_dir=root / "no-ct", state_dir=state_dir, now=t0 + 3)
            self.assertEqual(
                {c1["gap_id"], c2["gap_id"], c3["gap_id"], c4["gap_id"]},
                {"ur-2", "tier4:tables-ledgers", "tier3:Sub-Saharan Africa", "tier3:North America"},
            )

            log_lines_before = effort_log.read_text(encoding="utf-8").splitlines()
            leases_before = bp.load_active_leases(state_dir=state_dir, now=t0 + 4)
            self.assertEqual(len(leases_before), 4)

            # 5th worker: all Tier 1 gaps, Tier 3 priority regions, and Tier 4 tracks are leased -> structured no_unclaimed_work
            c5 = bp.claim_next(None, "W52.bench-expand-acquire-5", plan_path=plan_path, bench_dir=bench, clickthroughs_dir=root / "no-ct", state_dir=state_dir, now=t0 + 4)
            self.assertTrue(c5.get("no_unclaimed_work"))
            self.assertIsNone(c5.get("selected_tier"))
            self.assertIn("effort_status", c5)
            self.assertNotIn("lease", c5)
            # No duplicate lease created and no line appended to effort_log
            self.assertEqual(len(bp.load_active_leases(state_dir=state_dir, now=t0 + 4)), 4)
            self.assertEqual(effort_log.read_text(encoding="utf-8").splitlines(), log_lines_before)

    def test_regression_substitute_gap_refuses_held_and_known_source(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            plan_path, bench = self._make_fixture(root)
            leads_dir = root / "leads"
            leads_dir.mkdir()
            (leads_dir / "ur-pending.json").write_text(
                json.dumps({"id": "ur-pending", "status": "pending", "high_confidence_hold": True}),
                encoding="utf-8",
            )

            note = {"date": "2026-12-24", "reason": "searched", "reopen": "new scans"}
            data = json.loads(plan_path.read_text(encoding="utf-8"))
            data["tier1"]["languages"][1]["slots"][1]["tries"] = [note, note, note]
            data["tier1"]["languages"][1]["slots"][1]["handed_off"] = ["ur-pending"]
            plan_path.write_text(json.dumps(data), encoding="utf-8")

            # Refused while held on pending clickthrough lead
            with self.assertRaises(SystemExit) as ctx_held:
                bp.substitute_gap(
                    plan_path, bench, root / "no-finds.jsonl", "ur-2",
                    new_slot_id="ur-hw-sub", title="Urdu sub",
                    modality="handwriting", script="Aran", period="19c",
                    lead="https://example.org/ur", distinct_from="Cursive letters",
                    reason="parked", today="2026-12-24", clickthroughs_dir=leads_dir,
                )
            self.assertIn("held", str(ctx_held.exception).lower())

            # Drop hold, add known_source -> still refused because known_source resets effective tries to 0
            (leads_dir / "ur-pending.json").write_text(json.dumps({"id": "ur-pending", "status": "dropped"}), encoding="utf-8")
            data["tier1"]["languages"][1]["slots"][1]["known_source"] = {
                "date": "2026-12-24", "url": "https://example.org/found", "evidence": "verified scans",
            }
            plan_path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(SystemExit) as ctx_ks:
                bp.substitute_gap(
                    plan_path, bench, root / "no-finds.jsonl", "ur-2",
                    new_slot_id="ur-hw-sub", title="Urdu sub",
                    modality="handwriting", script="Aran", period="19c",
                    lead="https://example.org/ur", distinct_from="Cursive letters",
                    reason="parked", today="2026-12-24", clickthroughs_dir=leads_dir,
                )
            self.assertIn("known_source", str(ctx_ks.exception))

    def test_regression_effort_attribution_no_double_count_overlap_and_no_60_cap(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            state_dir = root / "state"
            state_dir.mkdir()
            ledger = state_dir / "ledger.jsonl"
            effort_log = state_dir / "bench-expand-effort.jsonl"

            # 1) Consecutive runs separated by 5s: claim at 1495 inside Run 1 MUST NOT bleed into Run 2,
            #    while claim at 1502 (3s before Run 2, outside Run 1) IS attributed to Run 2.
            _write_jsonl(effort_log, [
                {"ts": 1005.0, "worker_tag": "W52.bench-expand-acquire-1", "tier": "tier1", "selected_tier": "1.a", "gap_id": "g1"},
                {"ts": 1495.0, "worker_tag": "W52.bench-expand-acquire-1", "tier": "tier3", "selected_tier": "3", "gap_id": "tier3:Africa"},
                {"ts": 1502.0, "worker_tag": "W52.bench-expand-acquire-1", "tier": "tier2", "selected_tier": "2", "gap_id": "tier2:fi"},
            ])
            _write_jsonl(ledger, [
                {"item": "W52.bench-expand-acquire-1", "started": 1000.0, "duration": 500.0},
                {"item": "W52.bench-expand-acquire-1", "started": 1505.0, "duration": 495.0},
            ])
            eff = bp.measure_recent_effort(state_dir=state_dir, window_hours=48, now=2100.0)
            # Run 1 [1000, 1500]: tier1 gets [1000, 1495]=495s, tier3 gets [1495, 1500]=5s
            # Run 2 [1505, 2000]: tier2 gets [1505, 2000]=495s (no bleed from 1495!)
            self.assertAlmostEqual(eff["completed_hours"]["tier1"], 495.0 / 3600.0, places=4)
            self.assertAlmostEqual(eff["completed_hours"]["tier3"], 5.0 / 3600.0, places=4)
            self.assertAlmostEqual(eff["completed_hours"]["tier2"], 495.0 / 3600.0, places=4)

            # 2) Exact run_id match takes precedence
            _write_jsonl(effort_log, [
                {"ts": 1000.0, "worker_tag": "W52.bench-expand-acquire-2", "run_id": "run-A", "tier": "tier1", "selected_tier": "1.a", "gap_id": "g1"},
                {"ts": 1005.0, "worker_tag": "W52.bench-expand-acquire-2", "run_id": "run-B", "tier": "tier3", "selected_tier": "3", "gap_id": "tier3:Oceania"},
            ])
            _write_jsonl(ledger, [
                {"item": "W52.bench-expand-acquire-2", "run_id": "run-A", "started": 1000.0, "duration": 600.0},
                {"item": "W52.bench-expand-acquire-2", "run_id": "run-B", "started": 1610.0, "duration": 300.0},
            ])
            eff_rid = bp.measure_recent_effort(state_dir=state_dir, window_hours=48, now=2100.0)
            self.assertAlmostEqual(eff_rid["completed_hours"]["tier1"], 600.0 / 3600.0, places=4)
            self.assertAlmostEqual(eff_rid["completed_hours"]["tier3"], 300.0 / 3600.0, places=4)

            # 3) Exact rolling-window overlap: session [now - 4600, now - 3000] with 1h window (window_start = now - 3600)
            #    overlaps only [now - 3600, now - 3000] = 600s!
            now = 20000.0
            window_start = now - 3600.0
            _write_jsonl(effort_log, [
                {"ts": window_start - 900.0, "worker_tag": "W52.bench-expand-acquire-3", "tier": "tier1", "selected_tier": "1.a", "gap_id": "g1"},
                {"ts": window_start + 200.0, "worker_tag": "W52.bench-expand-acquire-3", "tier": "tier3", "selected_tier": "3", "gap_id": "tier3:Africa"},
            ])
            _write_jsonl(ledger, [
                {"item": "W52.bench-expand-acquire-3", "started": window_start - 1000.0, "duration": 1600.0},
                {"item": "W52.bench-expand-depth", "started": window_start - 500.0, "duration": 800.0},
            ])
            eff_ov = bp.measure_recent_effort(state_dir=state_dir, window_hours=1.0, now=now)
            # Unified session [ws-1000, ws+600] clamped to [ws, ws+600]: tier1=[ws, ws+200]=200s, tier3=[ws+200, ws+600]=400s
            # Legacy depth [ws-500, ws+300] clamped to [ws, ws+300]: tier1 += 300s -> total tier1 = 500s
            self.assertAlmostEqual(eff_ov["completed_hours"]["tier1"], 500.0 / 3600.0, places=4)
            self.assertAlmostEqual(eff_ov["completed_hours"]["tier3"], 400.0 / 3600.0, places=4)

            # 4) No 60-row cap: 75 rows inside window are ALL counted
            _write_jsonl(ledger, [
                {"item": "W52.bench-expand-depth", "started": now - 100 - i * 10, "duration": 60.0}
                for i in range(75)
            ])
            eff_75 = bp.measure_recent_effort(state_dir=state_dir, window_hours=48, now=now)
            self.assertEqual(eff_75["sessions"]["tier1"], 75)
            self.assertAlmostEqual(eff_75["completed_hours"]["tier1"], (75 * 60.0) / 3600.0, places=4)

    def test_regression_claim_next_rolls_back_lease_on_effort_log_failure(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            plan_path, bench = self._make_fixture(root)
            state_dir = root / "state"
            t0 = 1800000000.0

            # First claim succeeds and records run_id in effort_log
            first = bp.claim_next(
                None, "W52.bench-expand-acquire-1",
                plan_path=plan_path, bench_dir=bench, clickthroughs_dir=root / "no-ct",
                state_dir=state_dir, now=t0,
            )
            log_row = json.loads((state_dir / "bench-expand-effort.jsonl").read_text(encoding="utf-8").splitlines()[-1])
            self.assertTrue(log_row.get("run_id"))
            prior_leases = bp.load_active_leases(state_dir=state_dir, now=t0 + 1)
            self.assertEqual(len(prior_leases), 1)
            self.assertEqual(prior_leases[0]["gap_id"], first["gap_id"])

            # Make effort_log_path a directory so appending raises OSError (IsADirectoryError)
            bad_effort_log = root / "effort-is-dir"
            bad_effort_log.mkdir()
            with self.assertRaises(OSError):
                bp.claim_next(
                    None, "W52.bench-expand-acquire-1",
                    plan_path=plan_path, bench_dir=bench, clickthroughs_dir=root / "no-ct",
                    state_dir=state_dir, effort_log_path=bad_effort_log, now=t0 + 5,
                )

            # New lease must have been removed and prior lease restored intact!
            restored = bp.load_active_leases(state_dir=state_dir, now=t0 + 6)
            self.assertEqual(len(restored), 1)
            self.assertEqual(restored[0]["gap_id"], first["gap_id"])
            self.assertEqual(restored[0]["claimed_at"], t0)

    def test_hardening_agent_repo_authoritative_paths_and_plan_lock(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            auth_repo = root / "auth_repo"
            (auth_repo / "ArchiveOCRBench" / "data").mkdir(parents=True)
            (auth_repo / "ArchiveProcessor" / "segbench-results" / "bench-corpus").mkdir(parents=True)
            (auth_repo / "execution-plans" / "items" / "W52.bench-expand-clickthroughs").mkdir(parents=True)

            # Build fixture and copy it into auth_repo with a distinct slot id
            (root / "src").mkdir()
            src_plan, src_bench = self._make_fixture(root / "src")
            data = json.loads(src_plan.read_text(encoding="utf-8"))
            data["tier1"]["languages"][0]["slots"].append({
                "slot_id": "auth-only-slot",
                "title": "Authoritative Repo Slot",
                "modality": "handwriting",
                "script": "Latn",
                "period": "18c",
                "strata": [],
                "lead": "from AGENT_REPO",
            })
            auth_plan = auth_repo / "ArchiveOCRBench" / "data" / "bench_coverage_plan.json"
            auth_plan.write_text(json.dumps(data), encoding="utf-8")
            auth_bench = auth_repo / "ArchiveProcessor" / "segbench-results" / "bench-corpus"
            for f in src_bench.iterdir():
                (auth_bench / f.name).write_bytes(f.read_bytes())

            state_dir = root / "state"
            with mock.patch.dict(os.environ, {"AGENT_REPO": str(auth_repo)}):
                # Without explicit --plan, --next auto reads from AGENT_REPO
                out_auto = io.StringIO()
                with contextlib.redirect_stdout(out_auto):
                    rc = bp.main([
                        "--state-dir", str(state_dir),
                        "--clickthroughs-cache", str(root / "no-cache"),
                        "--finds-file", str(root / "no-finds.jsonl"),
                        "--ai-targets", str(root / "no-ai.json"),
                        "--next", "auto",
                        "--json",
                    ])
                self.assertEqual(rc, 0)
                self.assertEqual(json.loads(out_auto.getvalue())["slot_id"], "auth-only-slot")

                # Without explicit --plan, --claim reads from AGENT_REPO
                out_claim = io.StringIO()
                with contextlib.redirect_stdout(out_claim):
                    rc2 = bp.main([
                        "--state-dir", str(state_dir),
                        "--clickthroughs-cache", str(root / "no-cache"),
                        "--finds-file", str(root / "no-finds.jsonl"),
                        "--ai-targets", str(root / "no-ai.json"),
                        "--claim", "W52.bench-expand-acquire-1",
                        "--json",
                    ])
                self.assertEqual(rc2, 0)
                self.assertEqual(json.loads(out_claim.getvalue())["slot_id"], "auth-only-slot")

                # With explicit --plan, AGENT_REPO is NOT used
                out_exp = io.StringIO()
                with contextlib.redirect_stdout(out_exp):
                    bp.main([
                        "--plan", str(src_plan),
                        "--bench-dir", str(src_bench),
                        "--clickthroughs-dir", str(root / "no-ct"),
                        "--clickthroughs-cache", str(root / "no-cache"),
                        "--finds-file", str(root / "no-finds.jsonl"),
                        "--ai-targets", str(root / "no-ai.json"),
                        "--state-dir", str(root / "state2"),
                        "--next", "auto",
                        "--json",
                    ])
                self.assertEqual(json.loads(out_exp.getvalue())["slot_id"], "ur-2")

            # Verify claim_next acquires _plan_lock(plan_path) inside _leases_lock
            lock_path = src_plan.parent / f".{src_plan.name}.lock"
            events: list[str] = []
            started = threading.Event()

            def run_claim() -> None:
                started.set()
                bp.claim_next(
                    None, "W52.bench-expand-acquire-2",
                    plan_path=src_plan, bench_dir=src_bench,
                    clickthroughs_dir=root / "no-ct", state_dir=root / "state3",
                )
                events.append("claim_done")

            with lock_path.open("a+", encoding="utf-8") as fh:
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
                t = threading.Thread(target=run_claim)
                t.start()
                started.wait(timeout=2.0)
                time.sleep(0.08)
                self.assertEqual(events, [], "claim_next must wait for _plan_lock")
                events.append("unlocking")
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
                t.join(timeout=2.0)
            self.assertEqual(events, ["unlocking", "claim_done"])

    def test_hardening_ready_downloaded_lead_leasing(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            plan_path, bench = self._make_fixture(root)
            ct_dir = root / "ct"
            ct_cache = root / "ct_cache"
            ct_dir.mkdir()
            ct_cache.mkdir()

            # Link lead-b to Tier 2 Finnish via handed_off so it attributes to tier2
            data = json.loads(plan_path.read_text(encoding="utf-8"))
            data["tier2"]["un_national_languages"][0]["handed_off"] = ["lead-b"]
            plan_path.write_text(json.dumps(data), encoding="utf-8")

            for lid, bucket in (("lead-a", "ready"), ("lead-b", "quick_win"), ("lead-pair", "needs_pair")):
                (ct_dir / f"{lid}.json").write_text(json.dumps({
                    "id": lid, "status": "downloaded", "triage_bucket": bucket,
                    "stratum": "unassigned", "title": f"Title {lid}",
                }), encoding="utf-8")
                (ct_cache / lid).mkdir()
                (ct_cache / lid / "scan.pdf").write_bytes(b"%PDF")

            state_dir = root / "state"
            common = [
                "--plan", str(plan_path), "--bench-dir", str(bench),
                "--clickthroughs-dir", str(ct_dir), "--clickthroughs-cache", str(ct_cache),
                "--finds-file", str(root / "no-finds.jsonl"), "--ai-targets", str(root / "no-ai.json"),
                "--state-dir", str(state_dir), "--json",
            ]

            out1 = io.StringIO()
            with contextlib.redirect_stdout(out1):
                bp.main([*common, "--claim", "W52.bench-expand-acquire-1"])
            c1 = json.loads(out1.getvalue())
            self.assertEqual(c1["selected_kind"], "ready_lead")
            self.assertEqual(c1["lead_id"], "lead-a")
            self.assertEqual(c1["lease_key"], "lead:lead-a")
            self.assertEqual(c1["chosen_tier"], "tier1")
            self.assertTrue(c1["lease_token"])
            self.assertEqual([l["id"] for l in c1["ready_downloaded_leads"]], ["lead-a"])

            out2 = io.StringIO()
            with contextlib.redirect_stdout(out2):
                bp.main([*common, "--claim", "W52.bench-expand-acquire-2"])
            c2 = json.loads(out2.getvalue())
            self.assertEqual(c2["selected_kind"], "ready_lead")
            self.assertEqual(c2["lead_id"], "lead-b")
            self.assertEqual(c2["lease_key"], "lead:lead-b")
            self.assertEqual(c2["chosen_tier"], "tier2")
            self.assertEqual([l["id"] for l in c2["ready_downloaded_leads"]], ["lead-b"])

            # Worker 3: both actionable ready leads are leased -> gets a normal gap, and leased leads are filtered out!
            out3 = io.StringIO()
            with contextlib.redirect_stdout(out3):
                bp.main([*common, "--claim", "W52.bench-expand-acquire-3"])
            c3 = json.loads(out3.getvalue())
            self.assertNotEqual(c3.get("selected_kind"), "ready_lead")
            self.assertEqual(c3["gap_id"], "ur-2")
            shown_ids = [l["id"] for l in c3["ready_downloaded_leads"]]
            self.assertNotIn("lead-a", shown_ids)
            self.assertNotIn("lead-b", shown_ids)

    def test_hardening_non_destructive_reclaim_and_safe_effort_log_append(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            plan_path, bench = self._make_fixture(root)
            data = json.loads(plan_path.read_text(encoding="utf-8"))
            data["tier1"]["languages"][0]["slots"].append({
                "slot_id": "en-open-a", "title": "A", "modality": "handwriting",
                "script": "Latn", "period": "18c", "strata": [], "lead": "a",
            })
            plan_path.write_text(json.dumps(data), encoding="utf-8")

            state_dir = root / "state"
            effort_log = state_dir / "bench-expand-effort.jsonl"
            effort_log.parent.mkdir(parents=True)
            # Pre-seed effort_log WITHOUT a trailing newline
            effort_log.write_text('{"corrupt_partial": true', encoding="utf-8")

            t0 = 1800000000.0
            c1 = bp.claim_next(
                None, "W52.bench-expand-acquire-1",
                plan_path=plan_path, bench_dir=bench, clickthroughs_dir=root / "no-ct",
                state_dir=state_dir, now=t0,
            )
            self.assertEqual(c1["gap_id"], "en-open-a")
            lines = effort_log.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            self.assertEqual(json.loads(lines[1])["gap_id"], "en-open-a")

            # Now cover en-open-a so worker 1's next claim picks a DIFFERENT path (ur-2),
            # and inject a failure inside _append_jsonl_safely -> new lease rolled back, old en-open-a lease untouched!
            data["tier1"]["languages"][0]["slots"][-1]["strata"] = ["E1"]
            plan_path.write_text(json.dumps(data), encoding="utf-8")
            with mock.patch.object(bp, "_append_jsonl_safely", side_effect=RuntimeError("boom")):
                with self.assertRaises(RuntimeError):
                    bp.claim_next(
                        None, "W52.bench-expand-acquire-1",
                        plan_path=plan_path, bench_dir=bench, clickthroughs_dir=root / "no-ct",
                        state_dir=state_dir, now=t0 + 10,
                    )
            leases_after_fail = bp.load_active_leases(state_dir=state_dir, now=t0 + 11)
            self.assertEqual([l["gap_id"] for l in leases_after_fail], ["en-open-a"])
            self.assertFalse((state_dir / "bench-gap-claims" / "ur-2.json").exists())

    def test_hardening_live_engine_claim_prevents_ttl_expiry_and_lease_token_release(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            plan_path, bench = self._make_fixture(root)
            state_dir = root / "state"
            claims_dir = state_dir / "claims"
            (claims_dir / "W52.bench-expand-acquire-live").mkdir(parents=True)

            t0 = 1800000000.0
            claimed = bp.claim_next(
                None, "W52.bench-expand-acquire-live",
                plan_path=plan_path, bench_dir=bench, clickthroughs_dir=root / "no-ct",
                state_dir=state_dir, ttl_seconds=60, now=t0,
            )
            token = claimed["lease_token"]
            self.assertTrue(token)

            # Well past TTL (t0 + 50000), lease stays ALIVE because engine claim dir still exists!
            active = bp.load_active_leases(state_dir=state_dir, now=t0 + 50000.0, prune=True)
            self.assertEqual(len(active), 1)
            self.assertEqual(active[0]["lease_token"], token)

            # Wrong --lease-token does NOT delete the lease
            out_wrong = io.StringIO()
            with contextlib.redirect_stdout(out_wrong):
                bp.main([
                    "--state-dir", str(state_dir),
                    "--release-lease", "W52.bench-expand-acquire-live",
                    "--lease-token", "wrongtoken00",
                    "--json",
                ])
            self.assertEqual(json.loads(out_wrong.getvalue())["released"], [])
            self.assertEqual(len(bp.load_active_leases(state_dir=state_dir, now=t0 + 50000.0)), 1)

            # Matching --lease-token deletes the lease
            out_ok = io.StringIO()
            with contextlib.redirect_stdout(out_ok):
                bp.main([
                    "--state-dir", str(state_dir),
                    "--release-lease", "W52.bench-expand-acquire-live",
                    "--lease-token", token,
                    "--json",
                ])
            self.assertEqual(json.loads(out_ok.getvalue())["released"], [claimed["gap_id"]])
            self.assertEqual(bp.load_active_leases(state_dir=state_dir, now=t0 + 50000.0), [])

    def test_hardening_reject_explicit_run_id_mismatch_in_effort_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            state_dir = root / "state"
            state_dir.mkdir()
            _write_jsonl(state_dir / "bench-expand-effort.jsonl", [
                {"ts": 995.0, "worker_tag": "W52.bench-expand-acquire-1", "run_id": "run-Y", "tier": "tier1", "selected_tier": "1.a", "gap_id": "g1"},
                {"ts": 1010.0, "worker_tag": "W52.bench-expand-acquire-1", "run_id": "run-Y", "tier": "tier3", "selected_tier": "3", "gap_id": "tier3:Africa"},
            ])
            _write_jsonl(state_dir / "ledger.jsonl", [
                {"item": "W52.bench-expand-acquire-1", "run_id": "run-X", "started": 1000.0, "duration": 600.0},
            ])
            eff = bp.measure_recent_effort(state_dir=state_dir, window_hours=48, now=2000.0)
            self.assertEqual(eff["total_hours"], 0.0)
            self.assertEqual(eff["sessions"], {"tier1": 0, "tier2": 0, "tier3": 0, "tier4": 0})

    def test_hardening_substitute_gap_self_diff_and_previous_slot_preservation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            plan_path, bench = self._make_fixture(root)
            note = {"date": "2026-12-24", "reason": "no scans", "reopen": "new archive"}
            data = json.loads(plan_path.read_text(encoding="utf-8"))
            ur2 = data["tier1"]["languages"][1]["slots"][1]
            ur2["tries"] = [note, note, note]
            ur2["source_find"] = "F-deadbeef"
            ur2["format_note"] = "nastaliq codex"
            plan_path.write_text(json.dumps(data), encoding="utf-8")

            # Renaming slot_id without changing (title, modality, script, period, format_note) MUST be refused
            with self.assertRaises(SystemExit):
                bp.substitute_gap(
                    plan_path, bench, root / "no-finds.jsonl", "ur-2",
                    new_slot_id="ur-2-renamed", title="HW",
                    modality="handwriting", script="Aran", period="1900",
                    format_note="nastaliq codex",
                    lead="https://example.org/new", distinct_from="Trying again under new id",
                    reason="resetting tries", today="2026-12-24", clickthroughs_dir=root / "no-ct",
                )

            # Structurally different substitute succeeds and preserves full previous_slot + optional metadata
            res = bp.substitute_gap(
                plan_path, bench, root / "no-finds.jsonl", "ur-2",
                new_slot_id="ur-hw-shikasta", title="Urdu shikasta letters",
                modality="handwriting", script="Aran", period="19c",
                lead="https://example.org/shikasta", distinct_from="Shikasta correspondence vs codex",
                reason="3 tries exhausted", today="2026-12-24", clickthroughs_dir=root / "no-ct",
            )
            self.assertTrue(res["audit_ok"])
            retired = json.loads(plan_path.read_text(encoding="utf-8"))["retired_gaps"][0]
            self.assertEqual(retired["source_find"], "F-deadbeef")
            self.assertEqual(retired["format_note"], "nastaliq codex")
            self.assertEqual(retired["lead"], "open ur hw")
            self.assertEqual(retired["previous_slot"]["slot_id"], "ur-2")
            self.assertEqual(retired["previous_slot"]["source_find"], "F-deadbeef")
            self.assertEqual(len(retired["previous_slot"]["tries"]), 3)

    def test_hardening_release_lease_surfaces_unlink_errors(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            plan_path, bench = self._make_fixture(root)
            state_dir = root / "state"
            bp.claim_next(
                None, "W52.bench-expand-acquire-1",
                plan_path=plan_path, bench_dir=bench, clickthroughs_dir=root / "no-ct",
                state_dir=state_dir,
            )

            with mock.patch.object(pathlib.Path, "unlink", side_effect=PermissionError("denied")):
                with self.assertRaises(PermissionError):
                    bp.release_lease("W52.bench-expand-acquire-1", state_dir=state_dir)

            with mock.patch.object(pathlib.Path, "unlink", side_effect=FileNotFoundError("gone")):
                self.assertEqual(bp.release_lease("W52.bench-expand-acquire-1", state_dir=state_dir), [])

    def test_tier3_region_rotation_ranks_by_failed_passes_first(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            plan_path, bench = self._make_fixture(root)
            data = json.loads(plan_path.read_text(encoding="utf-8"))
            # Exhaust Tier 1 and Tier 2; give Tier 3 full weight so auto claim exercises Tier 3 rotation directly.
            data["policy"]["effort_split"] = {"tier1": 0.0, "tier2": 0.0, "tier3": 1.0, "tier4": 0.0}
            data["tier1"]["languages"][1]["slots"][1]["strata"] = ["N10"]
            for key in ("top_40_languages", "un_national_languages"):
                for entry in data["tier2"][key]:
                    if not entry.get("tier1_ref") and not entry.get("strata"):
                        entry["strata"] = ["N25"]
            plan_path.write_text(json.dumps(data), encoding="utf-8")
            state_dir = root / "state"

            # Sub-Saharan Africa has 0 strata, North America has 1 -> SSA goes first.
            state = bp.build_state(plan_path, bench)
            self.assertEqual(bp.pick_next(state, "tier3")["priority_region"], "Sub-Saharan Africa")
            auto0 = bp.preview_next_auto(state, state_dir=state_dir)
            self.assertEqual(auto0["priority_region"], "Sub-Saharan Africa")
            self.assertNotIn("earlier_tries", auto0)

            # Record one empty search on SSA via CLI -> both tier3 and auto rotate to North America.
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = bp.main([
                    "--plan", str(plan_path),
                    "--record-try", "tier3:Sub-Saharan Africa",
                    "--reason", "searched catalogs",
                    "--reopen", "new regional archive",
                ])
            self.assertEqual(rc, 0)
            self.assertIn("1 failed try recorded", out.getvalue())

            state = bp.build_state(plan_path, bench)
            pick_t3 = bp.pick_next(state, "tier3")
            self.assertEqual(pick_t3["priority_region"], "North America")
            self.assertEqual(pick_t3["current_region_strata"], 1)
            claimed = bp.claim_next(
                None, "W52.bench-expand-acquire-1",
                plan_path=plan_path, bench_dir=bench, clickthroughs_dir=root / "no-ct",
                state_dir=state_dir,
            )
            self.assertEqual(claimed["chosen_tier"], "tier3")
            self.assertEqual(claimed["priority_region"], "North America")
            bp.release_lease("W52.bench-expand-acquire-1", state_dir=state_dir)

            # After North America also fails once, tie breaks back to SSA (0 strata < 1) with earlier_tries.
            self.assertEqual(
                bp.record_try(plan_path, "tier3:North America", "empty pass", "new scan", "2026-12-24"),
                1,
            )
            state = bp.build_state(plan_path, bench)
            again = bp.pick_next(state, "tier3")
            self.assertEqual(again["priority_region"], "Sub-Saharan Africa")
            self.assertEqual(len(again["earlier_tries"]), 1)
            self.assertEqual(again["earlier_tries"][0]["reason"], "searched catalogs")

            # Unknown Tier 3 region is rejected.
            with self.assertRaises(SystemExit):
                bp.record_try(plan_path, "tier3:Atlantis", "looked", "found", "2026-12-24")

            # Audit accepts valid region_tries, warns on unlisted region, errors on bad entry / wrong type.
            ok_audit = bp.audit_plan(plan_path, bench)
            self.assertTrue(ok_audit["ok"])
            self.assertEqual(ok_audit["warnings"], [])

            data = json.loads(plan_path.read_text(encoding="utf-8"))
            data["tier3"]["region_tries"]["Unknown"] = [{"date": "2026-12-24", "reason": "x", "reopen": "y"}]
            plan_path.write_text(json.dumps(data), encoding="utf-8")
            warn_audit = bp.audit_plan(plan_path, bench)
            self.assertTrue(warn_audit["ok"])
            self.assertTrue(any("tier3:Unknown" in w for w in warn_audit["warnings"]))

            data["tier3"]["region_tries"]["North America"] = [{"date": "2026-12-24", "reason": "x", "reopen": ""}]
            plan_path.write_text(json.dumps(data), encoding="utf-8")
            bad_entry = bp.audit_plan(plan_path, bench)
            self.assertFalse(bad_entry["ok"])
            self.assertTrue(any("tier3:North America" in e for e in bad_entry["errors"]))

            data["tier3"]["region_tries"] = ["not-a-dict"]
            plan_path.write_text(json.dumps(data), encoding="utf-8")
            bad_type = bp.audit_plan(plan_path, bench)
            self.assertFalse(bad_type["ok"])
            self.assertTrue(any("region_tries must be a dict" in e for e in bad_type["errors"]))

    def test_live_plan_has_effort_controller_policy(self) -> None:
        plan = json.loads(bp.DEFAULT_PLAN.read_text(encoding="utf-8"))
        pol = plan["policy"]
        self.assertEqual(pol["effort_split"], {"tier1": 0.7, "tier2": 0.05, "tier3": 0.05, "tier4": 0.2})
        self.assertNotIn("retry_taper", pol)
        self.assertEqual(pol["effort_window_hours"], 48)
        self.assertEqual(pol["exhausted_rolls_to"], "tier4")
        self.assertEqual(len(plan["tier4"]["tracks"]), 6)
        self.assertEqual(pol["substitute_guardrails"], {
            "allow_autonomous": True,
            "no_handwriting_to_type_downgrade": True,
            "one_for_one_cap": True,
            "max_tries_required": 3,
        })


if __name__ == "__main__":
    unittest.main()
