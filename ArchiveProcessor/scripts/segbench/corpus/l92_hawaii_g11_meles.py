#!/usr/bin/env python3
"""Stage Hawaiʻi State Archives G-Book 11 (Mele for the Aliʻi, MFL 42, 1855–1874) from the Moʻopono vetted edition."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import tempfile

from extension_manifest import StagedPage, stage_stratum

SOURCE = 'hawaii-state-archives-g11-meles'
PDF_NAME = 'G-11_Meles.pdf'
TXT_NAME = 'G-11_Moopono_vetted_transcript.txt'
# Unbroken span MS pp. 33–66 where pdf_page = ms_page - 5, excluding pages with
# Transcriber's Notes, [illegible], [missing], inline insertions [^...], or blanks.
SELECTED = (
    33, 34, 36, 37,
    43, 44, 45, 46, 47, 48, 49, 50, 51, 52,
    56, 57, 58, 59, 60, 61,
)
PDF_OFFSET = -5
RENDER_DPI = 200

FIELDS = {
    'stratum': 'L92',
    'source': SOURCE,
    'collection': 'Mele for the Aliʻi (G-Book 11), Hawaiʻi State Archives, Hawaiian Genealogy Books, MFL 42, Book No. 11, 1855–1874',
    'language': 'Hawaiian',
    'script': 'Latn',
    'era': '1855–1874',
    'kind': 'Handwritten Hawaiian royal chant (mele) notebook',
    'doc_type': 'handwriting',
    'work_url': 'https://hawaiianancestry.weebly.com/g-book-descriptions-and-downloads/previous/4',
    'edition_url': 'https://hawaiinuiakea.contentdm.oclc.org/digital/collection/p16093coll6/id/660/',
    'licence': 'Hawaiʻi State Archives / Moʻopono Hawaiʻinuiākea educational digital edition; '
               'rights reserved or unspecified. Private evaluation only.',
    'licence_permits_images': False,
    'gt_origin': 'external-human-verified',
    'convention': 'Moʻopono Hawaiʻinuiākea human transcription (Kalani Simeona) vetted by '
                  'Kawohi Adversalo, Kāwika Aspili, Mililani Magee, and Kamalu Abad '
                  '(CONTENTdm p16093coll6/748). Deterministic extraction between manuscript '
                  'Page N headers, stripping only inline ASCII search glosses in square '
                  'brackets (e.g. "ʻlii [alii]" -> "ʻlii") and collapsing intra-line '
                  'alignment whitespace while preserving line breaks, page numbers, stanza '
                  'numbers, and poetic headers. NFC plain text. No corrections or re-keying '
                  'applied. Rendered upright at 200 DPI from G-11_Meles.pdf.',
    'contamination': 'Public Hawaiʻi State Archives scan and Moʻopono CONTENTdm edition; '
                     'checked against CHURRO-DS, OmniDocBench, and baseline/extension manifests.',
}

_GLOSS_RE = re.compile(r'\s*\[[^\]]+\]')
_PAGE_HEADER_RE = re.compile(r'^\s*\[?Page\s+(\d+(?:-\d+)?)\]?\s*$')
_BAD_MARKER_RE = re.compile(r'illegible|missing|symbol|blank|\[\^|\[\(', re.I)


def parse_pages(raw_text: str) -> dict[int, str]:
    raw_pages: dict[str, list[str]] = {}
    current = None
    for line in raw_text.splitlines():
        m = _PAGE_HEADER_RE.match(line)
        if m:
            current = m.group(1)
            raw_pages[current] = []
        elif current is not None:
            raw_pages[current].append(line)

    cleaned: dict[int, str] = {}
    for number in SELECTED:
        key = str(number)
        if key not in raw_pages:
            raise ValueError(f'MS p.{number}: missing from transcript')
        body = '\n'.join(raw_pages[key]).strip()
        if 'Transcriber' in body or _BAD_MARKER_RE.search(body):
            raise ValueError(f'MS p.{number}: unexpected editorial or damaged marker')
        lines = []
        for raw_line in body.splitlines():
            stripped = _GLOSS_RE.sub('', raw_line)
            norm = ' '.join(stripped.split())
            if norm:
                lines.append(norm)
        text = '\n'.join(lines)
        if not text or '\ufffd' in text or '[' in text or ']' in text:
            raise ValueError(f'MS p.{number}: empty, misdecoded, or residual bracket')
        cleaned[number] = text
    return cleaned


def render_page_jpeg(pdf_path: Path, pdf_page: int, out_dir: Path) -> bytes:
    prefix = out_dir / f'pdf-{pdf_page:03d}'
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
    pdf_path = intake / PDF_NAME
    txt_path = intake / TXT_NAME
    raw_txt = txt_path.read_bytes()
    txt_sha = sha256(raw_txt).hexdigest()
    pdf_sha = sha256(pdf_path.read_bytes()).hexdigest()
    pages = parse_pages(raw_txt.decode('utf-8'))

    with tempfile.TemporaryDirectory(prefix='l92-render-') as tmp:
        out_dir = Path(tmp)
        with ThreadPoolExecutor(max_workers=4) as pool:
            futs = {
                number: pool.submit(render_page_jpeg, pdf_path, number + PDF_OFFSET, out_dir)
                for number in SELECTED
            }
            for number in SELECTED:
                pdf_page = number + PDF_OFFSET
                page_id = f'g11-ms-p{number:03d}'
                img_bytes = futs[number].result()
                yield StagedPage(
                    page_id,
                    img_bytes,
                    pages[number],
                    fields={
                        'source_page': str(number),
                        'pdf_page': str(pdf_page),
                        'item_url': f'https://hawaiinuiakea.contentdm.oclc.org/digital/collection/p16093coll6/id/660/#ms-p{number}',
                        'reference_url': 'https://hawaiinuiakea.contentdm.oclc.org/digital/collection/p16093coll6/id/748/',
                        'reference_sha256': txt_sha,
                        'source_pdf_sha256': pdf_sha,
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
