"""Tests for phase2_copies: the picture comparison and which copy of a page is kept."""

import io
import random
import unittest

from PIL import Image, ImageDraw, ImageFilter

import phase2_copies as PC
from phase2_segment import Page, Strip


def page(seed: int, *, slip=False, size=(1500, 2000), quality=90, blur=0.0, shift=0) -> bytes:
    rng = random.Random(seed)
    image = Image.new("L", (1500, 2000), 205)
    draw = ImageDraw.Draw(image)
    for line in range(150, 1850, 45):
        x = 150
        while x < 1300:
            width = rng.randint(25, 130)
            draw.rectangle((x + shift, line + shift, x + width + shift, line + 20 + shift), fill=40)
            x += width + 20
    if slip:
        draw.rectangle((700, 1100, 1250, 1500), fill=235)
    image = image.resize(size).filter(ImageFilter.GaussianBlur(blur))
    out = io.BytesIO()
    image.save(out, "JPEG", quality=quality)
    return out.getvalue()


class CompareTests(unittest.TestCase):
    def test_a_smaller_softer_copy_is_the_same_page(self):
        result = PC.compare(page(1), page(1, size=(900, 1200), quality=45, blur=0.8, shift=6))
        self.assertTrue(result["same"], result)

    def test_a_turned_copy_is_the_same_page(self):
        with Image.open(io.BytesIO(page(1))) as image:
            out = io.BytesIO()
            image.rotate(90, expand=True).save(out, "JPEG")
        self.assertTrue(PC.compare(page(1), out.getvalue())["same"])

    def test_another_page_of_the_same_layout_is_not(self):
        self.assertFalse(PC.compare(page(1), page(2))["same"])

    def test_a_slip_laid_over_the_page_is_not(self):
        result = PC.compare(page(1), page(1, slip=True))
        self.assertFalse(result["same"], result)

    def test_other_proportions_and_blank_pages_are_not(self):
        self.assertEqual(PC.compare(page(1), page(1, size=(1500, 1500)))["reason"], "different proportions")
        blank = io.BytesIO()
        Image.new("L", (1500, 2000), 205).save(blank, "JPEG")
        self.assertFalse(PC.compare(blank.getvalue(), blank.getvalue())["same"])


class DecideTests(unittest.TestCase):
    def setUp(self):
        self.pixels = {"a": [2000, 1500], "b": [4000, 3000], "c": [2000, 1500], "d": [2000, 1500], "x": [9000, 9000]}
        entries = [{"documentUUID": u, "sourceTree": "t", "manifestPath": f"{u}.jpg", "bytes": 10 + i,
                    "derivedRelativePath": f"{u}.pdf", "tags": ["Kept"] + (["Only A"] if u == "a" else [])}
                   for i, u in enumerate("abcdx")]
        self.manifest = {"entries": entries, "sourceRootByTree": {"t": "/t"}, "backupRoot": "/b"}
        self.pages = {u: Page(u, f"sha-{u}", "IMG") for u in "abcdx"}

    def decide(self, *matches):
        pairs = [(self.pages[c], self.pages[o]) for c, o, _ in matches]
        rows = {(f"sha-{c}", f"sha-{o}"): {"same": same, "whole": .99, "part": .9, "reason": None if same else "different pictures"}
                for c, o, same in matches}
        return PC.decide(self.manifest, pairs, rows, size=lambda p: self.pixels[p.stem])

    def test_the_largest_of_three_copies_is_kept(self):
        result = self.decide(("b", "a", True), ("c", "a", True))
        self.assertEqual([(r["documentUUID"], r["keptUUID"]) for r in result["skipped"]], [("a", "b"), ("c", "b")])
        self.assertEqual(result["skipped"][0]["tagsOnlyOnSkipped"], ["Only A"])
        self.assertEqual(result["skipped"][0]["keptManifestPath"], "b.jpg")

    def test_equal_pixels_keep_the_larger_file(self):
        self.assertEqual(self.decide(("d", "a", True))["skipped"][0]["documentUUID"], "a")

    def test_a_failed_comparison_converts_both_even_when_larger(self):
        result = self.decide(("x", "a", False), ("b", "a", True))
        self.assertEqual([r["documentUUID"] for r in result["skipped"]], ["a"])
        self.assertEqual([r["documentUUID"] for r in result["convertBoth"]], ["x"])

    def test_an_unreadable_picture_is_a_failed_comparison(self):
        class Broken:
            def image(self, sha):
                raise ValueError("damaged")
        row = PC.measure(self.pages["a"], self.pages["b"], Broken())
        self.assertFalse(row["same"])
        self.assertIn("damaged", row["reason"])

    def test_pairs_come_from_the_linked_strips(self):
        first, second = Strip("one", [self.pages["a"]]), Strip("two", [self.pages["b"]])
        second.twins[0] = (first, 0)
        target = type("T", (), {"units": [first, "lone", second]})()
        self.assertEqual(PC.pairs_of([target]), [(self.pages["b"], self.pages["a"])])


if __name__ == "__main__":
    unittest.main()
