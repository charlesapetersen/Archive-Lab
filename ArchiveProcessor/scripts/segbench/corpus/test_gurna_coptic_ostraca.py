"""Synthetic layout and normalization cases for the Gurna candidate extractor."""
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

import gurna_coptic_ostraca as gurna


class GurnaTests(unittest.TestCase):
    def letter(self):
        letter = gurna.Letter(16, "001", True)
        letter.photos = [(12, Path("synthetic.png"))]
        for row, top in enumerate((100, 120, 142, 163), 1):
            letter.rows[(12, top)] = [(80, 40, "ⲁ" * (row + 4))]
        letter.line_numbers[(12, 163)] = 4
        return letter

    def test_allowed_spacing_jitter_retains_every_line(self):
        text = gurna.extract(self.letter())
        self.assertEqual([len(line) for line in text.splitlines()], [5, 6, 7, 8])

    def test_multiple_runs_nearby_or_on_another_page_are_rejected(self):
        for extra in (((12, 188),), ((12, 240),), ((13, 101),), ((12, 240), (12, 261))):
            with self.subTest(extra=extra):
                letter = self.letter()
                for row in extra:
                    letter.rows[row] = [(80, 40, "ⲁ" * 6)]
                self.assertIsNone(gurna.extract(letter))

    def test_inline_alternate_typeface_is_rejected(self):
        letter = self.letter()
        letter.other_rows.add((12, 140))
        self.assertIsNone(gurna.extract(letter))

    def test_horizontal_space_and_overlap(self):
        letter = self.letter()
        letter.rows[(12, 100)].append((128, 9, "ⲃ"))
        self.assertEqual(gurna.extract(letter).splitlines()[0], "ⲁⲁⲁⲁⲁ ⲃ")
        letter.rows[(12, 100)].append((130, 12, "ⲅ"))
        self.assertIsNone(gurna.extract(letter))

    def test_editorial_markers_and_unclassified_symbols(self):
        self.assertEqual(gurna.diplomatic_text("ⲁ̣ [ⲃ\nⲅ] ⲁ̄ --"), "ⲁ\nⲁ̄")
        for text in ("ⲁ[ⲃ", "ⲁ 4", "ⲁ / ⲃ", "ⲁ⸢ⲃ⸣", "ⲁa"):
            with self.subTest(text=text):
                self.assertIsNone(gurna.diplomatic_text(text))

    def test_composite_inventory_is_not_treated_as_an_unsuffixed_number(self):
        for composite in ("123 + 456", "123–124", "123/124a", "123-124"):
            with self.subTest(composite=composite):
                self.assertEqual(gurna.INVENTORY.search(f"Inv. no. C.O. {composite}")[1], composite)

    def test_photo_crossing_another_heading_is_ambiguous(self):
        doc = ET.Element("pdf2xml")
        page = ET.SubElement(doc, "page", number="12")
        for identifier, (family, size) in gurna.FONTS.items():
            ET.SubElement(page, "fontspec", id=identifier, family=family, size=size)
        for top, number, inventory in ((100, 16, "001"), (250, 17, "002")):
            ET.SubElement(page, "text", top=str(top), left="80", width="40",
                          font="17").text = f"{number}. Synthetic heading"
            ET.SubElement(page, "text", top=str(top + 10), left="80", width="80",
                          font="10").text = f"Inv. no. C.O. {inventory}    Pottery"
        ET.SubElement(page, "text", top="130", left="80", width="100",
                      font="10").text = "Inv. no. C.O. 023 (editorial cross-reference)"
        ET.SubElement(page, "text", top="150", left="80", width="40",
                      font="18").text = "ⲁⲁⲁⲁ"
        ET.SubElement(page, "image", top="200", height="100", src="synthetic.png")
        with tempfile.TemporaryDirectory() as directory:
            xml = Path(directory) / "layout.xml"
            ET.ElementTree(doc).write(xml)
            letters = gurna.letters_from_layout(xml)
            self.assertEqual([letter.ambiguous_photo for letter in letters], [True, True])
            self.assertTrue(all(not letter.photos for letter in letters))
            self.assertIn((12, 150), letters[0].rows)
            page.find("fontspec").set("family", "Unexpected")
            ET.ElementTree(doc).write(xml)
            with self.assertRaisesRegex(ValueError, "font definitions"):
                gurna.letters_from_layout(xml)


if __name__ == "__main__":
    unittest.main()
