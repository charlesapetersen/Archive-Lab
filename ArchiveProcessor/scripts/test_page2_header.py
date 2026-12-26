#!/usr/bin/env python3
"""W49.proc-s448-verify (S-448): the two on-disk checkers of Processor output read page 2's header from the XMP, or
inline from an older file, and still fail a file with neither. Scratch PDFs only; run by test-finder-tags.sh."""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import journey_bulk_ocr_check as J  # noqa: E402
import tier2_assert as T  # noqa: E402
from pypdf import PdfReader  # noqa: E402
from page2_fixture import write_pair  # noqa: E402

HEADER = ['Extracted text.', 'IMG_1.jpg', 'Gemini · Flash · 1 May 2026', 'Classification: Document Start']
CARRIED = ['', '\n'.join(HEADER)]
BODY = ['Dear Sir,', 'the letter body']
# name: (page 2's lines, the XMP list, whether page 2 is a good one[, the XMP roles])
CASES = {
    'carried': (BODY, CARRIED, True),
    'carried, the reading starts like a header': (['Extracted text.'] + BODY, CARRIED, True),
    'inline': (HEADER + [''] + BODY, None, True),
    'a list that does not fit, inline': (HEADER + [''] + BODY, CARRIED[1:], True),
    'no header': (BODY, None, False),
    'an empty list entry': (BODY, ['', ''], False),
    'a list that does not fit, no inline': (BODY, CARRIED[1:], False),
    'carried, no body': ([], CARRIED, False),
    'inline, no body': (HEADER, None, False),
    'carried, no provenance line': (BODY, ['', 'Extracted text.\nIMG_1.jpg'], False),
    'no header, the reading starts like one': (['Extracted text.'] + BODY, None, False),
    'carried, no roles': (BODY, CARRIED, False, None),
    'carried, the wrong role': (BODY, CARRIED, False, ('image', 'searchable')),
}


class Page2Header(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.pdf = os.path.join(self.root, 'IMG_1.pdf')

    def journey(self, source, classification):
        header, body = J.page2_parts(PdfReader(self.pdf))
        fails = []
        return J.check_page2(header, body, source, classification, fails, 'x'), fails

    def test_journey_check(self):
        for name, (lines, headers, good, *roles) in CASES.items():
            with self.subTest(name):
                write_pair(self.pdf, lines, headers, *roles)
                prov, fails = self.journey('IMG_1.jpg', 'document_start')
                self.assertEqual(not fails, good, fails)
                if good:
                    self.assertEqual(prov, HEADER[2])

    def test_journey_check_names_each_wrong_header_line(self):
        write_pair(self.pdf, BODY, CARRIED)
        _, fails = self.journey('IMG_2.jpg', 'box_label')
        self.assertEqual(len(fails), 2, fails)   # the name and the classification

    def test_tier2_assert(self):
        with open(os.path.join(self.root, 'manifest.tsv'), 'w', encoding='utf-8') as f:
            f.write('# provider scratch\nIMG_1.pdf\tdocument_start\tsucceeded\n')
        catalogue = ({'fileID': 'f', 'fileFields': {}}, {'id': 'd', 'ownerFileID': 'f', 'fields': {}})
        for name, (lines, headers, good, *roles) in CASES.items():
            with self.subTest(name):
                write_pair(self.pdf, lines, headers, *roles)
                out = io.StringIO()
                with mock.patch.object(T, 'read_catalogue', lambda _: catalogue), \
                        mock.patch.object(sys, 'argv', ['tier2_assert.py', self.root, 'none']), \
                        contextlib.redirect_stdout(out):
                    rc = T.main()
                self.assertEqual(rc, 0 if good else 1, out.getvalue())


if __name__ == '__main__':
    unittest.main()
