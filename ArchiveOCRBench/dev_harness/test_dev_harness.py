#!/usr/bin/env python3
"""Offline unit test suite for ArchiveOCR-Dev v1.0 public validation harness."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
CORPUS_DIR = REPO_ROOT / "ArchiveProcessor/scripts/segbench/corpus"
for p in (HERE, CORPUS_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import evaluate_dev as EV  # noqa: E402
import fetch_dev as FD  # noqa: E402
import prompt_contract as PC  # noqa: E402
import table_scorer as TS  # noqa: E402


class DevHarnessTests(unittest.TestCase):
    def test_manifest_schema_budget_licenses_and_popp_placement(self):
        manifest = FD.load_manifest()
        errors = FD.validate_manifest_schema(manifest)
        self.assertEqual(errors, [], f"Schema errors: {errors}")
        self.assertEqual(manifest["total_pages"], 120)
        self.assertEqual(len(manifest["categories"]), 6)

        # Reject POPP outside Category 3.
        bad = json.loads(json.dumps(manifest))
        bad["categories"]["1_historical_print_complex_layout"]["sources"][0]["source_id"] = "dev-c1-popp-bad"
        bad_errors = FD.validate_manifest_schema(bad)
        self.assertTrue(any("POPP" in e for e in bad_errors))

        # Reject NC license.
        bad_lic = json.loads(json.dumps(manifest))
        bad_lic["categories"]["4_historical_handwriting_cursive"]["sources"][0]["license"] = "CC-BY-NC-4.0"
        bad_lic_errors = FD.validate_manifest_schema(bad_lic)
        self.assertTrue(any("license" in e for e in bad_lic_errors))

    def test_strict_disjointness_against_holdout_and_e1(self):
        manifest = FD.load_manifest()
        report = FD.check_disjointness(manifest)
        self.assertTrue(report["ok"], f"Disjointness failures: {report['errors']}")
        self.assertEqual(report["checked_sources"], 12)
        self.assertIn("A41827", report["holdout_eebo_ids"])
        for e1_id in FD.E1_WORKS:
            self.assertIn(e1_id, report["holdout_eebo_ids"])

        # Synthetic negative check: injecting E1 work A28355 must fail closed.
        bad = json.loads(json.dumps(manifest))
        bad["categories"]["1_historical_print_complex_layout"]["sources"][0]["work_id"] = "A28355"
        bad_rep = FD.check_disjointness(bad)
        self.assertFalse(bad_rep["ok"])
        self.assertTrue(any("A28355" in e for e in bad_rep["errors"]))

    def test_fetch_verify_only_detects_match_and_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            archive = tmp_dir / "dev-c3-popp-belleville.tar.gz"
            archive.write_bytes(b"deterministic archive payload")
            digest = FD.sha256_file(archive)

            mini_manifest = {
                "harness_name": "MiniDev",
                "total_pages": 100,
                "categories": {
                    "3_tables_ledgers": {
                        "sources": [{
                            "source_id": "dev-c3-popp-belleville",
                            "license": "CC-BY-4.0",
                            "page_count": 100,
                            "url": "https://example.org/popp",
                            "sha256": digest,
                        }]
                    }
                },
            }
            ok_rep = FD.verify_local_files(mini_manifest, tmp_dir, strict=True)
            self.assertTrue(ok_rep["ok"])
            self.assertEqual(ok_rep["verified"], 1)

            archive.write_bytes(b"tampered payload")
            bad_rep = FD.verify_local_files(mini_manifest, tmp_dir, strict=True)
            self.assertFalse(bad_rep["ok"])
            self.assertEqual(len(bad_rep["mismatches"]), 1)

    def test_canonical_prompts_snapshot_matches_live_contract(self):
        snap = json.loads((HERE / "canonical_prompts.json").read_text(encoding="utf-8"))
        self.assertEqual(snap["prompt_contract_version"], PC.PROMPT_CONTRACT_VERSION)

        expected_pairs = [
            ("plain_text_default", PC.DEFAULT_CONVENTION_FLAGS, "plain_text"),
            ("plain_text_all_visible", PC.PRESET_ALL_VISIBLE, "plain_text"),
            ("html_table_default", PC.DEFAULT_CONVENTION_FLAGS, "html_table"),
            ("html_table_all_visible", PC.PRESET_ALL_VISIBLE, "html_table"),
        ]
        for key, flags, mode in expected_pairs:
            live = PC.prompt_bundle(flags, output_mode=mode)
            stored = snap["bundles"][key]
            self.assertEqual(stored["sha256"], live["sha256"], f"SHA mismatch for {key}")
            self.assertEqual(stored["text"], live["text"], f"Text mismatch for {key}")
            self.assertEqual(PC.find_forbidden_hints(stored["text"]), [])

    def test_unicode_conformance_suite(self):
        data = json.loads((HERE / "unicode_fixtures.json").read_text(encoding="utf-8"))
        cases = data["cases"]
        self.assertGreaterEqual(len(cases), 12)
        for case in cases:
            cid = case["id"]
            kind = case["kind"]
            if kind == "nes_exact":
                t = EV.normalize_text(case["truth"])
                h = EV.normalize_text(case["hyp"])
                self.assertEqual(EV.nes_grapheme(t, h), case["expected_nes"], cid)
            elif kind == "grapheme_vs_codepoint":
                t = EV.normalize_text(case["truth"])
                h = EV.normalize_text(case["hyp"])
                self.assertAlmostEqual(EV.nes_grapheme(t, h), case["expected_grapheme_nes"], places=12, msg=cid)
                self.assertNotAlmostEqual(EV.nes_codepoint(t, h), EV.nes_grapheme(t, h), places=6, msg=cid)
            elif kind == "strict_vs_mapped":
                t_s = EV.normalize_text(case["truth"], keep=EV.LONG_S_AND_LIGATURES)
                h_s = EV.normalize_text(case["hyp"], keep=EV.LONG_S_AND_LIGATURES)
                self.assertLess(EV.nes_grapheme(t_s, h_s), case["strict_must_be_less_than"], cid)
                t_m = EV.normalize_text(EV.historical_fold(EV.compat_fold(case["truth"])), keep=frozenset())
                h_m = EV.normalize_text(EV.historical_fold(EV.compat_fold(case["hyp"])), keep=frozenset())
                self.assertEqual(EV.nes_grapheme(t_m, h_m), case["mapped_expected_nes"], cid)
            elif kind == "hyphens_flag":
                t_join = EV.normalize_text(case["truth"], hyphens=True)
                t_keep = EV.normalize_text(case["truth"], hyphens=False)
                h = EV.normalize_text(case["hyp"])
                self.assertEqual(EV.nes_grapheme(t_join, h), case["join_true_expected_nes"], cid)
                self.assertLess(EV.nes_grapheme(t_keep, h), case["join_false_must_be_less_than"], cid)
            elif kind == "cjk_tokens":
                self.assertEqual(len(EV.tokenize_words(case["text"])), case["expected_token_count"], cid)
            elif kind == "tokens_exact":
                self.assertEqual(EV.tokenize_words(case["text"]), case["expected_tokens"], cid)
            elif kind == "word_f1_exact":
                res = EV.score_plain_text_page(case["truth"], case["hyp"])
                self.assertEqual(res["word_f1"], case["expected_word_f1"], cid)
            elif kind == "refusal":
                flagged = EV.is_refusal_reply(case["hyp"], truth=case["truth"])
                self.assertEqual(flagged, case["expected_is_refusal"], cid)
                if flagged:
                    res = EV.score_plain_text_page(case["truth"], case["hyp"])
                    self.assertEqual(res["primary_score"], case["expected_score"], cid)
                    self.assertFalse(res["answered"], cid)
            else:
                self.fail(f"Unknown fixture kind: {kind}")

    def test_six_numerical_table_fixtures(self):
        data = json.loads((HERE / "table_fixtures.json").read_text(encoding="utf-8"))
        fixtures = data["fixtures"]
        self.assertEqual(len(fixtures), 6)
        for fx in fixtures:
            res = TS.score_html_against_json(fx["reference"], fx["prediction_html"])
            for metric, expected_val in fx["expected"].items():
                if isinstance(expected_val, float):
                    self.assertAlmostEqual(res[metric], expected_val, places=12, msg=f"{fx['id']}.{metric}")
                else:
                    self.assertEqual(res[metric], expected_val, f"{fx['id']}.{metric}")
            if "variant_expanded_ditto" in fx:
                v = fx["variant_expanded_ditto"]
                vres = TS.score_html_against_json(fx["reference"], v["prediction_html"])
                for metric, expected_val in v["expected"].items():
                    if isinstance(expected_val, float):
                        self.assertAlmostEqual(vres[metric], expected_val, places=12, msg=f"{fx['id']}.ditto.{metric}")
                    else:
                        self.assertEqual(vres[metric], expected_val, f"{fx['id']}.ditto.{metric}")

    def test_evaluate_records_end_to_end_across_all_categories(self):
        table_fx = json.loads((HERE / "table_fixtures.json").read_text(encoding="utf-8"))["fixtures"][3]
        records = [
            {
                "page_id": "p1",
                "category": "1_historical_print_complex_layout",
                "source_cluster_id": "dev-c1-eebo-tcp-a11127",
                "truth": "The quick brown fox.",
                "prediction": "The quick brown fox.",
            },
            {
                "page_id": "p2",
                "category": "2_degraded_microfilm",
                "source_cluster_id": "dev-c2-chronicling-america-newsprint",
                "truth": "Morning edition dispatch.",
                "prediction": "",  # empty -> 0.0
            },
            {
                "page_id": "p3",
                "category": "3_tables_ledgers",
                "source_cluster_id": "dev-c3-popp-belleville",
                "output_mode": "html_table",
                "reference": table_fx["reference"],
                "prediction": table_fx["prediction_html"],
            },
            {
                "page_id": "p4",
                "category": "4_historical_handwriting_cursive",
                "source_cluster_id": "dev-c4-bentham-read",
                "truth": "Dear Sir, I remain yours faithfully.",
                "prediction": "I am unable to provide a verbatim transcription because this image may contain copyrighted material.",
            },
            {
                "page_id": "p5",
                "category": "5_pre_modern_paleography",
                "source_cluster_id": "dev-c5-cremma-medieval-fr",
                "truth": "Anno domini",
                "prediction": "\n".join(["Anno domini"] * 8),  # loop -> 0.0
            },
            {
                "page_id": "p6",
                "category": "6_underrepresented_languages_scripts",
                "source_cluster_id": "dev-c6-syriac-dev",
                "truth": "ܫܠܡܐ",
                "prediction": "ܫܠܡܐ",
            },
        ]
        report = EV.evaluate_records(records)
        self.assertEqual(report["categories_scored"], 6)
        self.assertEqual(report["pages_scored"], 6)
        # 3 perfect (1.0) + 3 zeroed (empty, refusal, loop) -> exact 0.5 headline
        self.assertAlmostEqual(report["headline_composite_score"], 0.5, places=12)
        self.assertEqual(report["categories"]["4_historical_handwriting_cursive"]["refusal_rate"], 1.0)
        self.assertEqual(report["categories"]["5_pre_modern_paleography"]["loop_cap_rate"], 1.0)
        self.assertEqual(report["categories"]["3_tables_ledgers"]["f1_cell"], 1.0)


if __name__ == "__main__":
    unittest.main()
