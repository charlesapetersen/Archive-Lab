#!/usr/bin/env python3
"""Freeze L72 from the Commons DjVu and pinned English Wikisource q4 revisions.

Source: *Haiti: Her History and Her Detractors*, by Jacques Nicolas Léger
(New York and Washington: Neale Publishing Company, 1907). Public-domain scan
on Wikimedia Commons (414 pages, DjVu SHA-256
``5fba7b0edf4ab009b821465a9989b8858129967b044b829a43111b09f913847e``,
SHA-1 ``6c65fc71be46fdd5f888dd1643821cd25f9c56cf``).

Draw rule, applied before any reader ran: all 40 consecutive ProofreadPage
quality-4 (independently validated) pages covering leaves 27–66 (printed pp.
17–56, Chapters I–V: pre-Columbian Ayiti/Quisqueya, Columbus & Spanish rule,
French buccaneers & Saint-Domingue, and the early Haitian Revolution) on
``en.wikisource.org`` as of 2026-12-21. No plates, blanks, or cherry-picking.
"""
from argparse import ArgumentParser
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
import subprocess
import unicodedata

from PIL import Image

import gt_integrity as gt

STRATUM = 'L72'
SOURCE = 'commons-leger-haiti-1907'
DJVU_URL = (
    'https://upload.wikimedia.org/wikipedia/commons/8/87/'
    'Haiti-_Her_History_and_Her_Detractors.djvu'
)
DJVU_SHA256 = '5fba7b0edf4ab009b821465a9989b8858129967b044b829a43111b09f913847e'
DJVU_SHA1 = '6c65fc71be46fdd5f888dd1643821cd25f9c56cf'
ITEM_URL = (
    'https://commons.wikimedia.org/wiki/'
    'File:Haiti-_Her_History_and_Her_Detractors.djvu'
)
REVISION_BASE = 'https://en.wikisource.org/wiki/Special:PermanentLink/'

DRAW = tuple(range(27, 67))

CONVENTION = (
    'Printed early-20th-century English historical monograph by Haitian diplomat '
    'Jacques Nicolas Léger (*Haiti: Her History and Her Detractors*, New York '
    'and Washington: Neale Publishing Company, 1907), containing extensive '
    'French, Spanish, and Taíno proper nouns and quotations. Omit running '
    'headers, folios, and decorative rules. Preserve original spelling, '
    'diacritics, quotation marks, and page-boundary hyphenated fragments '
    'verbatim as published in the pinned English Wikisource '
    '(en.wikisource.org) ProofreadPage q4-validated revisions. Page footnotes '
    'from <ref> tags are appended at the bottom of the page in source order. '
    'NFC-normalized.'
)

QUALITY = re.compile(r'<pagequality\s+level="(\d+)"[^>]*/>')
NOINCLUDE = re.compile(r'<noinclude>.*?</noinclude>', re.S)
INCLUDEONLY = re.compile(r'</?includeonly>')
REF_TAG = re.compile(r'<ref\b[^>]*>(.*?)</ref>', re.S | re.I)
REFS_BLOCK = re.compile(r'<references\s*/?>', re.I)
SMALLREFS = re.compile(r'\{\{smallrefs\}\}', re.I)
NOP_TEMPLATE = re.compile(r'\{\{nop\}\}', re.I)
HWS_TEMPLATE = re.compile(r'\{\{hws\|([^{}|]*)\|[^{}]*\}\}', re.I)
HWE_TEMPLATE = re.compile(r'\{\{hwe\|([^{}|]*)\|[^{}]*\}\}', re.I)
UNWRAP_TEMPLATE = re.compile(
    r'\{\{(?:c|center|hanging indent|larger|larger block|smaller block)\|([^{}]*)\}\}',
    re.I,
)
RESIDUAL_MARKUP = (
    re.compile(r'\{\{'),
    re.compile(r'\}\}'),
    re.compile(r'<[a-zA-Z/]'),
    re.compile(r'\[\['),
)


def _strip_inline_markup(s: str) -> str:
    s = NOP_TEMPLATE.sub('', s)
    s = HWS_TEMPLATE.sub(lambda m: m.group(1) + '-', s)
    s = HWE_TEMPLATE.sub(r'\1', s)
    for _ in range(5):
        updated = UNWRAP_TEMPLATE.sub(r'\1', s)
        if updated == s:
            break
        s = updated
    s = s.replace("'''", '').replace("''", '')
    lines = [ln.rstrip() for ln in s.splitlines()]
    s = '\n'.join(lines).strip()
    s = re.sub(r'\n{3,}', '\n\n', s)
    return s


def proofread_body(wikitext: str) -> str:
    """Deterministically extract clean NFC prose + source-ordered footnotes."""
    m = QUALITY.search(wikitext)
    if not m or int(m.group(1)) != 4:
        raise ValueError(f'Expected ProofreadPage quality level 4, got {m.group(1) if m else None}')
    text = NOINCLUDE.sub('', wikitext)
    text = INCLUDEONLY.sub('', text)
    text = SMALLREFS.sub('', text)
    text = REFS_BLOCK.sub('', text)

    footnotes: list[str] = []

    def _collect_ref(match: re.Match) -> str:
        note = _strip_inline_markup(match.group(1))
        idx = len(footnotes) + 1
        footnotes.append(f'{idx}. {note}')
        return f'[{idx}]'

    body = REF_TAG.sub(_collect_ref, text)
    body = _strip_inline_markup(body)
    if footnotes:
        body = body + '\n\n' + '\n'.join(footnotes)
    body = unicodedata.normalize('NFC', body)
    for pat in RESIDUAL_MARKUP:
        if pat.search(body):
            raise ValueError(f'Residual markup {pat.pattern!r} in extracted text: {body[:200]!r}')
    return body


def render_djvu_page(djvu_path: Path, page_num: int, out_png: Path, max_size: str = '1100x1700') -> tuple[int, int]:
    """Render a single DjVu page to PNG and return (width, height)."""
    tmp_ppm = out_png.with_suffix('.tmp.ppm')
    try:
        subprocess.run(
            ['ddjvu', '-format=ppm', f'-page={page_num}', f'-size={max_size}', str(djvu_path), str(tmp_ppm)],
            check=True,
        )
        with Image.open(tmp_ppm) as im:
            im.save(out_png, format='PNG')
            return im.size
    finally:
        tmp_ppm.unlink(missing_ok=True)


def build_stage(
    djvu_path: Path,
    revisions_path: Path,
    stage_dir: Path,
    keep_dir: Path | None = None,
) -> list[dict]:
    with djvu_path.open('rb') as fh:
        actual_sha256 = file_digest(fh, 'sha256').hexdigest()
    if actual_sha256 != DJVU_SHA256:
        raise ValueError(f'DjVu SHA-256 mismatch: {actual_sha256} != {DJVU_SHA256}')

    revs = json.loads(revisions_path.read_text(encoding='utf-8'))
    stage_dir.mkdir(parents=True, exist_ok=True)
    pages_dir = stage_dir / 'pages'
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows = []

    for page_num in DRAW:
        entry = revs[str(page_num)]
        revid = int(entry['revid'])
        quality = int(entry['quality'])
        if quality != 4:
            raise ValueError(f'Page {page_num} quality mismatch: {quality} != 4')

        pid = f'p{page_num:03d}'
        png_path = pages_dir / f'{pid}.png'
        txt_path = pages_dir / f'{pid}.txt'

        width, height = render_djvu_page(djvu_path, page_num, png_path)
        text = proofread_body(entry['wikitext'])
        assert text == proofread_body(entry['wikitext'])
        txt_bytes = (text + '\n').encode('utf-8')
        txt_path.write_bytes(txt_bytes)

        with png_path.open('rb') as fh:
            img_sha = file_digest(fh, 'sha256').hexdigest()
        truth_sha = sha256(txt_bytes).hexdigest()

        rows.append({
            'collection': (
                'Haiti: Her History and Her Detractors '
                '(Jacques Nicolas Léger, New York & Washington: Neale Publishing Co., 1907)'
            ),
            'contamination': (
                'Public historical 1907 monograph on Haiti (English Wikisource, '
                'q4 validated). See the L72 pinned CHURRO-DS audit.'
            ),
            'convention': CONVENTION,
            'era': 'Early 20th-century Caribbean history (1907)',
            'height': height,
            'image_sha256': img_sha,
            'image_url': f'{DJVU_URL}#page={page_num}',
            'item_url': f'{ITEM_URL}?page={page_num}',
            'kind': 'Printed historical monograph',
            'language': 'English (with French, Spanish & Taíno terms)',
            'licence': (
                'Public Domain (1907 U.S. imprint on Wikimedia Commons). '
                'English Wikisource contributors, pinned q4-validated revision '
                'under CC BY-SA 4.0.'
            ),
            'licence_permits_images': True,
            'page_id': pid,
            'publish_image': False,
            'reference_quality': quality,
            'reference_revision': revid,
            'reference_url': f'{REVISION_BASE}{revid}',
            'script': 'Latn',
            'source': SOURCE,
            'source_djvu_page': page_num,
            'source_djvu_sha256': DJVU_SHA256,
            'stratum': STRATUM,
            'truth_chars': len(text),
            'truth_sha256': truth_sha,
            'width': width,
        })

    pairs_path = stage_dir / 'source-pairs.jsonl'
    pairs_path.write_text(
        ''.join(json.dumps(r, ensure_ascii=False, sort_keys=True) + '\n' for r in rows),
        encoding='utf-8',
    )

    if keep_dir is not None:
        keep_pages = keep_dir / 'pages'
        keep_pages.mkdir(parents=True, exist_ok=True)
        for page_num in DRAW:
            pid = f'p{page_num:03d}'
            (keep_pages / f'{pid}.png').write_bytes((pages_dir / f'{pid}.png').read_bytes())
            (keep_pages / f'{pid}.txt').write_bytes((pages_dir / f'{pid}.txt').read_bytes())
        (keep_dir / 'source-pairs.jsonl').write_bytes(pairs_path.read_bytes())

    return rows


def main():
    ap = ArgumentParser(description=__doc__)
    ap.add_argument('--djvu', type=Path, required=True)
    ap.add_argument('--revisions', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--keep', type=Path, default=None)
    args = ap.parse_args()

    rows = build_stage(args.djvu, args.revisions, args.out, args.keep)
    digest = gt.draw_digest(rows)
    total_chars = sum(r['truth_chars'] for r in rows)
    print(f'Staged {len(rows)} pages for {STRATUM} ({total_chars:,} chars), draw_digest={digest}')


if __name__ == '__main__':
    main()
