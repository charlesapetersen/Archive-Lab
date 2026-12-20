#!/usr/bin/env python3
"""Unit tests for bench_progress.py and live bench_coverage_plan.json audit."""

from __future__ import annotations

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
            "horizon_date": "2027-01-15",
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
                "jan15_targets": {"top_40_covered": 36, "un_national_covered": 14},
                "top_40_languages": top40,
                "un_national_languages": [
                    {"id": "fi", "name": "Finnish", "polities": ["Finland"], "script": "Latn", "region": "Europe", "strata": [], "jan15_priority": True, "lead": "fi"},
                ],
            },
            "tier3": {
                "jan15_targets": {"unique_languages": 25, "distinct_countries": 18, "distinct_scripts_outside_t1_t2": 4},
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
        self.assertEqual(len(state["tier1"]["languages"]), 39)
        self.assertEqual(state["tier2"]["top_40_total"], 40)
        self.assertIn("ArchiveOCRBench Coverage Progress", bp.format_summary(state))
        self.assertIn("Turkish", bp.format_language(state, "tr"))


if __name__ == "__main__":
    unittest.main()
