#!/usr/bin/env python3
"""Anti-drift unit tests for ArchiveOCR-Index v1.0 7-field sidecar metadata.

Verifies schema integrity, complete Tier-1 extension stratum coverage,
page-level source_cluster_id splitting on known multi-work strata, pinned
FineWeb-2 (<100M words) Category 6 classification, and exact consistency with
ai_index_targets.json without modifying bench_coverage_plan.json.
"""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from build_strata_index_meta import (
    CATEGORY_PRECEDENCE,
    CONVENTION_FLAG_KEYS,
    COVERAGE_PLAN_PATH,
    DEFAULT_META_OUT,
    DEFAULT_TARGETS_OUT,
    DIFFICULTY_ACCESSIBLE_FLOOR,
    DIFFICULTY_CHALLENGING_FLOOR,
    FINEWEB2_PIN_PATH,
    GT_REVIEW_PATH,
    MANIFEST_PATH,
    PANEL_DATA_PATH,
    VALID_ACQUISITION_MEDIA,
    VALID_CATEGORIES,
    VALID_CONVENTION_FLAGS_STATUSES,
    VALID_DEGRADATION_RATINGS,
    VALID_DIFFICULTY_RATINGS,
    VALID_ELIGIBILITY_STATUSES,
    VALID_EXPOSURE_STATUSES,
    build_all,
    classify_category_and_eligibility,
    gt_tier_from_origin,
    earliest_year_from_era,
    infer_exposure_status,
    load_churro_audit_receipts,
    url_cluster_key,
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
        cls.gt_review = json.loads(GT_REVIEW_PATH.read_text(encoding="utf-8"))
        cls.coverage_plan = json.loads(COVERAGE_PLAN_PATH.read_text(encoding="utf-8"))

    def test_training_release_and_untouched_train_split_have_different_exposure(self) -> None:
        released_for_training = [{"contamination": "Source deposit uses a train split with no independent holdout."}]
        held_out = [{"contamination": "Held-out test and validation splits only (train split untouched)."}]
        self.assertEqual(infer_exposure_status("N138", released_for_training, {}), "known_overlap")
        self.assertEqual(infer_exposure_status("L44", held_out, {}), "none_known")

    def test_files_match_generator_output_and_check_flag(self) -> None:
        self.assertNotIn("generated_date", self.meta)
        self.assertNotIn("generated_date", self.targets)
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
        proc = subprocess.run(
            [sys.executable, str(_HERE / "build_strata_index_meta.py"), "--check"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, f"--check failed: {proc.stdout}\n{proc.stderr}")

    def test_schema_and_seven_required_fields(self) -> None:
        self.assertEqual(self.meta["schema_version"], 2)
        self.assertEqual(self.meta["category_precedence"], CATEGORY_PRECEDENCE)
        clusters = self.meta["clusters"]
        self.assertGreater(len(clusters), 0)

        for cid, rec in clusters.items():
            self.assertEqual(rec["source_cluster_id"], cid)
            self.assertIsInstance(rec.get("has_marginalia"), bool, f"{cid}.has_marginalia must be bool")
            self.assertIsInstance(rec.get("has_mixed_print_hw"), bool, f"{cid}.has_mixed_print_hw must be bool")
            for field in REQUIRED_CLUSTER_FIELDS:
                self.assertIn(field, rec, f"{cid} missing required field {field}")
            self.assertIn(rec["category"], VALID_CATEGORIES, f"Invalid category in {cid}")
            self.assertIn(rec["acquisition_medium"], VALID_ACQUISITION_MEDIA, f"Invalid medium in {cid}")
            self.assertIn(rec["degradation_rating"], VALID_DEGRADATION_RATINGS, f"Invalid rating in {cid}")
            self.assertIn(rec["difficulty_rating"], VALID_DIFFICULTY_RATINGS, f"Invalid difficulty in {cid}")
            self.assertIn(rec["exposure_status"], VALID_EXPOSURE_STATUSES, f"Invalid exposure in {cid}")
            self.assertIn(rec["convention_flags_status"], VALID_CONVENTION_FLAGS_STATUSES, f"Invalid flags status in {cid}")

            flags = rec["convention_flags"]
            self.assertEqual(set(flags.keys()), set(CONVENTION_FLAG_KEYS), f"Bad flags in {cid}")
            if rec["convention_flags_status"] == "verified":
                for fk, fv in flags.items():
                    self.assertIsInstance(fv, bool, f"{cid}.convention_flags.{fk} must be bool when verified")
            else:
                for fk, fv in flags.items():
                    self.assertIsNone(fv, f"{cid}.convention_flags.{fk} must be null when pending_audit (no keyword guesses)")

            elig = rec["eligibility"]
            self.assertIn(elig["status"], VALID_ELIGIBILITY_STATUSES, f"Invalid eligibility in {cid}")
            self.assertTrue(elig.get("reason"), f"{cid}.eligibility.reason must be non-empty")

    def test_gt_tiers_read_from_gt_review(self) -> None:
        gt_strata = self.gt_review.get("strata", {})
        for stratum, entry in self.meta["strata"].items():
            expected_origin = gt_strata.get(stratum, {}).get("gt_origin")
            expected_tier = gt_tier_from_origin(expected_origin)
            self.assertEqual(entry["gt_tier"], expected_tier, f"gt_tier mismatch for {stratum}")
        self.assertEqual(self.meta["strata"]["N119"]["gt_tier"], "Tier 2")

    def test_unmapped_language_script_does_not_raise(self) -> None:
        cat, elig, fw_keys, below_100m, unmapped = classify_category_and_eligibility(
            "TEST_NEW",
            "Tier 1",
            "print",
            "1750_1900",
            [{"language": "UnseenLang", "script": "Zzzz", "kind": "Printed book", "era": "1820"}],
            self.fw_pin["audited_pairs"],
        )
        self.assertEqual(cat, "unmapped_pending_audit")
        self.assertEqual(elig["status"], "pending")
        self.assertEqual(fw_keys, [])
        self.assertFalse(below_100m)
        self.assertEqual(unmapped, ["UnseenLang|Zzzz"])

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
        high_resource = set(self.fw_pin["pairs_at_or_above_100m"])
        self.assertFalse(audited["eng_Latn"]["below_100m"], "eng_Latn must be treated as high-resource")

        for cid, rec in self.meta["clusters"].items():
            below_100m = any(
                audited[key]["below_100m"] if key in audited else key not in high_resource
                for key in rec["fineweb2_pairs"]
            )
            if rec["category"] == "6_underrepresented_languages_scripts":
                self.assertTrue(below_100m, f"{cid} is Category 6 without a <100M FineWeb-2 pair")
            elif rec["category"] in (
                "1_historical_print_complex_layout",
                "2_degraded_microfilm",
                "4_historical_handwriting_cursive",
                "7_marginalia_mixed_layout",
            ):
                self.assertFalse(
                    below_100m,
                    f"{cid} has a <100M FineWeb-2 pair and should enter Category 6 by precedence",
                )

    def test_premodern_low_resource_cluster_follows_precedence(self) -> None:
        rows = [{"language": "Ancient Greek", "script": "Grek", "kind": "Papyrus", "era": "4th century"}]
        args = ("TEST_DUAL", "Tier 1", "handwriting", "0_1000", rows, {"grc_Grek": {"below_100m": True}})
        category, eligibility, pairs, below_100m, _ = classify_category_and_eligibility(*args)
        self.assertEqual(category, "5_pre_modern_paleography")
        self.assertEqual(eligibility["status"], "eligible")
        self.assertEqual(pairs, ["grc_Grek"])
        self.assertTrue(below_100m)
        alternate = classify_category_and_eligibility(*args, cat5_before_cat6=False)
        self.assertEqual(alternate[0], "6_underrepresented_languages_scripts")

    def test_javanese_latin_uses_pinned_high_resource_count(self) -> None:
        cluster = self.meta["clusters"]["L118:negesi-wacan-1977"]
        self.assertEqual(cluster["fineweb2_pairs"], ["jav_Latn"])
        self.assertFalse(cluster.get("unmapped_language_scripts"))
        self.assertFalse(cluster["fineweb2_below_100m"])
        self.assertEqual(cluster["category"], "excluded_atlas_only")

    def test_ai_index_targets_additive_and_consistent(self) -> None:
        self.assertFalse(self.targets["historian_plan_modified"])
        self.assertTrue(self.targets["tie_breaker_only"])
        self.assertNotIn("ai_index_targets", self.coverage_plan)
        self.assertEqual(set(self.targets["categories"].keys()), set(CATEGORY_PRECEDENCE))

        for cat, st in self.targets["categories"].items():
            cat_clusters = [c for c in self.meta["clusters"].values() if c["category"] == cat]
            elig = [c for c in cat_clusters if c["eligibility"]["status"] == "eligible"]
            elig_10p = [c for c in elig if c["page_count"] >= st["pages_per_cluster"]]
            cap = st["script_family_cap"]
            by_script = st["eligible_10p_script_family_counts"]
            expected_capped = sum(min(n, cap) for n in by_script.values())
            self.assertEqual(st["eligible_clusters_total"], len(elig), cat)
            self.assertEqual(st["eligible_clusters_10plus_pages"], len(elig_10p), cat)
            self.assertEqual(st["eligible_clusters_10plus_pages_capped_by_script"], expected_capped, cat)
            self.assertEqual(st["shortfall_to_target"], max(0, st["target_clusters"] - expected_capped), cat)
            self.assertEqual(st["difficulty_accessible_floor"], DIFFICULTY_ACCESSIBLE_FLOOR, cat)
            self.assertEqual(st["difficulty_challenging_floor"], DIFFICULTY_CHALLENGING_FLOOR, cat)
            self.assertEqual(
                st["meets_difficulty_floors"],
                (
                    st["accessible_clusters_10plus_pages"] >= DIFFICULTY_ACCESSIBLE_FLOOR
                    and st["challenging_clusters_10plus_pages"] >= DIFFICULTY_CHALLENGING_FLOOR
                ),
                cat,
            )
        cat5 = "5_pre_modern_paleography"
        cat6 = "6_underrepresented_languages_scripts"
        self.assertLess(CATEGORY_PRECEDENCE.index(cat5), CATEGORY_PRECEDENCE.index(cat6))
        sensitivity = self.targets["precedence_sensitivity"]
        self.assertEqual(sensitivity["active_order"], "cat5_before_cat6")
        alternative = sensitivity["cat6_before_cat5"]
        self.assertEqual(set(alternative), {cat5, cat6})
        raw_count = "eligible_clusters_10plus_pages"
        active = self.targets["categories"]
        self.assertLess(alternative[cat5][raw_count], active[cat5][raw_count])
        self.assertGreater(alternative[cat6][raw_count], active[cat6][raw_count])
        self.assertEqual(
            alternative[cat5][raw_count] + alternative[cat6][raw_count],
            active[cat5][raw_count] + active[cat6][raw_count],
        )


    def test_p28_hijri_incunable_exposure_and_iiif_clustering(self):
        # 1. Hijri AH dates must not masquerade as CE pre-modern years.
        self.assertEqual(
            earliest_year_from_era("Late 20th-century West African offset lithograph (1393 AH / 1973 CE)"),
            1973,
        )
        self.assertEqual(
            earliest_year_from_era("Late 20th-century West African offset lithograph (1398 AH / 1978 CE)"),
            1978,
        )
        self.assertEqual(earliest_year_from_era("AH 1393 / 1973 CE"), 1973)

        # Print incunables (modality="print") are excluded from Category 5 paleography.
        cat, _elig, _fw, _below, _unm = classify_category_and_eligibility(
            "L123",
            "Tier 1",
            "print",
            "1000_1500",
            [{"language": "Latin", "script": "Latn", "modality": "print", "era": "Early Modern", "kind": "Gothic-type Latin incunables"}],
            {"lat_Latn": {"below_100m": False}},
        )
        self.assertEqual(cat, "1_historical_print_complex_layout")

        # 2. Negation-aware exposure matching + receipt dicts.
        self.assertEqual(
            infer_exposure_status(
                "N85",
                [{"contamination": "Dedicated test benchmark, distinct from the BDRC/ALL-BDRC-alignments training split."}],
                {},
            ),
            "none_known",
        )
        self.assertEqual(
            infer_exposure_status(
                "N137",
                [{"contamination": "CHURRO-DS cbeaba69 audit run at freeze: no manifest duplicate, intra-draw duplicate, image-SHA-256, passage or held-out perceptual match."}],
                {},
            ),
            "none_known",
        )
        self.assertEqual(
            infer_exposure_status(
                "L144",
                [{"contamination": "clean note"}],
                {"L144": {"exact_hits": 9, "heldout_matches": 0, "passage_hits": 0, "overlap": 9}},
            ),
            "known_overlap",
        )
        self.assertEqual(
            infer_exposure_status(
                "E19",
                [{"contamination": "clean note"}],
                {"E19": {"exact_hits": 0, "heldout_matches": 0, "passage_hits": 2, "overlap": 0}},
            ),
            "known_overlap",
        )
        receipts = load_churro_audit_receipts()
        for hit_sid in ("L123", "L144", "E19", "E21", "N55", "N73", "N78"):
            self.assertIn(hit_sid, receipts)
            self.assertGreater(
                receipts[hit_sid]["exact_hits"] + receipts[hit_sid]["heldout_matches"] + receipts[hit_sid]["passage_hits"],
                0,
                f"expected non-zero CHURRO audit receipt for {hit_sid}",
            )
        for clean_sid in ("N85", "N216", "N218"):
            self.assertIn(clean_sid, receipts)
            self.assertEqual(
                receipts[clean_sid]["exact_hits"] + receipts[clean_sid]["heldout_matches"] + receipts[clean_sid]["passage_hits"],
                0,
            )

        # 3. IIIF Image API URLs cluster by identifier, not trailing /default.jpg.
        k1 = url_cluster_key("https://cantaloupe.classics.ox.ac.uk/iiif/3/ISicily!ISic000054_tiled.tif/full/2000,/0/default.jpg")
        k2 = url_cluster_key("https://cantaloupe.classics.ox.ac.uk/iiif/3/ISicily!ISic000092_tiled.tif/full/2000,/0/default.jpg")
        self.assertNotEqual(k1, k2)
        self.assertIn("isic000054", k1)
        self.assertIn("isic000092", k2)
        self.assertNotEqual(k1, "default-jpg")

        # Spot-check live generated strata_index_meta.json invariants.
        clusters = self.meta["clusters"]
        self.assertEqual(clusters["N120:ajami-htr-bakandamiya"]["category"], "6_underrepresented_languages_scripts")
        self.assertEqual(clusters["N193:ajami-htr-waqar-sanin-halin-mata"]["category"], "6_underrepresented_languages_scripts")
        self.assertEqual(clusters["L123:blb-reichenau-incunables"]["category"], "1_historical_print_complex_layout")
        for sid, expected_min in (("N125", 20), ("N137", 14), ("N215", 15)):
            n_clusters = sum(1 for c in clusters.values() if c["stratum"] == sid)
            self.assertGreaterEqual(n_clusters, expected_min, f"{sid} IIIF clustering collapsed")


if __name__ == "__main__":
    unittest.main()
