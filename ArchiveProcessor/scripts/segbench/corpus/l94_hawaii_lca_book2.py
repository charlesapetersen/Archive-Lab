#!/usr/bin/env python3
"""Stage Hawaiʻi Land Commission Awards, Book 2 (AVAKonohiki, c. 1847–1850) Hawaiian award forms and manuscript."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import tempfile

from extension_manifest import StagedPage, stage_stratum

SOURCE = 'hawaii-lca-book2-avakonohiki'
PART1_SCAN_PDF = 'lca_volume_2_pt_1.pdf'
PART1_TXT_PDF = 'vol_2_proofread_combined_for_weebly_part1_reduced.pdf'
PART2_SCAN_PDF = 'lca_volume_2_pages_part2.pdf'
PART2_TXT_PDF = 'vol_2_proofread_combined_for_weebly_part2_reduced.pdf'

# (part, ms_page, scan_pdf_page, transcript_pdf_page)
# All 20 pages are clean Hawaiian-language Land Commission Award records with
# zero editorial brackets, parentheses, question marks, or illegible tags:
# 19 from Part 1 (pdf_page = ms_page + 3; p. 200 is a pure cursive disallowed
# claim with filled-in fee ledger) plus p. 861 from Part 2 (filled-in fee
# ledger and handwritten dates/amounts).
SELECTED = (
    (1, 165, 168, 165),
    (1, 175, 178, 175),
    (1, 200, 203, 200),
    (1, 227, 230, 227),
    (1, 253, 256, 253),
    (1, 261, 264, 261),
    (1, 363, 366, 363),
    (1, 383, 386, 383),
    (1, 387, 390, 387),
    (1, 397, 400, 397),
    (1, 403, 406, 403),
    (1, 407, 410, 407),
    (1, 409, 412, 409),
    (1, 415, 418, 415),
    (1, 431, 434, 431),
    (1, 435, 438, 435),
    (1, 439, 442, 439),
    (1, 441, 444, 441),
    (1, 443, 446, 443),
    (2, 861, 73, 76),
)
RENDER_DPI = 150

FIELDS = {
    'stratum': 'L94',
    'source': SOURCE,
    'collection': 'Hawaiʻi Land Commission Awards, Book 2 (Hawaiʻi State Archives / AVAKonohiki, c. 1847–1850)',
    'language': 'Hawaiian',
    'script': 'Latn',
    'era': '1847–1850',
    'kind': 'Printed Hawaiian legal award forms with cursive handwritten fill-ins and fee ledger tables (plus one pure cursive manuscript claim)',
    'doc_type': 'handwriting',
    'work_url': 'https://avakonohiki.weebly.com/lca-book-2.html',
    'edition_url': 'https://avakonohiki.weebly.com/lca-book-2.html',
    'licence': 'Hawaiʻi State Archives public government land records / AVAKonohiki educational transcription; '
               'rights unspecified. Private evaluation only.',
    'licence_permits_images': False,
    'gt_origin': 'external-human-verified',
    'convention': 'AVAKonohiki human transcription and team proofreading by University of Hawaiʻi students '
                  '(vol_2_proofread_combined_for_weebly_part{1,2}_reduced.pdf). Deterministic pdftotext '
                  '-layout extraction per page, collapsing only intra-line alignment whitespace while '
                  'preserving row-level fee-table alignment, page numbers, dotted leaders, and original '
                  '19th-century Hawaiian orthography (no macrons or ʻokina added). Selected only pages '
                  'with zero editorial brackets, parentheses, question marks, or illegible tags. NFC plain '
                  'text. Rendered upright at 150 DPI JPEG (quality 92) from the matching Part 1/Part 2 scans.',
    'contamination': 'Public Hawaiʻi State Archives scans and AVAKonohiki Word-derived transcript PDFs; '
                     'checked against CHURRO-DS, OmniDocBench, and baseline/extension manifests.',
}

_BAD_MARKER_RE = re.compile(r'illegible|unreadable|missing|diagram|\[|\]|\(|\)|\?', re.I)


def extract_page_text(pdf_path: Path, pdf_page: int, ms_page: int) -> str:
    raw = subprocess.check_output(
        ['pdftotext', '-layout', '-f', str(pdf_page), '-l', str(pdf_page), str(pdf_path), '-'],
        text=True,
    )
    lines = [' '.join(ln.split()) for ln in raw.replace('\f', '').splitlines()]
    lines = [ln for ln in lines if ln]
    text = '\n'.join(lines)
    if not text or '\ufffd' in text:
        raise ValueError(f'MS p.{ms_page}: empty or misdecoded text')
    if _BAD_MARKER_RE.search(text):
        raise ValueError(f'MS p.{ms_page}: unexpected editorial/uncertainty marker in transcript')
    if not text.splitlines()[0].startswith(str(ms_page)):
        raise ValueError(f'MS p.{ms_page}: expected leading page label, got {text.splitlines()[0]!r}')
    return text


def render_page_jpeg(pdf_path: Path, pdf_page: int, out_dir: Path, tag: str) -> bytes:
    prefix = out_dir / f'{tag}-{pdf_page:03d}'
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
    scan_paths = {1: intake / PART1_SCAN_PDF, 2: intake / PART2_SCAN_PDF}
    txt_paths = {1: intake / PART1_TXT_PDF, 2: intake / PART2_TXT_PDF}
    scan_shas = {p: sha256(path.read_bytes()).hexdigest() for p, path in scan_paths.items()}
    txt_shas = {p: sha256(path.read_bytes()).hexdigest() for p, path in txt_paths.items()}

    texts = {
        ms_page: extract_page_text(txt_paths[part], txt_page, ms_page)
        for part, ms_page, _scan_page, txt_page in SELECTED
    }

    with tempfile.TemporaryDirectory(prefix='l94-render-') as tmp:
        out_dir = Path(tmp)
        with ThreadPoolExecutor(max_workers=4) as pool:
            futs = {
                ms_page: pool.submit(render_page_jpeg, scan_paths[part], scan_page, out_dir, f'p{part}')
                for part, ms_page, scan_page, _txt_page in SELECTED
            }
            for part, ms_page, scan_page, txt_page in SELECTED:
                page_id = f'lca2-p{ms_page:04d}'
                img_bytes = futs[ms_page].result()
                yield StagedPage(
                    page_id,
                    img_bytes,
                    texts[ms_page],
                    fields={
                        'source_page': str(ms_page),
                        'pdf_page': str(scan_page),
                        'part': str(part),
                        'transcript_pdf_page': str(txt_page),
                        'item_url': f'https://avakonohiki.weebly.com/lca-book-2.html#p{ms_page}',
                        'reference_url': 'https://avakonohiki.weebly.com/lca-book-2.html',
                        'reference_sha256': txt_shas[part],
                        'source_pdf_sha256': scan_shas[part],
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
