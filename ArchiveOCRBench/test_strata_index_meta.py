#!/usr/bin/env python3
"""Anti-drift unit tests for ArchiveOCR-Index v1.0 7-field sidecar metadata.

Verifies schema integrity, complete Tier-1 extension stratum coverage,
page-level source_cluster_id splitting on known multi-work strata, pinned
FineWeb-2 (<100M words) Category 6 classification, and exact consistency with
ai_index_targets.json without modifying bench_coverage_plan.json.
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from build_strata_index_meta import (
    CATEGORY_PRECEDENCE,
    CONVENTION_FLAG_KEYS,
    COVERAGE_PLAN_PATH,
    DEFAULT_META_OUT,
    DEFAULT_TARGETS_OUT,
    FINEWEB2_PIN_PATH,
    MANIFEST_PATH,
    PANEL_DATA_PATH,
    VALID_ACQUISITION_MEDIA,
    VALID_CATEGORIES,
    VALID_DEGRADATION_RATINGS,
    VALID_ELIGIBILITY_STATUSES,
    VALID_EXPOSURE_STATUSES,
    build_all,
)

REQUIRED_CLUSTER_FIELDS = (
    "source_cluster_id",
    "category",
    "acquisition_medium",
    "degradation_rating",
    "convention_flags",
    "exposure_status",
    "eligibility",
)


class StrataIndexMetaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.meta = json.loads(DEFAULT_META_OUT.read_text(encoding="utf-8"))
        cls.targets = json.loads(DEFAULT_TARGETS_OUT.read_text(encoding="utf-8"))
        cls.fw_pin = json.loads(FINEWEB2_PIN_PATH.read_text(encoding="utf-8"))
        cls.panel_data = json.loads(PANEL_DATA_PATH.read_text(encoding="utf-8"))
        cls.coverage_plan = json.loads(COVERAGE_PLAN_PATH.read_text(encoding="utf-8"))

    def test_files_match_generator_output(self) -> None:
        expected_meta, expected_targets = build_all()
        self.assertEqual(
            self.meta["clusters"],
            expected_meta["clusters"],
            "strata_index_meta.json clusters drifted; rerun ArchiveOCRBench/build_strata_index_meta.py",
        )
        self.assertEqual(
            self.meta["strata"],
            expected_meta["strata"],
            "strata_index_meta.json strata drifted; rerun ArchiveOCRBench/build_strata_index_meta.py",
        )
        self.assertEqual(
            self.targets["categories"],
            expected_targets["categories"],
            "ai_index_targets.json categories drifted; rerun ArchiveOCRBench/build_strata_index_meta.py",
        )

    def test_schema_and_seven_required_fields(self) -> None:
        self.assertEqual(self.meta["schema_version"], 1)
        self.assertEqual(self.meta["category_precedence"], CATEGORY_PRECEDENCE)
        clusters = self.meta["clusters"]
        self.assertGreater(len(clusters), 0)

        for cid, rec in clusters.items():
            self.assertEqual(cid, rec["source_cluster_id"])
            for field in REQUIRED_CLUSTER_FIELDS:
                self.assertIn(field, rec, f"{cid} missing required field {field}")
            self.assertIn(rec["category"], VALID_CATEGORIES, f"Invalid category in {cid}")
            self.assertIn(rec["acquisition_medium"], VALID_ACQUISITION_MEDIA, f"Invalid medium in {cid}")
            self.assertIn(rec["degradation_rating"], VALID_DEGRADATION_RATINGS, f"Invalid rating in {cid}")
            self.assertIn(rec["exposure_status"], VALID_EXPOSURE_STATUSES, f"Invalid exposure in {cid}")

            flags = rec["convention_flags"]
            self.assertEqual(set(flags.keys()), set(CONVENTION_FLAG_KEYS), f"Bad flags in {cid}")
            for fk, fv in flags.items():
                self.assertIsInstance(fv, bool, f"{cid}.convention_flags.{fk} must be bool")

            elig = rec["eligibility"]
            self.assertIn(elig["status"], VALID_ELIGIBILITY_STATUSES, f"Invalid eligibility in {cid}")
            self.assertTrue(elig.get("reason"), f"{cid}.eligibility.reason must be non-empty")

    def test_complete_manifest_and_tier1_coverage(self) -> None:
        manifest_strata = set()
        manifest_pages = 0
        with MANIFEST_PATH.open(encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    manifest_pages += 1
                    manifest_strata.add(json.loads(line)["stratum"])

        self.assertEqual(set(self.meta["strata"].keys()), manifest_strata)
        self.assertEqual(sum(c["page_count"] for c in self.meta["clusters"].values()), manifest_pages)

        we_tier1 = {
            item["id"]
            for item in self.panel_data["public"]["world_era"]["items"]
            if item.get("corpus") == "extension" and item.get("gt_tier") == "Tier 1"
        }
        # E4 is split into E4a/E4b in world_era.items but stored as E4 in manifest-ext-v1.jsonl.
        normalized_tier1 = {("E4" if s in ("E4a", "E4b") else s) for s in we_tier1}
        missing = sorted(normalized_tier1 - set(self.meta["strata"].keys()))
        self.assertEqual(missing, [], f"Tier-1 extension strata missing from sidecar: {missing}")

    def test_multi_work_strata_split_into_page_level_clusters(self) -> None:
        for stratum, min_clusters in (("E1", 5), ("E2", 30), ("E3", 2), ("E4", 3), ("E9", 8)):
            self.assertIn(stratum, self.meta["strata"])
            self.assertGreaterEqual(
                self.meta["strata"][stratum]["cluster_count"],
                min_clusters,
                f"Expected {stratum} to split into >= {min_clusters} source clusters",
            )

    def test_fineweb2_pin_and_category6_integrity(self) -> None:
        self.assertEqual(self.fw_pin["dataset"], "HuggingFaceFW/fineweb-2")
        self.assertEqual(len(self.fw_pin["hf_revision"]), 40)
        self.assertEqual(len(self.fw_pin["source_csv_sha256"]), 64)
        self.assertEqual(self.fw_pin["threshold_words"], 100_000_000)

        audited = self.fw_pin["audited_pairs"]
        self.assertFalse(audited["eng_Latn"]["below_100m"], "eng_Latn must be treated as high-resource")

        for cid, rec in self.meta["clusters"].items():
            if rec["category"] == "6_underrepresented_languages_scripts":
                self.assertTrue(
                    any(audited[k]["below_100m"] for k in rec["fineweb2_pairs"]),
                    f"{cid} is Category 6 without a <100M FineWeb-2 pair",
                )
            elif rec["category"] in (
                "1_historical_print_complex_layout",
                "4_historical_handwriting_cursive",
                "5_pre_modern_paleography",
            ):
                self.assertFalse(
                    any(audited[k]["below_100m"] for k in rec["fineweb2_pairs"]),
                    f"{cid} has a <100M FineWeb-2 pair and should enter Category 6 by precedence",
                )

    def test_ai_index_targets_additive_and_consistent(self) -> None:
        self.assertFalse(self.targets["historian_plan_modified"])
        self.assertTrue(self.targets["tie_breaker_only"])
        self.assertNotIn("ai_index_targets", self.coverage_plan)
        self.assertEqual(set(self.targets["categories"].keys()), set(CATEGORY_PRECEDENCE))

        for cat, st in self.targets["categories"].items():
            cat_clusters = [c for c in self.meta["clusters"].values() if c["category"] == cat]
            elig = [c for c in cat_clusters if c["eligibility"]["status"] == "eligible"]
            elig_10p = [c for c in elig if c["page_count"] >= st["pages_per_cluster"]]
            self.assertEqual(st["eligible_clusters_total"], len(elig), cat)
            self.assertEqual(st["eligible_clusters_10plus_pages"], len(elig_10p), cat)
            self.assertEqual(st["shortfall_to_target"], max(0, st["target_clusters"] - len(elig_10p)), cat)


if __name__ == "__main__":
    unittest.main()
