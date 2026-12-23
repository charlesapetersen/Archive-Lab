"""Regression checks for the pinned Old Albanian Matranga (1592) TITUS parser."""
import unittest

from n129_sq_matranga import folio_text


class MatrangaFolioTests(unittest.TestCase):
    def test_drops_interlinear_gloss_and_normalizes_spacing_acute(self):
        body = (
            '<span id=h5><!Level 5>Line: 1<A NAME="Matr._Dottr._C1_12_1">&nbsp;</A></sPAN>'
            '<span id=bual16><a id=bual16 href="javascript:ci(4124,\'ditte\')">díttæ</a> , '
            '<a id=bual16 href="javascript:ci(4124,\'se\')">sæ´</a></span><span id=n16>'
            '<BR><span id=butoi16><a id=butoi16 href="javascript:ci(1052,\'ditte\')">dittë</a> '
            '<a id=butoi16 href="javascript:ci(1052,\'se\')">së</a></span><span id=n16>'
            '<BR><span id=h5><!Level 5>Line: 2<A NAME="Matr._Dottr._C1_12_2">&nbsp;</A></sPAN>'
            '<span id=weit16><a id=weit16 href="javascript:ci(16,\'che\')">che</a> '
            '<a id=weit16 href="javascript:ci(16,\'detto\')">detto?</a></span>'
        )
        self.assertEqual(folio_text("12r", body), "díttæ , sǽ\nche detto?")

    def test_rejects_editorial_markup_and_stray_cyrillic(self):
        for bad in ("[added]", "{note}", "word*", "t\u044a", "\ue000"):
            body = f'<!Level 5>Line: 1<A NAME="x">&nbsp;</A></sPAN><span>{bad}</span>'
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                folio_text("12r", body)
