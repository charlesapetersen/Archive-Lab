#!/usr/bin/env python3
"""Unit tests for triage_clickthroughs.py."""

from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import unittest
import zipfile

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import triage_clickthroughs as tc  # noqa: E402


def _write_jsonl(path: pathlib.Path, rows: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")


class TriageClickthroughsTests(unittest.TestCase):
    def test_classify_and_expected_scripts(self) -> None:
        self.assertEqual(tc.classify_script("A"), "Latin")
        self.assertEqual(tc.classify_script("ش"), "Arabic")
        self.assertEqual(tc.classify_script("Ⲁ"), "Coptic")
        self.assertEqual(tc.classify_script("བ"), "Tibetan")
        self.assertEqual(tc.classify_script("क"), "Devanagari")
        self.assertEqual(tc.classify_script("α"), "Greek")
        self.assertEqual(tc.classify_script("א"), "Hebrew")
        self.assertIsNone(tc.classify_script(" "))
        self.assertIsNone(tc.classify_script("5"))

        self.assertEqual(tc.expected_scripts_from_label("Arabic (Arabic)"), {"Arabic"})
        self.assertEqual(tc.expected_scripts_from_label("Sahidic Coptic (Coptic)"), {"Coptic"})
        self.assertEqual(
            tc.expected_scripts_from_label("Imperial Aramaic (Aramaic script)"),
            {"Aramaic", "Hebrew"},
        )
        self.assertEqual(
            tc.expected_scripts_from_label("Old Nubian (Nubian alphabet)"),
            {"Coptic", "Greek"},
        )
        self.assertEqual(tc.expected_scripts_from_label("Māori (Latin)"), {"Latin"})

    def test_shared_holding_archive_is_not_a_frozen_match(self) -> None:
        """Two manuscripts in one archive are different works (Zeeje vs. L33, 2026-12-23)."""
        strata = {
            "L33": {
                "language": "Spanish",
                "source": "nbu-agi-sd179-trinidad",
                "collection": "Archivo General de Indias, Santo Domingo 179",
                "urls": set(),
                "pages": 33,
            }
        }
        sid, _ = tc.find_frozen_stratum(
            {
                "id": "xinka-zeeje-rogers",
                "language_script": "Xinka and Spanish (Latin)",
                "title": "Zeeje Manuscript, Archivo General de Indias, Guatemala 943",
                "notes": "",
            },
            strata,
        )
        self.assertIsNone(sid)

    def test_zenodo_ground_truth_and_split_language_schema_no_false_positive(self) -> None:
        """Greek Cod. Dresden A.151 must not match Tibetan N103 on [ground, truth, zenodo] (2026-12-26)."""
        strata = {
            "N103": {
                "language": "Tibetan",
                "source": "divergent-tibetan-newspapers-1951-1965",
                "collection": "Zenodo Ground Truth Dataset",
                "urls": set(),
                "pages": 30,
            }
        }
        lead = {
            "id": "el-zenodo-17909605-cod-dresden-a151",
            "title": "Cod. Dresden A.151 Ground Truth, Part I (Zenodo 17909605, CC-BY-4.0)",
            "language": "Greek",
            "script": "Grek",
            "notes": "",
        }
        self.assertEqual(tc._lead_language_label(lead), "Greek (Grek)")
        self.assertIsNone(tc.find_frozen_stratum(lead, strata)[0])
        # Even without language metadata, generic repository/dataset tokens must not match.
        self.assertIsNone(
            tc.find_frozen_stratum(
                {"id": "el-zenodo-17909605-cod-dresden-a151", "title": lead["title"], "notes": ""},
                strata,
            )[0]
        )

    def test_multi_source_lead_stays_open_after_one_freeze(self) -> None:
        """L135 froze one book of SSPT1; the set's other sources must stay visible (2026-12-23)."""
        url = "https://zenodo.org/records/11218527"
        strata = {
            "L135": {"language": "Czech", "source": "sspt1-gellert", "collection": "SSPT1", "urls": {tc._norm_url(url)}, "pages": 16}
        }
        lead = {"id": "sk-skriptor-sspt1", "language_script": "Slovak and Czech (Latin)", "title": "SSPT1", "url": url, "notes": ""}
        self.assertEqual(tc.find_frozen_stratum(lead, strata)[0], "L135")
        self.assertIsNone(tc.find_frozen_stratum({**lead, "multi_source": True}, strata)[0])

    def test_already_frozen_detection_and_no_cross_language_false_positive(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            manifest = root / "manifest-ext-v1.jsonl"
            _write_jsonl(
                manifest,
                [
                    {
                        "stratum": "L80",
                        "language": "Māori",
                        "script": "Latn",
                        "source": "nzetc-maori-ngakorero-1885",
                        "collection": "Nga Korero Paramete 1881-1885",
                        "edition_url": "https://nzetc.victoria.ac.nz/ngakorero",
                    },
                    {
                        "stratum": "L81",
                        "language": "Yucatec Maya",
                        "script": "Latn",
                        "source": "bolles-caste-war-maya",
                        "collection": "Caste War Literature (Bolles & Poot Tuz)",
                        "edition_url": "https://www.davidsbooks.org/Tratados.pdf",
                    },
                ],
            )
            slices_dir = root / "slices"
            slices_dir.mkdir()
            (slices_dir / "20261222-l80-freeze.md").write_text(
                "# Freeze L80 and Audit Samoan\n\n"
                "## 1. Frozen Stratum: `L80`\n"
                "Staged clickthrough input: `~/Library/Caches/ArchiveSuiteRehearsal/clickthroughs/l14-nzetc-legal-maori/`.\n\n"
                "## 2. Audit Pratt 1893 (Samoan)\n"
                "Inspected `~/Library/Caches/ArchiveSuiteRehearsal/clickthroughs/oceania-samoan-pratt-1893/`.\n",
                encoding="utf-8",
            )
            strata = tc.load_manifest_strata(manifest)

            # 1. Maori lead frozen via slice note section
            sid, _ = tc.find_frozen_stratum(
                {"id": "l14-nzetc-legal-maori", "language_script": "Māori (Latin)", "notes": ""},
                strata,
                slices_dir,
            )
            self.assertEqual(sid, "L80")

            # 2. Samoan lead in sibling audit section MUST NOT match L80
            sid_samoan, _ = tc.find_frozen_stratum(
                {"id": "oceania-samoan-pratt-1893", "language_script": "Samoan (Latin)", "notes": ""},
                strata,
                slices_dir,
            )
            self.assertIsNone(sid_samoan)

            # 3. Yucatec Maya lead matched via exact URL
            sid_maya, _ = tc.find_frozen_stratum(
                {
                    "id": "yucatec-caste-war-bolles",
                    "language_script": "Yucatec Maya (Latin)",
                    "url": "https://www.davidsbooks.org/Tratados.pdf",
                    "notes": "",
                },
                strata,
                slices_dir,
            )
            self.assertEqual(sid_maya, "L81")

    def test_buckets_ready_needs_pair_drop_and_apply(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            ct_dir = root / "clickthroughs_json"
            ct_dir.mkdir()
            cache_root = root / "cache"
            cache_root.mkdir()
            manifest = root / "manifest-ext-v1.jsonl"
            _write_jsonl(
                manifest,
                [
                    {
                        "stratum": "L85",
                        "language": "Cook Islands Māori",
                        "script": "Latn",
                        "source": "jps-rarotonga-1919",
                        "collection": "History and Traditions of Rarotonga",
                    }
                ],
            )

            # Lead 1: already_frozen (via notes)
            (ct_dir / "l22-rarotonga.json").write_text(
                json.dumps(
                    {
                        "id": "l22-rarotonga",
                        "stratum": "L22",
                        "language_script": "Cook Islands Māori (Latin)",
                        "status": "downloaded",
                        "notes": "FROZEN 2026-12-22 as stratum L85.",
                    }
                ),
                encoding="utf-8",
            )

            # Lead 2: ready (25 images + zipped Lithuanian text)
            (ct_dir / "lt-ready.json").write_text(
                json.dumps(
                    {
                        "id": "lt-ready",
                        "stratum": "unassigned",
                        "language_script": "Lithuanian (Latin)",
                        "status": "downloaded",
                    }
                ),
                encoding="utf-8",
            )
            lt_dir = cache_root / "lt-ready"
            (lt_dir / "scans").mkdir(parents=True)
            for i in range(25):
                (lt_dir / "scans" / f"p{i:02d}.jpg").write_bytes(b"\xff\xd8\xff\xd9")
            with zipfile.ZipFile(lt_dir / "corpus.zip", "w") as zf:
                zf.writestr("text.txt", "Lietuviškas tekstas " * 300)

            # Lead 3: needs_pair (25 images, 0 target-script text, Latin-only transliteration for Coptic)
            (ct_dir / "coptic-translit.json").write_text(
                json.dumps(
                    {
                        "id": "coptic-translit",
                        "stratum": "unassigned",
                        "language_script": "Sahidic Coptic (Coptic)",
                        "status": "downloaded",
                    }
                ),
                encoding="utf-8",
            )
            cop_dir = cache_root / "coptic-translit"
            cop_dir.mkdir()
            for i in range(25):
                (cop_dir / f"plate_{i:02d}.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            (cop_dir / "notes.txt").write_text("Latin commentary only " * 400, encoding="utf-8")

            # Lead 4: ready at 14 scans under the 10-page floor (e.g. nepalica-e2730-0028)
            (ct_dir / "nepali-14p.json").write_text(
                json.dumps(
                    {
                        "id": "nepali-14p",
                        "stratum": "unassigned",
                        "language_script": "Nepali (Devanagari)",
                        "status": "downloaded",
                    }
                ),
                encoding="utf-8",
            )
            nep_dir = cache_root / "nepali-14p"
            nep_dir.mkdir()
            for i in range(14):
                (nep_dir / f"p{i:02d}.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            (nep_dir / "ed.html").write_text("<p>" + ("नेपाली " * 500) + "</p>", encoding="utf-8")

            # Lead 5: drop (<10 scans)
            (ct_dir / "short-drop.json").write_text(
                json.dumps(
                    {
                        "id": "short-drop",
                        "stratum": "unassigned",
                        "language_script": "Nepali (Devanagari)",
                        "status": "downloaded",
                    }
                ),
                encoding="utf-8",
            )
            short_dir = cache_root / "short-drop"
            short_dir.mkdir()
            for i in range(7):
                (short_dir / f"p{i:02d}.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            (short_dir / "ed.html").write_text("<p>" + ("नेपाली " * 500) + "</p>", encoding="utf-8")

            # Lead 6: pending (must be untouched)
            (ct_dir / "still-pending.json").write_text(
                json.dumps(
                    {
                        "id": "still-pending",
                        "language_script": "French (Latin)",
                        "status": "pending",
                    }
                ),
                encoding="utf-8",
            )

            summary_md = root / "TRIAGE_SUMMARY.md"
            results = tc.run_triage(
                clickthroughs_dir=ct_dir,
                cache_root=cache_root,
                manifest_path=manifest,
                slices_dir=None,
                apply=True,
                write_summary=summary_md,
                checked_date="2026-12-23",
            )
            by_id = {r["id"]: r for r in results}
            self.assertEqual(
                set(by_id.keys()),
                {"l22-rarotonga", "lt-ready", "coptic-translit", "nepali-14p", "short-drop"},
            )
            self.assertEqual(by_id["l22-rarotonga"]["bucket"], "already_frozen")
            self.assertEqual(by_id["lt-ready"]["bucket"], "ready")
            self.assertEqual(by_id["nepali-14p"]["bucket"], "ready")
            self.assertEqual(by_id["coptic-translit"]["bucket"], "needs_pair")
            self.assertEqual(by_id["short-drop"]["bucket"], "drop")

            # Verify JSON updates
            frozen_doc = json.loads((ct_dir / "l22-rarotonga.json").read_text(encoding="utf-8"))
            self.assertEqual(frozen_doc["status"], "frozen")
            self.assertEqual(frozen_doc["frozen_stratum"], "L85")
            self.assertEqual(frozen_doc["triage"]["bucket"], "already_frozen")
            self.assertEqual(frozen_doc["triage"]["checked_date"], "2026-12-23")

            pending_doc = json.loads((ct_dir / "still-pending.json").read_text(encoding="utf-8"))
            self.assertEqual(pending_doc["status"], "pending")
            self.assertNotIn("triage", pending_doc)

            # Verify TRIAGE_SUMMARY.md generated cleanly
            md_text = summary_md.read_text(encoding="utf-8")
            self.assertIn("`already_frozen` | 1", md_text)
            self.assertIn("`ready` | 2", md_text)
            self.assertIn("`needs_pair` | 1", md_text)
            self.assertIn("`drop` | 1", md_text)

    def test_machine_ocr_text_layer_stays_needs_pair(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cache_root = pathlib.Path(tmp)
            lead_dir = cache_root / "ocr-only"
            lead_dir.mkdir()
            for i in range(12):
                (lead_dir / f"p{i:02d}.jpg").write_bytes(b"\xff\xd8\xff\xd9")
            (lead_dir / "ocr.txt").write_text("Kosraean dictionary entry " * 200, encoding="utf-8")
            lead = {"id": "ocr-only", "language_script": "Kosraean (Latin)"}

            def bucket(pre_vet: dict) -> str:
                return tc.triage_lead(lead | {"pre_vet": pre_vet}, cache_root, {})["bucket"]

            self.assertEqual(bucket({}), "ready")
            self.assertEqual(bucket({"text_layer_type": "ocr"}), "needs_pair")


if __name__ == "__main__":
    unittest.main()
