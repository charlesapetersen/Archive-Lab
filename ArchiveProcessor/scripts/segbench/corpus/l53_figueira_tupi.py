#!/usr/bin/env python3
"""Freeze L53 from the Commons PDF and pinned Portuguese Wikisource revisions.

Source: *Arte da língua brasílica* (Old Tupi / Tupinambá grammar), by Luís
Figueira, S.J. (Lisbon: Manoel da Silva, c. 1621 / 1628). Public-domain scan
on Wikimedia Commons (198 pages, PDF SHA-256
``f5fe91fc5722ecc8b32cfafb97258f6af9e006818bde812ce8e5c975d018d0a6``).

Draw rule, applied before any reader ran: forty ProofreadPage quality-3
(human-proofread) secular grammar pages sampled evenly across the entire body
of the grammar (leaves 11–180: orthography, nouns, pronouns, verb conjugation
paradigms, possessives, comparatives, reciprocals, verb composition, mood
formation, verbals, postpositions, adverbs, and syntax). Front-matter
approvals/licenças (leaves 7–10), the closing devotional colophon (leaf 193),
and the three leaves originally drawn with ``{{ilegível}}`` or
``{{reconstruído}}`` markers (30, 60, 145 → replaced by clean adjacent leaves
31, 61, 146) are excluded.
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

STRATUM = 'L53'
SOURCE = 'commons-figueira-arte-lingua-brasilica-1628'
PDF_URL = 'https://upload.wikimedia.org/wikipedia/commons/3/37/Arte_da_l%C3%ADngua_bras%C3%ADlica_%28circa_1628%29.pdf'
PDF_SHA256 = 'f5fe91fc5722ecc8b32cfafb97258f6af9e006818bde812ce8e5c975d018d0a6'
PDF_SHA1 = '113727227c78ea957a79f895a23a20d94ad2b2b3'
ITEM_URL = 'https://commons.wikimedia.org/wiki/File:Arte_da_l%C3%ADngua_bras%C3%ADlica_(circa_1628).pdf'
REVISION_BASE = 'https://pt.wikisource.org/wiki/Special:PermanentLink/'

DRAW = (
    11, 12, 13,
    14, 15, 20,
    25, 31, 35, 40, 45, 50, 55, 61, 65, 70, 75,
    80, 85, 90, 95, 100, 102, 103, 104, 105, 106, 110, 115,
    120, 125, 130, 135, 140, 146, 150, 155, 160, 170, 180,
)

# Pinned ProofreadPage revisions from pt.wikisource.org (2026-12-19).
PINNED_REVISIONS = {
    11: (528075, 3),
    12: (534673, 3),
    13: (528089, 3),
    14: (528296, 3),
    15: (528302, 3),
    20: (528308, 3),
    25: (528524, 3),
    31: (533665, 3),
    35: (533434, 3),
    40: (533556, 3),
    45: (533626, 3),
    50: (534625, 3),
    55: (534313, 3),
    61: (535220, 3),
    65: (535256, 3),
    70: (535312, 3),
    75: (535352, 3),
    80: (535344, 3),
    85: (534624, 3),
    90: (535249, 3),
    95: (528561, 3),
    100: (528583, 3),
    102: (529159, 3),
    103: (529160, 3),
    104: (529161, 3),
    105: (529169, 3),
    106: (529221, 3),
    110: (529317, 3),
    115: (529811, 3),
    120: (529823, 3),
    125: (530304, 3),
    130: (530329, 3),
    135: (528454, 3),
    140: (528931, 3),
    146: (528992, 3),
    150: (531295, 3),
    155: (531308, 3),
    160: (531314, 3),
    170: (529155, 3),
    180: (534258, 3),
}

CONVENTION = (
    'Printed early-17th-century bilingual Old Tupi (Tupinambá)–Portuguese '
    'grammar (Luís Figueira, Arte da língua brasílica, Lisbon, c. 1621/1628). '
    'Omit running headers, decorative rules, catchwords, and drop-cap image '
    'references. Preserve historical long-s (ſ, U+017F), combining tildes and '
    'diacritics, original spellings, and printed typos verbatim as published '
    'in the pinned Portuguese Wikisource (pt.wikisource.org) ProofreadPage '
    'revisions (for {{sic}} and {{pt}} page-break templates, keep the first '
    'argument representing the text printed on the page).'
)

QUALITY = re.compile(r'<pagequality\s+level="(\d+)"[^>]*/>')
NOINCLUDE = re.compile(r'<noinclude>.*?</noinclude>', re.S)
INCLUDEONLY = re.compile(r'</?includeonly>')
POEM_TAG = re.compile(r'</?poem>', re.I)
SECTION_TAG = re.compile(r'<section\b[^>]*/?>', re.I)
BR_TAG = re.compile(r'<br\s*/?>', re.I)
DROP_TEMPLATE = re.compile(
    r'\{\{(?:dhr|rule|nop|multicol|multicol-break|multicol-end)(?:\|[^{}]*)?\}\}',
    re.I,
)
CAPITULAR_TEMPLATE = re.compile(r'\{\{capitular\|([^{}|]*)(?:\|[^{}]*)?\}\}', re.I)
CENTER_TEMPLATE = re.compile(r'\{\{c\|([^{}|]*)(?:\|[^{}]*)?\}\}', re.I)
SIC_TEMPLATE = re.compile(r'\{\{sic\|([^{}|]*)(?:\|[^{}]*)?\}\}', re.I)
PT_TEMPLATE = re.compile(r'\{\{pt\|([^{}|]*)(?:\|[^{}]*)?\}\}', re.I)


def proofread_body(wikitext: str) -> str:
    qm = QUALITY.search(wikitext)
    if not qm or int(qm[1]) < 3:
        raise ValueError('Wikisource page is not proofread (quality < 3).')
    text = NOINCLUDE.sub('', wikitext)
    text = INCLUDEONLY.sub('', text)
    text = SECTION_TAG.sub('', text)
    text = POEM_TAG.sub('\n', text)
    text = BR_TAG.sub('\n', text)
    text = DROP_TEMPLATE.sub('\n', text)

    for _ in range(6):
        updated = CAPITULAR_TEMPLATE.sub(r'\1', text)
        updated = SIC_TEMPLATE.sub(r'\1', updated)
        updated = PT_TEMPLATE.sub(r'\1', updated)
        updated = CENTER_TEMPLATE.sub(r'\1', updated)
        if updated == text:
            break
        text = updated

    text = text.replace("'''", '').replace("''", '')

    lines = []
    for raw in text.splitlines():
        s = re.sub(r'\s+', ' ', raw).strip()
        if s:
            lines.append(s)

    out = unicodedata.normalize('NFC', '\n'.join(lines).strip())
    if not out:
        raise ValueError('Empty extracted text.')
    if re.search(r'[<>{}\[\]|]', out):
        bad = re.findall(r'[<>{}\[\]|]', out)
        raise ValueError(f'Residual markup characters found: {bad[:10]}')
    return out


def render_page(pdf_path: Path, page_num: int, out_png: Path) -> tuple[int, int]:
    prefix = out_png.with_name(f'{out_png.stem}.tmp')
    tmp_png = out_png.with_name(f'{out_png.stem}.tmp.png')
    try:
        subprocess.run(
            [
                'pdftoppm', '-png', '-r', '300', '-singlefile',
                '-f', str(page_num), '-l', str(page_num),
                str(pdf_path), str(prefix),
            ],
            check=True,
        )
        with Image.open(tmp_png) as im:
            rgb = im.convert('RGB')
            rgb.save(out_png, format='PNG', optimize=False)
            return rgb.size
    finally:
        tmp_png.unlink(missing_ok=True)


def build_stage(pdf_path: Path, revisions_path: Path, stage_dir: Path, keep_dir: Path | None = None) -> list[dict]:
    with pdf_path.open('rb') as fh:
        actual_sha256 = file_digest(fh, 'sha256').hexdigest()
    if actual_sha256 != PDF_SHA256:
        raise ValueError(f'PDF SHA-256 mismatch: {actual_sha256} != {PDF_SHA256}')

    revs = json.loads(revisions_path.read_text(encoding='utf-8'))
    stage_dir.mkdir(parents=True, exist_ok=True)
    rows = []

    for page_num in DRAW:
        entry = revs[str(page_num)]
        pinned_rev, pinned_q = PINNED_REVISIONS[page_num]
        if int(entry['revid']) != pinned_rev:
            raise ValueError(f'Page {page_num} revid mismatch: {entry["revid"]} != {pinned_rev}')
        if int(entry['quality']) != pinned_q:
            raise ValueError(f'Page {page_num} quality mismatch: {entry["quality"]} != {pinned_q}')

        pid = f'p{page_num:03d}'
        png_path = stage_dir / f'{pid}.png'
        txt_path = stage_dir / f'{pid}.txt'

        width, height = render_page(pdf_path, page_num, png_path)
        text = proofread_body(entry['wikitext'])
        txt_bytes = (text + '\n').encode('utf-8')
        txt_path.write_bytes(txt_bytes)

        with png_path.open('rb') as fh:
            img_sha = file_digest(fh, 'sha256').hexdigest()
        truth_sha = sha256(txt_bytes).hexdigest()

        rows.append({
            'collection': 'Arte da língua brasílica (Luís Figueira, S.J., Lisbon, c. 1621 / 1628)',
            'contamination': 'Public historical 17th-century Old Tupi (Tupinambá)–Portuguese grammar (Portuguese Wikisource, q3 proofread). See the L53 pinned CHURRO-DS audit.',
            'convention': CONVENTION,
            'era': 'Early Modern Brazil / Lisbon imprint (c. 1621 / 1628)',
            'height': height,
            'image_sha256': img_sha,
            'image_url': f'{PDF_URL}#page={page_num}',
            'item_url': f'{ITEM_URL}?page={page_num}',
            'kind': 'Printed bilingual Indigenous grammar',
            'language': 'Old Tupi (Tupinambá) / Portuguese',
            'licence': 'Public Domain (c. 1621/1628 imprint on Wikimedia Commons). Portuguese Wikisource contributors, pinned revision under CC BY-SA 4.0.',
            'licence_permits_images': True,
            'page_id': pid,
            'publish_image': False,
            'reference_quality': pinned_q,
            'reference_revision': pinned_rev,
            'reference_url': f'{REVISION_BASE}{pinned_rev}',
            'script': 'Latn',
            'source': SOURCE,
            'source_pdf_sha256': PDF_SHA256,
            'source_pdf_page': page_num,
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
        keep_dir.mkdir(parents=True, exist_ok=True)
        for page_num in DRAW:
            pid = f'p{page_num:03d}'
            (keep_dir / f'{pid}.png').write_bytes((stage_dir / f'{pid}.png').read_bytes())
            (keep_dir / f'{pid}.txt').write_bytes((stage_dir / f'{pid}.txt').read_bytes())
        (keep_dir / 'source-pairs.jsonl').write_bytes(pairs_path.read_bytes())

    return rows


def main():
    ap = ArgumentParser(description=__doc__)
    ap.add_argument('--pdf', type=Path, required=True)
    ap.add_argument('--revisions', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--keep', type=Path, default=None)
    args = ap.parse_args()

    rows = build_stage(args.pdf, args.revisions, args.out, args.keep)
    digest = gt.draw_digest(rows)
    total_chars = sum(r['truth_chars'] for r in rows)
    print(f'Staged {len(rows)} pages for {STRATUM} ({total_chars} chars), draw_digest={digest}')


if __name__ == '__main__':
    main()
