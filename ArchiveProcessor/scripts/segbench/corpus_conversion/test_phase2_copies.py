"""Tests for phase2_copies: the picture comparison and which copy of a page is kept."""

import io
import json
from pathlib import Path
import random
import tempfile
import unittest
from unittest import mock

from PIL import Image, ImageDraw, ImageFilter, UnidentifiedImageError

import phase2_copies as PC
from phase2_segment import Page, Strip


def page(seed: int, *, slip=None, size=(1500, 2000), quality=90, blur=0.0, shift=0) -> bytes:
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
        draw.rectangle(slip, fill=235)
    image = image.resize(size).filter(ImageFilter.GaussianBlur(blur))
    out = io.BytesIO()
    image.save(out, "JPEG", quality=quality)
    return out.getvalue()


def same(first: bytes, second: bytes) -> bool:
    return PC.verdict(PC.compare(first, second)) is None


class CompareTests(unittest.TestCase):
    def test_a_smaller_softer_copy_is_the_same_page(self):
        self.assertTrue(same(page(1), page(1, size=(900, 1200), quality=45, blur=0.8, shift=6)))

    def test_a_turned_copy_is_the_same_page(self):
        with Image.open(io.BytesIO(page(1))) as image:
            out = io.BytesIO()
            image.rotate(90, expand=True).save(out, "JPEG")
        self.assertTrue(same(page(1), out.getvalue()))

    def test_another_page_of_the_same_layout_is_not(self):
        self.assertFalse(same(page(1), page(2)))

    def test_a_slip_laid_over_the_page_is_not(self):
        self.assertFalse(same(page(1), page(1, slip=(700, 1100, 1250, 1500))))

    def test_a_note_at_the_right_or_bottom_edge_is_not(self):
        for slip in ((1255, 900, 1330, 1150), (500, 1780, 900, 1850)):
            self.assertFalse(same(page(1), page(1, slip=slip)), slip)
        for length in (479, 480, 481, 640, 60):
            covered = {n for s in PC.starts(length) for n in range(s, s + PC.TILE)}
            self.assertTrue(covered >= set(range(length)), length)

    def test_a_dark_tab_over_faintly_shaded_paper_is_not(self):
        def shaded(tab: bool) -> bytes:
            with Image.open(io.BytesIO(page(1))) as image:
                image = image.convert("L")
                image.paste(Image.linear_gradient("L").resize((1500, 500)).point(lambda v: 200 + v // 25), (0, 1000))
                if tab:
                    ImageDraw.Draw(image).rectangle((600, 1300, 900, 1500), fill=60)
                out = io.BytesIO()
                image.save(out, "JPEG", quality=95)
                return out.getvalue()
        self.assertTrue(same(shaded(False), shaded(False)))
        self.assertFalse(same(shaded(False), shaded(True)))
        self.assertFalse(same(shaded(True), shaded(False)))

    def test_a_straightened_copy_with_filled_corners_is_the_same_page(self):
        with Image.open(io.BytesIO(page(1))) as image:
            out = io.BytesIO()
            image.convert("RGB").rotate(4, fillcolor=(150, 150, 150)).crop((40, 40, 1460, 1960)).save(out, "JPEG")
        row = PC.compare(page(1), out.getvalue())
        self.assertIsNone(PC.verdict(row), row)
        self.assertGreater(row["copyShown"], .98)

    def test_a_crop_says_how_much_of_the_page_it_leaves_out(self):
        with Image.open(io.BytesIO(page(1))) as image:
            out = io.BytesIO()
            image.crop((0, 0, 1500, 1500)).save(out, "JPEG")
        row = PC.compare(page(1), out.getvalue())
        self.assertIsNone(PC.verdict(row), row)
        self.assertAlmostEqual(row["originalShown"], .75, delta=.02)
        self.assertGreater(row["copyShown"], .98)

    def test_a_flat_grey_scan_is_not_taken_for_a_filled_corner(self):
        flat = io.BytesIO()
        Image.new("RGB", (900, 1200), (205, 205, 205)).save(flat, "JPEG")
        self.assertTrue(PC.load(flat.getvalue())[1].all())

    def test_blank_pages_are_not(self):
        blank = io.BytesIO()
        Image.new("L", (1500, 2000), 205).save(blank, "JPEG")
        self.assertFalse(same(blank.getvalue(), blank.getvalue()))


class DecideTests(unittest.TestCase):
    def setUp(self):
        self.shown, self.copy_shown = {}, {}
        self.pixels = {"a": [2000, 1500], "b": [4000, 3000], "c": [2000, 1500], "d": [2000, 1500], "x": [9000, 9000]}
        entries = [{"documentUUID": u, "sourceTree": "t", "manifestPath": f"{u}.jpg", "bytes": 10 + i,
                    "derivedRelativePath": f"{u}.pdf", "newMaterial": True, "tags": ["Kept"] + (["Only A"] if u == "a" else [])}
                   for i, u in enumerate("abcdx")]
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for u in "abcdx":
            (self.root / f"{u}.jpg").touch()
        self.manifest = {"entries": entries, "sourceRootByTree": {"t": folder.name}, "backupRoot": folder.name}
        self.pages = {u: Page(u, f"sha-{u}", "IMG") for u in "abcdx"}

    def size(self, path):
        return self.pixels[path.stem]

    def decide(self, *matches):
        pairs = [(self.pages[c], self.pages[o]) for c, o, _ in matches]
        rows = {(f"sha-{c}", f"sha-{o}"): {"part": .9 if same else .5, "turn": 0, "detail": 9,
                                                "originalShown": self.shown.get(c, 1), "copyShown": self.copy_shown.get(c, 1)}
                for c, o, same in matches}
        return PC.decide(self.manifest, pairs, rows, size=self.size)

    def test_the_original_keeps_its_place_and_takes_the_largest_image(self):
        result = self.decide(("b", "a", True), ("c", "a", True))
        self.assertEqual([(r["documentUUID"], r["keptUUID"]) for r in result["skipped"]], [("b", "a"), ("c", "a")])
        self.assertEqual([(r["documentUUID"], r["imageFrom"]["manifestPath"]) for r in result["largerImages"]],
                         [("a", "b.jpg")])

    def test_a_missing_volume_stops_the_run_and_a_damaged_file_does_not(self):
        with mock.patch.object(self, "size", side_effect=UnidentifiedImageError("damaged")):
            self.assertEqual(len(self.decide(("b", "a", True))["convertBoth"]), 1)
        with mock.patch.object(self, "size", side_effect=OSError(5, "Input/output error")), self.assertRaises(OSError):
            self.decide(("b", "a", True))
        (self.root / "b.jpg").unlink()
        with self.assertRaises(FileNotFoundError):
            self.decide(("b", "a", True))

    def test_a_main_corpus_file_is_never_skipped(self):
        for entry in self.manifest["entries"]:
            if entry["documentUUID"] in "cd":
                del entry["newMaterial"]
        result = self.decide(("b", "a", True), ("c", "a", True), ("d", "a", True))
        self.assertEqual([(r["documentUUID"], r["keptUUID"]) for r in result["skipped"]], [("a", "c"), ("b", "c")])
        self.assertEqual(result["skipped"][0]["tagsOnlyOnSkipped"], ["Only A"])

    def test_equal_pixels_take_the_larger_file(self):
        self.assertEqual(self.decide(("d", "a", True))["largerImages"][0]["imageFrom"]["documentUUID"], "d")

    def test_a_larger_image_that_crops_the_page_converts_both(self):
        self.shown = {"b": .8}
        result = self.decide(("b", "a", True), ("c", "a", True))
        self.assertEqual((result["skipped"], result["largerImages"]), ([], []))
        self.assertEqual([r["documentUUID"] for r in result["convertBoth"]], ["b", "c"])
        self.shown = {"c": .8}   # a smaller crop is simply the copy that is skipped
        self.pixels["c"] = [100, 100]
        self.assertEqual([r["documentUUID"] for r in self.decide(("c", "a", True))["skipped"]], ["c"])

    def test_a_file_that_cannot_be_measured_converts_both(self):
        del self.pixels["b"]
        result = self.decide(("b", "a", True), ("c", "a", True))
        self.assertEqual(result["skipped"], [])
        self.assertEqual([r["documentUUID"] for r in result["convertBoth"]], ["b", "c"])

    def test_a_failed_comparison_converts_both_even_when_larger(self):
        result = self.decide(("x", "a", False), ("b", "a", True))
        self.assertEqual([r["documentUUID"] for r in result["skipped"]], ["b"])
        self.assertEqual([r["documentUUID"] for r in result["convertBoth"]], ["x"])

    def test_an_unreadable_picture_is_a_failed_comparison(self):
        class Broken:
            def image(self, sha):
                raise ValueError("damaged")
        row = PC.measure(self.pages["a"], self.pages["b"], Broken())
        self.assertIn("damaged", PC.verdict(row))

    def test_a_disk_error_stops_the_run_and_is_not_remembered(self):
        class Gone:
            def image(self, sha):
                raise OSError("device not configured")
        with self.assertRaises(OSError):
            PC.measure(self.pages["a"], self.pages["b"], Gone())

    def test_what_two_copies_each_leave_out_is_added_up(self):
        self.shown = {"b": .98}
        self.copy_shown = {"c": .98}
        self.assertEqual(self.decide(("b", "a", True), ("c", "a", True))["skipped"], [])

    def test_pairs_come_from_the_linked_strips(self):
        first, second = Strip("one", [self.pages["a"]]), Strip("two", [self.pages["b"]])
        second.twins[0] = (first, 0)
        target = type("T", (), {"units": [first, "lone", second]})()
        self.assertEqual(PC.pairs_of([target]), [(self.pages["b"], self.pages["a"])])

    def test_a_copy_of_a_copy_is_compared_with_the_first_original(self):
        strips = [Strip(u, [self.pages[u]]) for u in "abc"]
        strips[1].twins[0], strips[2].twins[0] = (strips[0], 0), (strips[1], 0)
        target = type("T", (), {"units": strips})()
        self.assertEqual(PC.pairs_of([target]), [(self.pages[u], self.pages["a"]) for u in "bc"])

    def test_a_measurement_made_another_way_is_not_reused(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "rows.jsonl")
            path.write_text("\n".join(json.dumps({"copySHA": c, "originalSHA": "o", "measure": m})
                                      for c, m in (("new", PC.MEASURE), ("old", [320]))) + '\n{"copySHA": "cut')
            self.assertEqual(list(PC.read_rows(path)), [("new", "o")])


if __name__ == "__main__":
    unittest.main()
