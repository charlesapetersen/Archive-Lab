#!/usr/bin/env python3
"""Anti-drift unit tests for ArchiveOCR-Index v1.0 canonical prompt contract."""
from __future__ import annotations

import itertools
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
SEGBENCH = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
if str(SEGBENCH) not in sys.path:
    sys.path.insert(0, str(SEGBENCH))

import ocr_truth  # noqa: E402
import prompt_contract as PC  # noqa: E402
import table_scorer as TS  # noqa: E402


class PromptContractTests(unittest.TestCase):
    def test_all_flag_combinations_have_no_forbidden_hints(self):
        for bits in itertools.product((False, True), repeat=len(PC.CONVENTION_FLAG_KEYS)):
            flags = dict(zip(PC.CONVENTION_FLAG_KEYS, bits))
            bundle = PC.prompt_bundle(flags)
            self.assertEqual(bundle["version"], PC.PROMPT_CONTRACT_VERSION)
            self.assertEqual(bundle["output_mode"], "plain_text")
            text = str(bundle["text"])
            self.assertIn("Transcribe all visible text on this historical document page accurately.", text)
            self.assertIn("plain-text transcription", text)
            self.assertEqual(PC.find_forbidden_hints(text), [], f"Hints found for flags={flags}")
            self.assertEqual(bundle["sha256"], PC.prompt_sha256(text))

    def test_html_table_all_flag_combinations_have_no_forbidden_hints(self):
        for bits in itertools.product((False, True), repeat=len(PC.CONVENTION_FLAG_KEYS)):
            flags = dict(zip(PC.CONVENTION_FLAG_KEYS, bits))
            plain_bundle = PC.prompt_bundle(flags, output_mode="plain_text")
            table_bundle = PC.prompt_bundle(flags, output_mode="html_table")
            self.assertEqual(table_bundle["version"], PC.PROMPT_CONTRACT_VERSION)
            self.assertEqual(table_bundle["output_mode"], "html_table")
            text = str(table_bundle["text"])
            self.assertIn("restricted HTML", text)
            self.assertIn("<table>...</table>", text)
            self.assertNotIn("plain-text transcription", text)
            self.assertNotEqual(table_bundle["text"], plain_bundle["text"])
            self.assertNotEqual(table_bundle["sha256"], plain_bundle["sha256"])
            self.assertEqual(PC.find_forbidden_hints(text), [], f"Hints found for html_table flags={flags}")
            self.assertEqual(table_bundle["sha256"], PC.prompt_sha256(text))

    def test_html_table_contract_matches_table_scorer_parser(self):
        bundle = PC.prompt_bundle(PC.DEFAULT_CONVENTION_FLAGS, output_mode="html_table")
        text = str(bundle["text"])
        for tag in PC.ALLOWED_HTML_TABLE_TAGS:
            self.assertIn(f"<{tag}>", text)
        for attr in PC.ALLOWED_HTML_TABLE_ATTRS:
            self.assertIn(attr, text)
        self.assertIn("ditto", text.lower())
        self.assertIn("[illegible]", text)
        self.assertIn("empty <td></td>", text)
        self.assertIn("multiple tables", text)
        self.assertIn("Do not nest tables", text)
        self.assertIn("no Markdown", text)

        sample_html = (
            "<table>"
            "<thead><tr><th rowspan=\"2\">Item</th><th colspan=\"2\">Amount</th></tr>"
            "<tr><th>A</th><th>B</th></tr></thead>"
            "<tbody><tr><td>Coal</td><td>12</td><td></td></tr>"
            "<tr><td>\"</td><td>15</td><td>[illegible]</td></tr></tbody>"
            "<tfoot><tr><td>Total</td><td>27</td><td>0</td></tr></tfoot>"
            "</table>"
        )
        tables = TS.parse_html_tables(sample_html)
        self.assertEqual(len(tables), 1)
        self.assertEqual(tables[0].n_rows, 5)
        self.assertEqual(tables[0].n_cols, 3)
        score = TS.score_table(tables[0], tables[0])
        self.assertEqual(score["f1_cell"], 1.0)
        self.assertEqual(score["grits_topology"], 1.0)
        self.assertEqual(score["teds"], 1.0)

    def test_deterministic_and_identical_across_calls(self):
        p1 = PC.render_prompt(PC.DEFAULT_CONVENTION_FLAGS)
        p2 = PC.render_prompt(dict(reversed(list(PC.DEFAULT_CONVENTION_FLAGS.items()))))
        self.assertEqual(p1, p2)
        self.assertEqual(PC.prompt_sha256(p1), PC.prompt_sha256(p2))

        t1 = PC.render_prompt(PC.DEFAULT_CONVENTION_FLAGS, output_mode="html_table")
        t2 = PC.render_prompt(
            dict(reversed(list(PC.DEFAULT_CONVENTION_FLAGS.items()))),
            output_mode="html_table",
        )
        self.assertEqual(t1, t2)
        self.assertEqual(PC.prompt_sha256(t1), PC.prompt_sha256(t2))

    def test_each_flag_changes_prompt_text_and_sha(self):
        for mode in PC.OUTPUT_MODES:
            base = PC.prompt_bundle(PC.DEFAULT_CONVENTION_FLAGS, output_mode=mode)
            seen_shas = {base["sha256"]}
            for key in PC.CONVENTION_FLAG_KEYS:
                flipped = dict(PC.DEFAULT_CONVENTION_FLAGS)
                flipped[key] = True
                bundle = PC.prompt_bundle(flipped, output_mode=mode)
                self.assertNotEqual(bundle["text"], base["text"], f"Flag {key} did not alter {mode} prompt")
                self.assertNotIn(bundle["sha256"], seen_shas, f"Flag {key} collided on sha256 in {mode}")
                seen_shas.add(bundle["sha256"])

    def test_validation_rejects_missing_extra_and_non_bool_flags(self):
        missing = dict(PC.DEFAULT_CONVENTION_FLAGS)
        missing.pop("include_folios")
        with self.assertRaises(ValueError):
            PC.validate_convention_flags(missing)

        extra = dict(PC.DEFAULT_CONVENTION_FLAGS)
        extra["language_hint"] = True
        with self.assertRaises(ValueError):
            PC.validate_convention_flags(extra)

        non_bool = dict(PC.DEFAULT_CONVENTION_FLAGS)
        non_bool["include_folios"] = 1  # type: ignore[assignment]
        with self.assertRaises(TypeError):
            PC.validate_convention_flags(non_bool)

    def test_validation_rejects_invalid_output_mode(self):
        with self.assertRaises(ValueError):
            PC.validate_output_mode("markdown")
        with self.assertRaises(ValueError):
            PC.render_prompt(PC.DEFAULT_CONVENTION_FLAGS, output_mode="json")
        with self.assertRaises(TypeError):
            PC.validate_output_mode(123)  # type: ignore[arg-type]

    def test_forbidden_hint_guard_catches_legacy_prompts(self):
        legacy_hits = dict(PC.find_forbidden_hints(ocr_truth.PROMPT))
        self.assertIn("us_archive", legacy_hits)

        hint_samples = [
            ("us_archive", "This is a page from a US archive."),
            ("year_hint", "Transcribe this 1868 book page."),
            ("century_hint", "This is seventeenth-century letterpress."),
            ("language_or_script_hint", "Transcribe this printed Welsh page."),
            ("place_hint", "Printed in Lahore for local distribution."),
            ("work_title_hint", "Transcribe this page from the Fornander Collection."),
        ]
        for expected_rule, sample in hint_samples:
            hit_rules = {rule for rule, _ in PC.find_forbidden_hints(sample)}
            self.assertIn(expected_rule, hit_rules, f"Guard missed {expected_rule} in {sample!r}")


if __name__ == "__main__":
    unittest.main()
