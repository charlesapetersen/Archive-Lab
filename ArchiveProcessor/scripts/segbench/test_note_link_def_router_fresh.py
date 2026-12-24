import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from pypdf import PdfWriter
from pypdf.generic import RectangleObject

import note_link_def_router_fresh as fresh
from note_link_def_router_fresh import audit_notes, split_spreads
from note_link_fresh_ref_builder import load_pdf_geometries, write_json_atomic


class SplitSpreadTests(unittest.TestCase):
    def test_split_follows_display_order_with_rotated_crop_box(self):
        with tempfile.TemporaryDirectory() as td:
            source, output = Path(td) / "source.pdf", Path(td) / "split.pdf"
            writer = PdfWriter()
            writer.add_blank_page(400, 600)
            spread = writer.add_blank_page(600, 900)
            spread.cropbox = RectangleObject([50, 100, 550, 800])
            spread.rotate(90)
            writer.write(source)
            source_bytes = source.read_bytes()

            with self.assertRaisesRegex(ValueError, "each wide page"):
                split_spreads(source, output, {})
            self.assertFalse(output.exists())

            mapping = split_spreads(source, output, {1: 0.45})
            self.assertEqual([(r["source_page"], r["side"]) for r in mapping],
                             [(0, "whole"), (1, "left"), (1, "right")])
            pages = load_pdf_geometries(output)
            self.assertEqual([(p["bounds"], p["rotation"]) for p in pages], [
                ([0, 0, 400, 600], 0),
                ([50, 100, 550, 415], 90),
                ([50, 415, 550, 800], 90),
            ])
            self.assertEqual(source.read_bytes(), source_bytes)


class NotesScanAuditTests(unittest.TestCase):
    NOTES = (
        "Research materials include a report summarizing local wages across the valley during winter. "
        "Several tables compare the prices of timber and grain before the new roads opened. "
        "A weekly record describes each purchase alongside handwritten remarks from the clerk."
    )
    OTHER = (
        "Letters from the school describe activities during autumn. Children collected leaves, "
        "drew pictures of migrating birds, and presented a concert. Teachers thanked families who provided "
        "instruments, books, and coloured pencils for the classes."
    )

    def test_duplicate_after_notes_range_and_sparse_pages(self):
        evidence = {"pages": [
            {"index": 0, "lines": [{"text": self.NOTES}]},
            {"index": 1, "lines": [{"text": self.NOTES}]},
            {"index": 2, "lines": [{"text": self.OTHER}]},
            {"index": 4, "lines": [{"text": self.NOTES.replace("prices", "prlces")}]},
        ]}
        audit = audit_notes(evidence, notes_start=1, page_count=6)
        self.assertEqual([pair["pages"] for pair in audit["candidate_pairs"]], [[1, 4]])
        self.assertEqual(audit["sparse_pages"], [3, 5])
        self.assertEqual(audit["text_pages"], 3)

    def test_freeze_requires_audit_and_binds_its_digest(self):
        key = "BOOK"
        with tempfile.TemporaryDirectory() as td, patch.object(fresh, "FINAL", Path(td), create=True):
            write_json_atomic(Path(td) / "panel.json", {
                "short_strata": [], "works": [{"work_key": key, "stratum": "backmatter_endnotes"}],
            })
            write_json_atomic(Path(td) / "disjoint-report.json", {"status": "DISJOINT_OK"})
            pdf = fresh.pdf_for(key)
            pdf.parent.mkdir(parents=True)
            writer = PdfWriter()
            writer.add_blank_page(400, 600)
            writer.add_blank_page(400, 600)
            writer.write(pdf)
            draft = Path(td) / "draft.json"
            write_json_atomic(draft, {
                "work_key": key, "scored_pages": [0],
                "references": [{"page": 0, "target": 1, "label": "1", "glyph": [10, 20, 15, 30],
                                "note": [10, 500, 180, 515]}],
            })
            evidence = Path(td) / "evidence" / f"{key}_evidence.json"
            evidence.parent.mkdir()
            write_json_atomic(evidence, {"pages": [{"index": 1, "lines": [{"text": self.NOTES}]}]})
            write_json_atomic(evidence.with_suffix(".receipt.json"), {
                "evidence_sha256": fresh.sha256(evidence), "pdf_sha256": fresh.sha256(pdf),
            })

            freeze = SimpleNamespace(key=key, draft_json=draft)
            with self.assertRaisesRegex(ValueError, "needs a passing Notes scan audit"):
                fresh.cmd_freeze(freeze)
            self.assertEqual(fresh.cmd_audit_notes(
                SimpleNamespace(key=key, notes_start=1, reviewed_sparse_pages=[])), 0)
            self.assertEqual(fresh.cmd_freeze(freeze), 0)
            self.assertEqual(fresh.frozen_reference(key)[0]["scored_pages"], [0])
            with self.assertRaisesRegex(FileExistsError, "Reference already frozen"):
                fresh.cmd_freeze(freeze)
            audit_path = fresh.notes_audit_path(key)
            audit_path.write_text(audit_path.read_text() + "\n")
            with self.assertRaisesRegex(RuntimeError, "Notes scan audit changed"):
                fresh.frozen_reference(key)


class SummaryIdentityTests(unittest.TestCase):
    def _setup_fixture(self, td: Path):
        write_json_atomic(td / "panel.json", {
            "short_strata": [],
            "works": [
                {"work_key": "CTRL", "stratum": "no_notes_control"},
                {"work_key": "BOOK", "stratum": "backmatter_endnotes"},
            ],
        })
        write_json_atomic(td / "disjoint-report.json", {"status": "DISJOINT_OK"})
        model_dir = td / "model"
        model_dir.mkdir()
        weight = model_dir / "weights.bin"
        weight.write_bytes(b"weights-v2")
        cfg_path = td / "frozen_eval_config.json"
        write_json_atomic(cfg_path, {"mlx_model_file_sha256": {"weights.bin": fresh.sha256(weight)}})
        cfg_sha = fresh.sha256(cfg_path)
        bins_dir = td / "bins"
        bins_dir.mkdir()
        b = {}
        for name in ("fixed", "pinned", "strip"):
            p = bins_dir / name
            p.write_bytes(f"bin-{name}".encode())
            b[name] = str(p)
        write_json_atomic(bins_dir / "bins.json", b)
        return cfg_path, cfg_sha, model_dir, b

    def _add_book(self, td: Path, key: str, stratum: str, b: dict, cfg_sha: str, cached_all: int, cached_targets: int):
        pdf = fresh.pdf_for(key)
        pdf.parent.mkdir(parents=True)
        writer = PdfWriter()
        writer.add_blank_page(400, 600)
        writer.add_blank_page(400, 600)
        writer.write(pdf)
        ev = td / "evidence" / f"{key}_evidence.json"
        ev.parent.mkdir(exist_ok=True)
        write_json_atomic(ev, {"pages": [{"index": 1, "lines": [{"text": NotesScanAuditTests.NOTES}]}]})
        ev_sha = fresh.sha256(ev)
        pdf_sha = fresh.sha256(pdf)
        write_json_atomic(ev.with_suffix(".receipt.json"), {"evidence_sha256": ev_sha, "pdf_sha256": pdf_sha})
        audit_sha = ""
        if stratum != "no_notes_control":
            fresh.cmd_audit_notes(SimpleNamespace(key=key, notes_start=1, reviewed_sparse_pages=[]))
            audit_sha = fresh.checked_notes_audit(key)
        draft = td / f"{key}_draft.json"
        refs = [] if stratum == "no_notes_control" else [
            {"page": 0, "target": 1, "label": "1", "glyph": [10, 20, 15, 30], "note": [10, 500, 180, 515]}
        ]
        write_json_atomic(draft, {"work_key": key, "scored_pages": [0], "references": refs})
        fresh.cmd_freeze(SimpleNamespace(key=key, draft_json=draft))
        _, ref_sha = fresh.frozen_reference(key)
        fp = fresh.run_fingerprint(ev_sha, ref_sha, cfg_sha, pdf_sha, b, fresh.script_hashes_for_revision("current"))
        scratch = td / "scratch" / key / fp
        for arm in ("pinned", "fixed"):
            write_json_atomic(scratch / arm / "score.json", {
                "counts": {"exact": 0, "wrong": 0, "duplicates": 0, "scored_emitted": 0, "whole_book_emitted": 0}
            })
        opener = None if stratum == "no_notes_control" else 1
        defs = 0 if stratum == "no_notes_control" else 5
        write_json_atomic(scratch / "fixed" / "matches.json", {
            "backmatter_opener_page": opener, "backmatter_mapped_definitions": defs
        })
        exact = 0 if stratum == "no_notes_control" else 1
        for arm, routed, tile_pages, cached in (
            ("all", [0, 1], [0, 0], cached_all),
            ("targets", [] if stratum == "no_notes_control" else [0], [] if stratum == "no_notes_control" else [0], cached_targets),
        ):
            write_json_atomic(scratch / arm / "report.json", {
                "primary_single_pass": {"counts": {
                    "exact": exact, "wrong": 0, "duplicates": 0, "scored_emitted": exact, "whole_book_emitted": exact
                }},
                "routing": {"routed_page_indices": routed},
                "tile_receipts": [{"page_index": p} for p in tile_pages],
                "latency": {"cached_tiles": cached},
            })
        row = {
            "book": fresh.ANON[key], "stratum": stratum, "pages": 2, "refs": len(refs),
            "pinned": {"exact": 0, "wrong": 0, "duplicates": 0, "scored_emitted": 0, "whole_book_emitted": 0, "whole_book_s": 10.0},
            "fixed": {"exact": 0, "wrong": 0, "duplicates": 0, "scored_emitted": 0, "whole_book_emitted": 0, "whole_book_s": 11.0, "lost_vs_pinned": 0, "lost_vs_fixed": 0, "lost_vs_all": exact},
            "all": {"exact": exact, "wrong": 0, "duplicates": 0, "scored_emitted": exact, "whole_book_emitted": exact,
                    "routed_pages": 2, "tiles": 2, "cached_tiles": cached_all, "whole_book_s": 50.0,
                    "lost_vs_pinned": 0, "lost_vs_fixed": 0, "lost_vs_all": 0},
            "targets": {"exact": exact, "wrong": 0, "duplicates": 0, "scored_emitted": exact, "whole_book_emitted": exact,
                        "routed_pages": 0 if stratum == "no_notes_control" else 1,
                        "tiles": 0 if stratum == "no_notes_control" else 1,
                        "cached_tiles": cached_targets, "whole_book_s": 25.0,
                        "lost_vs_pinned": 0, "lost_vs_fixed": 0, "lost_vs_all": 0},
            "backmatter_opener_page": opener, "backmatter_mapped_definitions": defs,
        }
        if stratum == "no_notes_control":
            for arm in ("pinned", "fixed", "all", "targets"):
                row[arm]["control_fp"] = 0
        write_json_atomic(td / "rows" / f"{key}.json", {"reference_sha256": ref_sha, "result": row})
        return scratch, fp

    def test_summary_verifies_identity_and_labels_mixed_timing(self):
        with tempfile.TemporaryDirectory() as td_str:
            td = Path(td_str)
            cfg_path, cfg_sha, model_dir, b = self._setup_fixture(td)
            with (
                patch.object(fresh, "FINAL", td, create=True),
                patch.object(fresh, "FROZEN_CFG", cfg_path),
                patch.object(fresh, "FROZEN_CFG_SHA", cfg_sha),
                patch.object(fresh, "MODEL", model_dir),
                patch.object(fresh, "COMPATIBLE_SCRIPT_REVISIONS", ()),
            ):
                fresh.panel()
                self._add_book(td, "CTRL", "no_notes_control", b, cfg_sha, cached_all=0, cached_targets=0)
                book_scratch, _ = self._add_book(td, "BOOK", "backmatter_endnotes", b, cfg_sha, cached_all=1, cached_targets=1)
                self.assertEqual(fresh.cmd_summary(SimpleNamespace()), 0)
                summary = fresh.json.loads((td / "summary.json").read_text())
                all_tot = summary["total"]["all"]
                self.assertEqual(all_tot["routed_pages"], 4)
                self.assertEqual(all_tot["pages_with_tiles"], 2)
                self.assertEqual(all_tot["whole_book_s_timing_basis"], "mixed_measured_and_estimated")
                self.assertNotIn("whole_book_s", all_tot)
                self.assertEqual(all_tot["whole_book_s_mixed"], 100.0)
                self.assertEqual(all_tot["whole_book_s_measured_only"], 50.0)
                self.assertEqual(all_tot["whole_book_s_estimated_only"], 50.0)

                # Tampering with a saved row count must fail receipt verification.
                row_path = td / "rows" / "BOOK.json"
                tampered = fresh.json.loads(row_path.read_text())
                tampered["result"]["all"]["exact"] = 99
                write_json_atomic(row_path, tampered)
                with self.assertRaisesRegex(ValueError, "all.exact disagrees"):
                    fresh.cmd_summary(SimpleNamespace())

                # Changing a binary invalidates the run fingerprint.
                Path(b["fixed"]).write_bytes(b"different-binary")
                with self.assertRaisesRegex(ValueError, "no verified scratch run"):
                    fresh.cmd_summary(SimpleNamespace())


if __name__ == "__main__":
    unittest.main()
