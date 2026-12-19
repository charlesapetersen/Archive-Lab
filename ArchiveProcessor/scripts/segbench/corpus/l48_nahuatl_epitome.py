#!/usr/bin/env python3
"""Freeze L48 from the Commons DjVu and pinned Spanish Wikisource revisions.

Source: *Epítome ó modo fácil de aprender el idioma nahuatl ó lengua mexicana*,
by Lic. Faustino Galicia Chimalpopoca (México: Tip. de la V. de Murguía é hijos,
Portal del Águila de Oro, 1869; Internet Archive ``epitomemodofcild00gali``).
The scan is the 130-page DjVu on Wikimedia Commons (public domain).

Draw rule, applied before any reader ran: all twenty-nine proofread/validated
secular content pages available on Spanish Wikisource (`es.wikisource.org`) at
freeze time (leaves 5, 7, and 9–35: title page, *Advertencia*, alphabet,
accents, nouns, pronouns, vocabulary exercises, dialogues, and verb
conjugations). Thirteen pages (5, 7, 9–19) are ProofreadPage quality 4
(double-validated) and sixteen pages (20–35) are quality 3 (proofread).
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

STRATUM = 'L48'
SOURCE = 'commons-nahuatl-epitome-1869'
DJVU_URL = 'https://upload.wikimedia.org/wikipedia/commons/f/f0/Epitome_%C3%B3_modo_f%C3%A1cil_de_aprender_el_idioma_nahuatl_%C3%B3_lengua_mexicana.djvu'
DJVU_SHA256 = 'a8c547519d65e5e2646351518fc009c243f152e5c8b5dad1b890d6ec3ab4fba2'
DJVU_SHA1 = '80ccb8ec21a5e81fcc22dbe8b4dfe0c80eea34bb'
ITEM_URL = 'https://commons.wikimedia.org/wiki/File:Epitome_%C3%B3_modo_f%C3%A1cil_de_aprender_el_idioma_nahuatl_%C3%B3_lengua_mexicana.djvu'
REVISION_BASE = 'https://es.wikisource.org/wiki/Special:PermanentLink/'

DRAW = (5, 7) + tuple(range(9, 36))

# Pinned ProofreadPage revisions from es.wikisource.org (2026-12-19).
PINNED_REVISIONS = {
    5: (1007933, 4),
    7: (1007935, 4),
    9: (1008045, 4),
    10: (1007943, 4),
    11: (1007944, 4),
    12: (1007946, 4),
    13: (1007948, 4),
    14: (1007952, 4),
    15: (1007953, 4),
    16: (1007955, 4),
    17: (1483939, 4),
    18: (1476945, 4),
    19: (1476946, 4),
    20: (1007892, 3),
    21: (1007893, 3),
    22: (1007895, 3),
    23: (1007901, 3),
    24: (1056259, 3),
    25: (1056260, 3),
    26: (1056262, 3),
    27: (1056264, 3),
    28: (1056266, 3),
    29: (1056269, 3),
    30: (1056270, 3),
    31: (1057135, 3),
    32: (1057138, 3),
    33: (1057139, 3),
    34: (1057140, 3),
    35: (1057142, 3),
}

CONVENTION = (
    'Printed 1869 bilingual Nahuatl–Spanish grammar and exercise primer '
    '(Epítome ó modo fácil de aprender el idioma nahuatl ó lengua mexicana, '
    'México, Tip. de la V. de Murguía é hijos). Omit running page numbers, '
    'decorative rules, and dividers. Read vocabulary and conjugation tables '
    'row by row, left to right, separating cells by a single space. Retain '
    '19th-century orthography, grave/acute diacritics, ditto marks (,,), '
    'and punctuation verbatim as published in the pinned Spanish Wikisource '
    '(es.wikisource.org) ProofreadPage revisions.'
)

QUALITY = re.compile(r'<pagequality\s+level="(\d+)"[^>]*/>')
NOINCLUDE = re.compile(r'<noinclude>.*?</noinclude>', re.S)
INCLUDEONLY = re.compile(r'</?includeonly>')
NOWIKI = re.compile(r'<nowiki\s*/>')
BR_TAG = re.compile(r'<br\s*/?>', re.I)
DROP_TEMPLATE = re.compile(
    r'\{\{(?:línea adornada|línea|np|npt)(?:\|[^{}]*)?\}\}', re.I
)
CENTER_TEMPLATE = re.compile(r'\{\{c\|([^{}|]*)(?:\|[^{}]*)?\}\}', re.I)
SIZE_TEMPLATE = re.compile(
    r'\{\{(?:xxxx-grande|xx-grande|x-grande|grande|menor)\|([^{}]*)\}\}', re.I
)
BLOQUE_TEMPLATE = re.compile(
    r'\{\{bloque centro\|(?:alinear=[^|]*\|)?([^{}]*)\}\}', re.I
)


def proofread_body(wikitext: str) -> str:
    qm = QUALITY.search(wikitext)
    if not qm or int(qm[1]) < 3:
        raise ValueError('Wikisource page is not proofread (quality < 3).')
    text = NOINCLUDE.sub('', wikitext)
    text = INCLUDEONLY.sub('', text)
    text = NOWIKI.sub('', text)
    text = BR_TAG.sub('\n', text)
    text = DROP_TEMPLATE.sub('', text)

    for _ in range(6):
        updated = SIZE_TEMPLATE.sub(r'\1', text)
        updated = CENTER_TEMPLATE.sub(r'\1', updated)
        updated = BLOQUE_TEMPLATE.sub(r'\1', updated)
        if updated == text:
            break
        text = updated

    text = text.replace("'''", '').replace("''", '')

    lines = []
    for raw in text.splitlines():
        s = raw.strip()
        if s in ('{|', '|}', '|-'):
            continue
        if s.startswith('{|'):
            s = s[2:].strip()
            if not s:
                continue
            s = '|' + s
        if s.endswith('|}'):
            s = s[:-2].strip()
            if not s:
                continue
        if s.startswith('|'):
            s = s.lstrip('|').rstrip('|').strip()
            cells = [re.sub(r'\s+', ' ', c.strip()) for c in re.split(r'\|\|?', s)]
            s = ' '.join(c for c in cells if c)
        else:
            s = re.sub(r'\s+', ' ', s)
        if s:
            lines.append(s)

    out = unicodedata.normalize('NFC', '\n'.join(lines).strip())
    if not out:
        raise ValueError('Empty extracted text.')
    if re.search(r'[<>{}\[\]|]', out):
        bad = re.findall(r'[<>{}\[\]|]', out)
        raise ValueError(f'Residual markup characters found: {bad[:10]}')
    return out


def render_page(djvu_path: Path, page_num: int, out_png: Path) -> tuple[int, int]:
    tif = out_png.with_suffix('.tmp.tif')
    try:
        subprocess.run(
            ['ddjvu', '-format=tiff', f'-page={page_num}', '-size=1600x2500', str(djvu_path), str(tif)],
            check=True,
        )
        with Image.open(tif) as im:
            rgb = im.convert('RGB')
            rgb.save(out_png, format='PNG', optimize=False)
            return rgb.size
    finally:
        tif.unlink(missing_ok=True)


def build_stage(djvu_path: Path, revisions_path: Path, stage_dir: Path, keep_dir: Path | None = None) -> list[dict]:
    with djvu_path.open('rb') as fh:
        actual_sha256 = file_digest(fh, 'sha256').hexdigest()
    if actual_sha256 != DJVU_SHA256:
        raise ValueError(f'DjVu SHA-256 mismatch: {actual_sha256} != {DJVU_SHA256}')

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

        pid = f'p{page_num:02d}'
        png_path = stage_dir / f'{pid}.png'
        txt_path = stage_dir / f'{pid}.txt'

        width, height = render_page(djvu_path, page_num, png_path)
        text = proofread_body(entry['wikitext'])
        txt_bytes = (text + '\n').encode('utf-8')
        txt_path.write_bytes(txt_bytes)

        with png_path.open('rb') as fh:
            img_sha = file_digest(fh, 'sha256').hexdigest()
        truth_sha = sha256(txt_bytes).hexdigest()

        rows.append({
            'collection': 'Epítome ó modo fácil de aprender el idioma nahuatl ó lengua mexicana (Faustino Galicia Chimalpopoca, México, 1869; IA epitomemodofcild00gali)',
            'contamination': 'Public historical 1869 bilingual Nahuatl–Spanish grammar primer (Spanish Wikisource, q3/q4 proofread). See the L48 pinned CHURRO-DS audit.',
            'convention': CONVENTION,
            'era': '19th-century Mexico (1869)',
            'height': height,
            'image_sha256': img_sha,
            'image_url': f'{DJVU_URL}#page={page_num}',
            'item_url': f'{ITEM_URL}?page={page_num}',
            'kind': 'Printed bilingual Indigenous grammar and exercise primer',
            'language': 'Nahuatl / Spanish',
            'licence': 'Public Domain (1869 Mexico City imprint on Wikimedia Commons). Spanish Wikisource contributors, pinned revision under CC BY-SA 4.0.',
            'licence_permits_images': True,
            'page_id': pid,
            'publish_image': False,
            'reference_quality': pinned_q,
            'reference_revision': pinned_rev,
            'reference_url': f'{REVISION_BASE}{pinned_rev}',
            'script': 'Latn',
            'source': SOURCE,
            'source_djvu_sha256': DJVU_SHA256,
            'source_page': page_num,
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
            pid = f'p{page_num:02d}'
            (keep_dir / f'{pid}.png').write_bytes((stage_dir / f'{pid}.png').read_bytes())
            (keep_dir / f'{pid}.txt').write_bytes((stage_dir / f'{pid}.txt').read_bytes())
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
    print(f'Staged {len(rows)} pages for {STRATUM} ({total_chars} chars), draw_digest={digest}')


if __name__ == '__main__':
    main()
