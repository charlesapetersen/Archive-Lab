"""Offline unit tests for n119_mt_nomocrat.py."""
from __future__ import annotations

import unittest

import n119_mt_nomocrat as M


class NomocratMalteseTests(unittest.TestCase):
    def test_extract_page_text_orders_text_caption_footnote(self):
        item = {
            "page": {"page_fname": "0050-009.jpg", "document_id": "0050", "page_id": "009"},
            "channels": {
                "Footnote": [{"language": "Maltese", "transcription": "¹ " + "Nota " * 40}],
                "Caption": [{"language": "Maltese", "transcription": "Figura waħda"}],
                "Text": [{"language": "Maltese", "transcription": "Test prinċipali " * 40}],
            },
        }
        text, reason = M.extract_page_text(item)
        self.assertEqual(reason, "")
        self.assertIsNotNone(text)
        self.assertLess(text.index("Test prinċipali"), text.index("Figura waħda"))
        self.assertLess(text.index("Figura waħda"), text.index("¹ Nota"))

    def test_extract_page_text_rejects_mixed_or_short_or_unexpected_channel(self):
        mixed = {
            "page": {"page_fname": "x.jpg", "document_id": "1", "page_id": "1"},
            "channels": {
                "Text": [
                    {"language": "Maltese", "transcription": "a" * 500},
                    {"language": "Mixed", "transcription": "b"},
                ]
            },
        }
        self.assertIsNone(M.extract_page_text(mixed)[0])
        short = {
            "page": {"page_fname": "x.jpg", "document_id": "1", "page_id": "1"},
            "channels": {"Text": [{"language": "Maltese", "transcription": "qasir"}]},
        }
        self.assertIsNone(M.extract_page_text(short)[0])
        weird = {
            "page": {"page_fname": "x.jpg", "document_id": "1", "page_id": "1"},
            "channels": {"Table": [{"language": "Maltese", "transcription": "a" * 500}]},
        }
        self.assertIsNone(M.extract_page_text(weird)[0])

    def test_select_rows_sorts_by_page_fname(self):
        items = [
            {
                "page": {"page_fname": "0020-001.jpg", "document_id": "0020", "page_id": "001"},
                "channels": {"Text": [{"language": "Maltese", "transcription": "ċ" * 450}]},
            },
            {
                "page": {"page_fname": "0005-002.jpg", "document_id": "0005", "page_id": "002"},
                "channels": {"Text": [{"language": "Maltese", "transcription": "ħ" * 450}]},
            },
        ]
        selected = M.select_rows(items)
        self.assertEqual([x[0]["page"]["page_fname"] for x in selected], ["0005-002.jpg", "0020-001.jpg"])


if __name__ == "__main__":
    unittest.main()
