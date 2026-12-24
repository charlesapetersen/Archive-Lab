"""Keep the public world-era map tied to an auditable, export-safe registry."""

import copy
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import build
from build import WORLD_ERA_SPLIT_PARENTS
import public_export
PANEL = HERE / "data" / "panel-data.json"
REGISTRY = HERE / "data" / "world_era_provenance.json"
PRECISIONS = {"provenance", "regional_anchor", "planned_anchor"}
REQUIRED_ENTRY_KEYS = {
    "lon", "lat", "place", "precision", "basis",
    "region", "era", "period_detail", "script", "languages", "kind", "corpus", "note",
    "countries", "medium",
}
OPTIONAL_ENTRY_KEYS = {"geonames_id"}


class WorldEraProvenance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel = json.loads(PANEL.read_text())
        cls.registry_doc = json.loads(REGISTRY.read_text())
        cls.world_era = (cls.panel.get("public") or {}).get("world_era")
        cls.registry = cls.registry_doc.get("strata")

    def test_panel_maps_exactly_the_active_corpus_strata(self):
        self.assertIsInstance(self.world_era, dict, "panel-data.json has no built world_era object")
        self.assertIsInstance(self.registry, dict, "world_era_provenance.json has no strata object")
        panel_ids = {item["id"] for item in self.world_era.get("items", [])}
        public = self.panel["public"]
        active_ids = {sid for sid, row in public["strata"].items() if row["pages"] > 0}
        active_ids.update(row["stratum"] for row in public["extension_coverage"] if row["pages"] > 0)
        split_ids = {sid for sid, parent in WORLD_ERA_SPLIT_PARENTS.items() if parent in active_ids}
        expected = (active_ids - set(WORLD_ERA_SPLIT_PARENTS.values())) | split_ids
        self.assertEqual(panel_ids, expected)
        self.assertLessEqual(panel_ids, set(self.registry))

    def test_registry_fields_and_public_safety(self):
        self.assertEqual(
            set(self.registry_doc.keys()),
            {"schema_version", "policy", "strata"},
            "stratum entries must live under 'strata', not at the top level of world_era_provenance.json",
        )
        self.assertEqual(self.registry_doc["schema_version"], 2)
        public_export.validate_world_era_provenance(self.registry_doc)
        for sid, entry in self.registry.items():
            with self.subTest(stratum=sid):
                self.assertEqual(REQUIRED_ENTRY_KEYS - set(entry), set())
                self.assertEqual(set(entry) - REQUIRED_ENTRY_KEYS - OPTIONAL_ENTRY_KEYS, set())
                self.assertIsInstance(entry.get("lon"), (int, float))
                self.assertNotIsInstance(entry.get("lon"), bool)
                self.assertGreaterEqual(entry["lon"], -180)
                self.assertLessEqual(entry["lon"], 180)
                self.assertIsInstance(entry.get("lat"), (int, float))
                self.assertNotIsInstance(entry.get("lat"), bool)
                self.assertGreaterEqual(entry["lat"], -60)
                self.assertLessEqual(entry["lat"], 85)
                self.assertTrue(isinstance(entry.get("place"), str) and entry["place"].strip())
                self.assertIn(entry.get("precision"), PRECISIONS)
                self.assertTrue(isinstance(entry.get("basis"), str) and entry["basis"].strip())
                self.assertIn(entry.get("region"), public_export.WORLD_ERA_REGION_IDS)
                self.assertIn(entry.get("era"), public_export.WORLD_ERA_ERA_IDS)
                self.assertIn(entry.get("medium"), public_export.WORLD_ERA_MEDIUM_IDS)
                self.assertIn(entry.get("corpus"), public_export.WORLD_ERA_CORPORA)
                for field in ("period_detail", "script", "languages", "kind"):
                    self.assertTrue(isinstance(entry.get(field), str) and entry[field].strip())
                self.assertIsInstance(entry.get("note"), str)
                countries = entry.get("countries")
                self.assertTrue(isinstance(countries, list) and countries)
                for code in countries:
                    self.assertRegex(code, r"^[A-Z]{2}$")
                for field in ("place", "basis"):
                    value = entry[field]
                    self.assertIsNone(public_export.WAVE_TAG.search(value), f"{sid} {field} contains a wave tag")
                    self.assertIsNone(public_export.PRIVATE_TEXT.search(value), f"{sid} {field} contains private text")
                    self.assertEqual(public_export.sanitize_text(value), value,
                                     f"{sid} {field} would be changed by public export sanitization")

    def test_validator_rejects_invalid_enums_and_schema(self):
        for field, bad_value in (
            ("region", "unknown_region"),
            ("era", "pre_1500"),
            ("medium", "stone"),
            ("corpus", "other"),
            ("countries", ["usa"]),
            ("countries", []),
            ("period_detail", ""),
            ("note", None),
        ):
            with self.subTest(field=field, bad_value=bad_value):
                doc = copy.deepcopy(self.registry_doc)
                first_sid = next(iter(doc["strata"]))
                doc["strata"][first_sid][field] = bad_value
                with self.assertRaises(ValueError):
                    public_export.validate_world_era_provenance(doc)
        bad_schema = copy.deepcopy(self.registry_doc)
        bad_schema["schema_version"] = 1
        with self.assertRaises(ValueError):
            public_export.validate_world_era_provenance(bad_schema)
        missing_key = copy.deepcopy(self.registry_doc)
        first_sid = next(iter(missing_key["strata"]))
        del missing_key["strata"][first_sid]["medium"]
        with self.assertRaises(ValueError):
            public_export.validate_world_era_provenance(missing_key)
        extra_key = copy.deepcopy(self.registry_doc)
        extra_key["strata"][first_sid]["unexpected"] = True
        with self.assertRaises(ValueError):
            public_export.validate_world_era_provenance(extra_key)

    def test_validation_refuses_an_undisclosed_tier2_reference(self):
        gt = {"N1": {"gt_origin": "external-human-unreviewed"}, "N2": {"gt_origin": "external-human-verified"},
              "P": {"gt_origin": "external-human-unreviewed"}}

        def check(sid, note, corpus="extension", parents=None):
            public_export.validate_tier2_notes({sid: {"corpus": corpus, "note": note}}, gt, parents or {})

        for note in ("", "Ten stones.", "Fills the UN National Tier 2 language gap."):
            with self.subTest(note=note), self.assertRaisesRegex(ValueError, "N1"):
                check("N1", note)
        with self.assertRaisesRegex(ValueError, "P1"):
            check("P1", "", parents={"P1": "P"})
        check("N1", "Ten stones. Tier 2 reference (independent review undocumented).")
        check("N1", "Fills the UN National Tier 2 gap. Tier 2 reference (single proofreader).")
        check("N2", "")
        check("N1", "", corpus="frozen_895")

    def test_build_rejects_unknown_arguments_without_building(self):
        for args, code in ((["--help"], 0), (["--chekc"], 1), (["--check", "extra"], 1)):
            with self.subTest(args=args), mock.patch.object(build.sys, "argv", ["build.py", *args]), \
                    mock.patch.object(build, "INPUTS") as inputs, redirect_stdout(io.StringIO()):
                try:
                    build.main()
                    got = 0
                except SystemExit as exc:
                    got = 1 if exc.code else 0
                self.assertEqual(got, code)
                inputs.read_text.assert_not_called()

    def test_captured_strata_cannot_use_planned_anchors(self):
        for item in self.world_era.get("items", []):
            if item.get("pages", 0) > 0:
                with self.subTest(stratum=item["id"]):
                    self.assertNotEqual(self.registry[item["id"]]["precision"], "planned_anchor")

    def test_composite_strata_are_split_into_audited_loci(self):
        expected = {"L2a": 60, "L2b": 20, "L3a": 78, "L5a": 51, "L5b": 26, "E4a": 16, "E4b": 19}
        items = {row["id"]: row for row in self.world_era["items"]}
        self.assertEqual({sid: items[sid]["pages"] for sid in expected}, expected)
        self.assertNotIn("L2", items)
        self.assertNotIn("L3", items)
        self.assertNotIn("L5", items)
        self.assertNotIn("E2a", items)
        self.assertNotIn("E2b", items)
        self.assertNotIn("E4", items)
        self.assertNotIn("L3b", items)
        self.assertNotIn("L5c", items)
        for sid in expected:
            self.assertEqual(items[sid]["parent_stratum"], sid[:2])
            self.assertIn(items[sid]["place_precision"], PRECISIONS - {"planned_anchor"})
            self.assertTrue(items[sid]["place_basis"])


    def test_app_local_canonical_model_matching(self):
        # W46.p28-world-map-app-local: LightOnOCR-3 (Sherlock L40S) runs record
        # model="lightonai/LightOnOCR-3-4B" and must be matched as app-local via
        # canonical model identity, while LightOnOCR-3 0.8B and non-app open models
        # must remain excluded.
        self.assertEqual(build.canonical_app_local_model("LightOnOCR-3 (Sherlock L40S)"), "lightonocr3-4b")
        self.assertEqual(
            build.canonical_app_local_model("Custom label", model_id="lightonai/LightOnOCR-3-4B"),
            "lightonocr3-4b",
        )
        self.assertEqual(build.canonical_app_local_model("LightOnOCR-3-4B (Colab L4)"), "lightonocr3-4b")
        self.assertEqual(build.canonical_app_local_model("LightOnOCR-3 4B (Colab L4)"), "lightonocr3-4b")
        self.assertEqual(build.canonical_app_local_model("lightonocr3-4b"), "lightonocr3-4b")
        self.assertEqual(build.canonical_app_local_model("Apple Vision"), "apple-vision")
        self.assertEqual(build.canonical_app_local_model("Qwen3.5-9B (Mac, MLX)"), "qwen3.5-9b")
        self.assertEqual(build.canonical_app_local_model("Qwen3-VL 8B"), "qwen3-vl-8b")
        self.assertEqual(build.canonical_app_local_model("OvisOCR3 (Sherlock L40S)"), "ovisocr3")
        for excluded in (
            "lightonocr3-0.8b",
            "LightOnOCR-3 0.8B (Sherlock L40S)",
            "PaddleOCR-VL-1.6 (Colab T4)",
            "CHURRO-3B (Colab T4)",
            "Xiaomi-OCR-0 (Colab T4)",
            "Qwen3.6-27B",
        ):
            with self.subTest(excluded=excluded):
                self.assertFalse(build.is_app_local_reader(excluded))

        # Every eligible LightOnOCR-3 (Sherlock L40S) row must be eligible for best_app_local.
        for item in self.world_era.get("items", []):
            sherlock_lo = [
                r for r in (item.get("score_details") or {}).get("local", [])
                if r.get("reader") == "LightOnOCR-3 (Sherlock L40S)"
                and (r.get("completion") is None or r["completion"] >= build.MIN_COMPLETION)
            ]
            if not sherlock_lo:
                continue
            best_lo = max(sherlock_lo, key=lambda r: r["nes"])
            best_app = item.get("best_app_local")
            with self.subTest(stratum=item["id"]):
                self.assertIsNotNone(best_app)
                self.assertGreaterEqual(best_app["nes"], best_lo["nes"])


if __name__ == "__main__":
    unittest.main()
