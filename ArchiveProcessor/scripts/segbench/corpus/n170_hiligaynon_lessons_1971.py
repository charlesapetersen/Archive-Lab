#!/usr/bin/env python3
"""Stage Cecile L. Motus, Hiligaynon Lessons (1971, ERIC microfiche ED239484), 11 verified pages."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import html
import io
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile

from extension_manifest import StagedPage, stage_stratum

SOURCE = 'hiligaynon-lessons-1971'
SCAN_PDF = 'micro_IA41153310_0466.pdf'
EPUB_FILE = '9780824882020_EPUB.epub'
SCAN_SHA256 = '5d02059a92bab478a4b393e9590acfe6faeb3b7efd767bcc195e03d7caf312c7'
EPUB_SHA256 = 'c6cff798e5c8845d4d6c337138b67c16511d707436e215e62115ca736e7bae8a'
PDF_OFFSET = 18  # visually verified for printed pp. 417-429: p.417=PDF 435, p.419=437, p.424=442, p.427=445, p.429=447
RENDER_DPI = 150

# 11 pages visually verified line-by-line against the rendered microfiche scans:
# - pp. 417-421: Reading Exercises 2-5 (prose narratives + comprehension questions)
# - pp. 422-424: Parallel Hiligaynon-English dialogues (two-column tables)
# - pp. 427-429: Hiligaynon songs, poems, anecdote, and riddles
# Excluded: p. 425 (EPUB OCR typo "latut" for scan "labut") and p. 426 (EPUB inserts "MISCELLANEOUS" header absent from scan).
SELECTED_PAGES = (417, 418, 419, 420, 421, 422, 423, 424, 427, 428, 429)

FIELDS = {
    'stratum': 'N170',
    'source': SOURCE,
    'collection': 'Cecile L. Motus, Hiligaynon Lessons (University of Hawaii Press, 1971; ERIC microfiche ED239484; UH Press Humanities Open Book EPUB, 2019)',
    'language': 'Hiligaynon',
    'script': 'Latn',
    'era': '1971',
    'kind': '1971 typewriter typescript reproduced on ERIC microfiche (reading exercises, parallel dialogues, songs, poems, anecdote, and riddles)',
    'doc_type': 'microfilm',
    'over_cap': False,
    'work_url': 'https://manifold.uhpress.hawaii.edu/projects/hiligaynon-lessons',
    'edition_url': 'https://archive.org/details/micro_IA41153310_0466',
    'licence': '2019 UH Press Open Access edition (NEH/Mellon Humanities Open Book Program): CC BY-NC-SA 4.0 '
               '(1971 print © University of Hawaii Press; ERIC ED239484 microfiche). Private evaluation only.',
    'licence_permits_images': False,
    'gt_origin': 'external-human-verified',
    'convention': 'Extracted deterministically from the 2019 UH Press Open Access EPUB (9780824882020_EPUB.epub, '
                  'matching the 1971 PALI typescript pagination) by splitting <body> content of s089-Chapter-065.xhtml '
                  'and s090-Chapter-066.xhtml on <span ... epub:type="pagebreak"> anchors. Preserves <ol> item numbers '
                  '(1., 2., ...); block boundaries become newlines; HTML tags stripped and entities unescaped; NBSP '
                  'normalized to space; soft hyphens removed; intra-line whitespace collapsed; NFC plain text. '
                  'Excludes printed page numbers and omits pp. 425 ("latut" for "labut") and 426 (extra section header). '
                  'Preserves authentic 1971 typescript quirks seen on the scan (e.g. "amu;", "Mayag", "Tutu", "salamit", "ahi", "mak-adtu"). '
                  'Rendered upright at 150 DPI JPEG (quality 92) from the ERIC microfiche PDF (pdf_page = print_page + 18).',
    'contamination': 'Public UH Press Open Access / ERIC ED239484 microfiche; checked against CHURRO-DS, '
                     'OmniDocBench, and baseline/extension manifests. Zero Hiligaynon strata in existing corpus.',
}

_PAGEBREAK_RE = re.compile(
    r'<span[^>]*id="pagebreak-rw_(\d+)"[^>]*epub:type="pagebreak">\s*\d+\s*</span>'
)
_BODY_RE = re.compile(r'<body[^>]*>(.*)</body>', re.S)
_OL_RE = re.compile(r'<ol[^>]*>(.*?)</ol>', re.S)
_LI_RE = re.compile(r'<li[^>]*>(.*?)</li>', re.S)
_BLOCK_END_RE = re.compile(r'</(?:p|h1|h2|h3|h4|li|tr|td|div)>|<br\s*/?>')
_TAG_RE = re.compile(r'<[^>]+>')
_BAD_CHAR_RE = re.compile(r'[\ufffd\u201a\u201e|~^`¬§¶\\]')


def _number_ordered_lists(fragment: str) -> str:
    def repl(match: re.Match[str]) -> str:
        inner = match.group(1)
        idx = 0

        def li_repl(lm: re.Match[str]) -> str:
            nonlocal idx
            idx += 1
            return f'<p>{idx}. {lm.group(1)}</p>'

        return _LI_RE.sub(li_repl, inner)

    return _OL_RE.sub(repl, fragment)


def extract_epub_pages(epub_source: Path | bytes) -> dict[int, str]:
    zf_arg: Path | io.BytesIO = io.BytesIO(epub_source) if isinstance(epub_source, (bytes, bytearray)) else epub_source
    with zipfile.ZipFile(zf_arg) as z:
        bodies = []
        for name in ('OPS/s089-Chapter-065.xhtml', 'OPS/s090-Chapter-066.xhtml'):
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
        chunk = _number_ordered_lists(parts[i + 1])
        chunk = _BLOCK_END_RE.sub('\n', chunk)
        txt = html.unescape(_TAG_RE.sub('', chunk)).replace('\xa0', ' ').replace('\u00ad', '')
        lines = [' '.join(ln.split()) for ln in txt.splitlines()]
        lines = [ln for ln in lines if ln]
        joined = '\n'.join(lines)
        if not joined or len(joined) < 700:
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
    scan_bytes = (intake / SCAN_PDF).read_bytes()
    epub_bytes = (intake / EPUB_FILE).read_bytes()
    scan_sha = sha256(scan_bytes).hexdigest()
    epub_sha = sha256(epub_bytes).hexdigest()
    if scan_sha != SCAN_SHA256:
        raise ValueError(f'Scan PDF SHA-256 mismatch: {scan_sha} != {SCAN_SHA256}')
    if epub_sha != EPUB_SHA256:
        raise ValueError(f'EPUB SHA-256 mismatch: {epub_sha} != {EPUB_SHA256}')
    texts = extract_epub_pages(epub_bytes)

    with tempfile.TemporaryDirectory(prefix='n170-render-') as tmp:
        out_dir = Path(tmp)
        pdf_snapshot = out_dir / SCAN_PDF
        pdf_snapshot.write_bytes(scan_bytes)
        with ThreadPoolExecutor(max_workers=4) as pool:
            futs = {
                pg: pool.submit(render_page_jpeg, pdf_snapshot, pg + PDF_OFFSET, out_dir)
                for pg in SELECTED_PAGES
            }
            for pg in SELECTED_PAGES:
                pdf_pg = pg + PDF_OFFSET
                yield StagedPage(
                    f'hil-p{pg:03d}',
                    futs[pg].result(),
                    texts[pg],
                    fields={
                        'source_page': str(pg),
                        'pdf_page': str(pdf_pg),
                        'item_url': f'https://archive.org/details/micro_IA41153310_0466/page/n{pdf_pg - 1}',
                        'reference_url': 'https://manifold.uhpress.hawaii.edu/projects/hiligaynon-lessons',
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
