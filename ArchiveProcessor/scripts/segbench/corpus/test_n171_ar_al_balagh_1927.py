#!/usr/bin/env python3
"""Unit tests for the N171 Jaridat al-Balagh al-usbui (Cairo, 1927) staging script."""
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import n171_ar_al_balagh_1927 as mod


def _sample_html(body_html, rev_id=193274, authors=("Wael Khattab", "Dale J. Correa", "Jyotsna Vempati")):
    links = "".join(
        f'<div><a href="/page_version/show?page_version_id={rev_id - i}">'
        f"Dec 23, 2025 {authors[i % len(authors)]}</a></div>"
        for i in range(len(authors))
    )
    return (
        f"<table><tr><th>header</th></tr>"
        f"<tr><td>{links}</td><td><h4>page_0002</h4><div>{body_html}</div></td></tr>"
        f"</table>"
    ).encode("utf-8")


class AlBalagh1927Tests(unittest.TestCase):
    def test_extract_strips_heading_and_rlm_and_preserves_arabic(self) -> None:
        filler = " ".join(["العربية" + " " + "البلاغ"] * 220)
        raw = f"<p>العدد ٧\u200f   سنة ١٩٢٧</p><p>ال<b>بلاغ</b><br/>{filler}</p>"
        text, authors = mod.extract_reference(_sample_html(raw), 193274, 3)
        self.assertNotIn("page_0002", text)
        self.assertNotIn("\u200f", text)
        self.assertIn("العدد ٧ سنة ١٩٢٧", text)
        self.assertIn("البلاغ\n", text)
        self.assertNotIn("ال\nبلاغ", text)
        self.assertEqual(len(authors), 3)

    def test_extract_rejects_diff_markup(self) -> None:
        filler = " ".join(["البلاغ"] * 400)
        raw = f"<p><del>old</del> {filler}</p>"
        with self.assertRaises(ValueError):
            mod.extract_reference(_sample_html(raw), 193274, 3)

    def test_extract_rejects_version_mismatch_and_short_text(self) -> None:
        filler = " ".join(["البلاغ"] * 400)
        with self.assertRaises(ValueError):
            mod.extract_reference(_sample_html(f"<p>{filler}</p>", rev_id=100), 193274, 3)
        with self.assertRaises(ValueError):
            mod.extract_reference(_sample_html("<p>قصير</p>"), 193274, 3)

    def test_pinned_entries_well_formed(self) -> None:
        self.assertEqual(len(mod.PAGES), 13)
        seen_stems = set()
        for stem, issue_no, page_num, vid, nrevs, jpg_sha, html_sha in mod.PAGES:
            self.assertNotIn(stem, seen_stems)
            seen_stems.add(stem)
            self.assertIn(issue_no, mod.ISSUE_SLUGS)
            self.assertGreaterEqual(page_num, 2)
            self.assertGreater(vid, 0)
            self.assertGreaterEqual(nrevs, 5)
            self.assertEqual(len(jpg_sha), 64)
            self.assertEqual(len(html_sha), 64)


if __name__ == "__main__":
    unittest.main()
