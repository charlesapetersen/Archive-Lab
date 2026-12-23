#!/usr/bin/env python3
"""Stage Ho-min Sohn & Anthony F. Tawerilmang, Woleaian-English Dictionary (1976), 20 clean pages."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import html
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile

from extension_manifest import StagedPage, stage_stratum

SOURCE = 'woleaian-dictionary-1976'
SCAN_PDF = 'wooleaian_dictionary.pdf'
EPUB_FILE = '9780824882266_EPUB.epub'
PDF_OFFSET = 22  # verified: printed p.3 = PDF p.25, p.10 = p.32, p.22 = p.44, p.25 = p.47
RENDER_DPI = 150

# 20 consecutive clean Woleaian-led dictionary pages from printed pp. 3–25,
# excluding pp. 17 (U+201A low-9 quote speck), 20 (U+00EF faifïl speck),
# and 23 (U+00ED speck).
SELECTED_PAGES = (
    3, 4, 5, 6, 7, 8, 9, 10, 11, 12,
    13, 14, 15, 16, 18, 19, 21, 22, 24, 25,
)

FIELDS = {
    'stratum': 'L96',
    'source': SOURCE,
    'collection': 'Ho-min Sohn & Anthony F. Tawerilmang, Woleaian-English Dictionary (University Press of Hawaii, 1976; UH Press Humanities Open Book EPUB, 2019)',
    'language': 'Woleaian / English',
    'script': 'Latn',
    'era': '1976',
    'kind': 'Two-column bilingual dictionary print (Woleaian-English, with subscripts, smallcaps POS labels, italics, and bracketed glosses)',
    'doc_type': 'print',
    'work_url': 'https://manifold.uhpress.hawaii.edu/projects/woleaian-english-dictionary',
    'edition_url': 'https://scholarspace.manoa.hawaii.edu/items/woleaian-english-dictionary',
    'licence': '2019 UH Press Open Access edition (NEH/Mellon Humanities Open Book Program): CC BY-NC-SA 4.0 '
               '(1976 print © The University Press of Hawaii). Private evaluation only.',
    'licence_permits_images': False,
    'gt_origin': 'external-human-verified',
    'convention': 'Extracted deterministically from the 2019 UH Press Open Access EPUB (9780824882266_EPUB.epub, '
                  'source print ISBN 9780824804152) by splitting <body> content of s010–s012 XHTML files on '
                  '<span class="pagebreak-rw" id="pagebreak-rw_N" epub:type="pagebreak"> anchors matching '
                  'the 1976 print pagination. Block boundaries become newlines; HTML tags stripped and entities '
                  'unescaped; NBSP normalized to space; intra-line whitespace collapsed; NFC plain text. '
                  'Excludes running headers and printed page numbers, and omits pp. 17, 20, and 23 where '
                  'digitization speck artifacts (U+201A, U+00EF, U+00ED) were detected. Rendered upright at '
                  '150 DPI JPEG (quality 92) from the 1976 facsimile PDF (pdf_page = print_page + 22).',
    'contamination': 'Public UH Press Open Access / JSTOR / Tekinged dictionary; checked against CHURRO-DS, '
                     'OmniDocBench, and baseline/extension manifests. Zero Micronesian languages in CHURRO-DS.',
}

_PAGEBREAK_RE = re.compile(
    r'<span\s+class="pagebreak-rw"\s+id="pagebreak-rw_(\d+)"\s+epub:type="pagebreak">\s*\d+\s*</span>'
)
_BODY_RE = re.compile(r'<body[^>]*>(.*)</body>', re.S)
_BLOCK_END_RE = re.compile(r'</(?:p|h1|h2|h3|li|tr)>|<br\s*/?>')
_TAG_RE = re.compile(r'<[^>]+>')
_BAD_CHAR_RE = re.compile(r'[\ufffd\u201a\u00ef\u00ed|~^`¬§¶]')


def extract_epub_pages(epub_path: Path) -> dict[int, str]:
    with zipfile.ZipFile(epub_path) as z:
        bodies = []
        for name in sorted(z.namelist()):
            if name.endswith('.xhtml') and any(k in name for k in ('s010-', 's011-', 's012-')):
                raw = z.read(name).decode('utf-8')
                m = _BODY_RE.search(raw)
                if not m:
                    raise ValueError(f'Missing <body> in {name}')
                bodies.append(m.group(1))
    full = '\n'.join(bodies)
    parts = _PAGEBREAK_RE.split(full)
    pages: dict[int, str] = {}
    for i in range(1, len(parts), 2):
        pg = int(parts[i])
        if pg not in SELECTED_PAGES:
            continue
        chunk = _BLOCK_END_RE.sub('\n', parts[i + 1])
        txt = html.unescape(_TAG_RE.sub('', chunk)).replace('\xa0', ' ')
        lines = [' '.join(ln.split()) for ln in txt.splitlines()]
        lines = [ln for ln in lines if ln]
        joined = '\n'.join(lines)
        if not joined or len(joined) < 1500:
            raise ValueError(f'Printed p.{pg}: unexpectedly short text ({len(joined)} chars)')
        bad = _BAD_CHAR_RE.search(joined)
        if bad:
            raise ValueError(f'Printed p.{pg}: unexpected artifact character {bad.group(0)!r}')
        pages[pg] = joined
    missing = set(SELECTED_PAGES) - set(pages)
    if missing:
        raise ValueError(f'Missing pages in EPUB: {sorted(missing)}')
    return pages


def render_page_jpeg(pdf_path: Path, pdf_page: int, out_dir: Path) -> bytes:
    prefix = out_dir / f'p-{pdf_page:03d}'
    subprocess.run(
        [
            'pdftoppm', '-jpeg', '-jpegopt', 'quality=92', '-singlefile', '-r', str(RENDER_DPI),
            '-f', str(pdf_page), '-l', str(pdf_page),
            str(pdf_path), str(prefix),
        ],
        check=True,
    )
    return prefix.with_suffix('.jpg').read_bytes()


def draw(intake: Path):
    scan_path = intake / SCAN_PDF
    epub_path = intake / EPUB_FILE
    scan_sha = sha256(scan_path.read_bytes()).hexdigest()
    epub_sha = sha256(epub_path.read_bytes()).hexdigest()
    texts = extract_epub_pages(epub_path)

    with tempfile.TemporaryDirectory(prefix='l96-render-') as tmp:
        out_dir = Path(tmp)
        with ThreadPoolExecutor(max_workers=4) as pool:
            futs = {
                pg: pool.submit(render_page_jpeg, scan_path, pg + PDF_OFFSET, out_dir)
                for pg in SELECTED_PAGES
            }
            for pg in SELECTED_PAGES:
                pdf_pg = pg + PDF_OFFSET
                yield StagedPage(
                    f'woe-p{pg:03d}',
                    futs[pg].result(),
                    texts[pg],
                    fields={
                        'source_page': str(pg),
                        'pdf_page': str(pdf_pg),
                        'item_url': f'https://tekinged.com/books/woleaian_dict/pdfs/wooleaian_dictionary.pdf#page={pdf_pg}',
                        'reference_url': 'https://manifold.uhpress.hawaii.edu/projects/woleaian-english-dictionary',
                        'reference_sha256': epub_sha,
                        'source_pdf_sha256': scan_sha,
                    },
                    suffix='.jpg',
                )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--intake', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--verify', action='store_true', help='verify against the reviewed draw pin')
    args = parser.parse_args()
    if args.out.exists():
        parser.error('--out must be a new directory')
    stage_stratum(args.out, draw(args.intake), fields=FIELDS, verify=args.verify)


if __name__ == '__main__':
    main()
