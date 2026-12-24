#!/usr/bin/env python3
"""Unit tests for bench_progress.py and live bench_coverage_plan.json audit."""

from __future__ import annotations

import contextlib
import io
import json
import pathlib
import sys
import tempfile
import unittest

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
            while pick() != "3":
                order.append(pick())
                fail(order[-1] if order[-1] in ("en-3", "ur-2") else f"tier2:{order[-1]}")
            once = order[:len(order) // 3]
            self.assertEqual(once[:2], ["en-3", "ur-2"])  # core, secondary, then Tier 2
            self.assertGreater(len(once), 2)
            self.assertEqual((order, len(set(once))), (once * 3, len(once)))
            self.assertLessEqual(len(once) - 2, len(tier2))

            state = bp.build_state(plan_path, bench)
            self.assertEqual(set(bp.tried_out(state)[:2]), {"en-3", "ur-2"})
            self.assertEqual((pick("tier2"), state["tier1"]["summary"]["1.b"]["complete"]), ("3", 0))  # still open gaps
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

            lead("ur-album", status="pending")
            lead("ur-second", status="dropped")
            lead("l3-book", status="requested")
            urdu = state()["tier1"]["languages"][1]
            self.assertEqual((urdu["slots"][1]["status"], urdu["complete"], urdu["covered_slots"]), ("open", False, 1))
            # Both the Tier 1 slot and the third Tier 2 language are held, so the fourth is next.
            self.assertEqual(bp.pick_next(state(), "tier1")["language_id"], "l4")
            self.assertIn("temporarily filled: click-through lead ur-album is pending", bp.format_language(state(), "ur"))
            self.assertTrue(bp.audit_plan(plan_path, bench, leads)["ok"])

            for held in ({"status": "requested"}, {"status": "downloaded"}, {"status": "downloaded", "triage": {"bucket": "ready"}}):
                lead("ur-album", **held)
                self.assertNotEqual(bp.pick_next(state(), "tier1").get("slot_id"), "ur-2", held)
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
        self.assertEqual(len(state["tier1"]["languages"]), 39)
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
            self.assertEqual(pg["typed_with_handwritten_edits"]["status"], "untracked_in_sidecar")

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


if __name__ == "__main__":
    unittest.main()
