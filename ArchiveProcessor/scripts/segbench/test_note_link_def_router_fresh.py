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


if __name__ == "__main__":
    unittest.main()
