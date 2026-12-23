"""Regression checks for the pinned Lithuanian diplomatic edition parser."""
import unittest

from n121_lt_milkus import body_text


class MilkusBodyTests(unittest.TestCase):
    def test_preserves_line_order_and_applies_published_unicode_equivalents(self):
        plain = "\n\n\ue50b \ue50e \uea8c \uee92 \uee93 ſ ß =\n\nSecond line.\n"
        numbered = (
            "4\t―\t\n\nMKP 4₁    \ue50b \ue50e \uea8c \uee92 \uee93 ſ ß =\n"
            "MKP 4₂    Second line.\n\n\tcatchword"
        )
        self.assertEqual(body_text(4, plain, numbered), "I̷ i̷ u̷ Ʒ́ ʒ́ ſ ß =\nSecond line.")

    def test_rejects_wrong_printed_page_or_line(self):
        with self.assertRaisesRegex(ValueError, "page header"):
            body_text(4, "One line.", "5\t―\t\nMKP 4₁    One line.\n\tcatchword")
        with self.assertRaisesRegex(ValueError, "at line 1"):
            body_text(4, "One line.", "4\t―\t\nMKP 4₂    One line.\n\tcatchword")

    def test_odd_page_header_and_required_footer(self):
        self.assertEqual(body_text(5, "Body.", "\t―\t5\nMKP 5₁    Body.\n\tcatchword"), "Body.")
        with self.assertRaisesRegex(ValueError, "tabbed page footer"):
            body_text(5, "Body.", "\t―\t5\nMKP 5₁    Body.\nMKP 5₂    Additional body line.")

    def test_rejects_editorial_markup_and_unknown_private_use_code(self):
        for line in ("[Added]", "\ue000"):
            with self.subTest(line=line), self.assertRaisesRegex(ValueError, "markup or unmapped glyph"):
                body_text(4, line, f"4\t―\t\nMKP 4₁    {line}\n\tcatchword")
