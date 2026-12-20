#!/usr/bin/env python3
"""Freeze L60 from the Commons PDF and pinned Portuguese Wikisource revisions.

Source: *Arte de gramática da língua brasílica da nação quiriri* (Kariri /
Kipeá grammar), by Luís Vincêncio Mamiani, S.J. (Lisbon: Miguel Deslandes,
1699; Biblioteca Brasiliana Guita e José Mindlin copy). Public-domain scan on
Wikimedia Commons (152 pages, PDF SHA-256
``9d30a4812f36bb5eafba303361066accc39372cf12fd83103a6f1930ff183c9b``).

Draw rule, applied before any reader ran: all 28 ProofreadPage quality-3 and
quality-4 (human-proofread / validated) pages on ``pt.wikisource.org`` as of
2026-12-20 — leaves 7–12 (``q4``, *Ao Leytor* and start of *Licenças*),
leaves 13–19 (``q3``, remaining *Licenças*), and leaves 21–35 (``q3``,
grammar body: orthography, pronunciation, nouns, pronouns, and declensions
by pronoun article). No cherry-picking.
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

STRATUM = 'L60'
SOURCE = 'commons-mamiani-kariri-grammar-1699'
PDF_URL = (
    'https://upload.wikimedia.org/wikipedia/commons/9/99/'
    'Arte_de_gram%C3%A1tica_da_l%C3%ADngua_bras%C3%ADlica_da_na%C3%A7%C3%A3o_quiriri_%28Mindlin%29.pdf'
)
PDF_SHA256 = '9d30a4812f36bb5eafba303361066accc39372cf12fd83103a6f1930ff183c9b'
PDF_SHA1 = 'fe956114b0e969a0d9800dad16b3c22ce1133423'
ITEM_URL = (
    'https://commons.wikimedia.org/wiki/'
    'File:Arte_de_gram%C3%A1tica_da_l%C3%ADngua_bras%C3%ADlica_da_na%C3%A7%C3%A3o_quiriri_(Mindlin).pdf'
)
REVISION_BASE = 'https://pt.wikisource.org/wiki/Special:PermanentLink/'

DRAW = tuple(range(7, 20)) + tuple(range(21, 36))

# Pinned ProofreadPage revisions from pt.wikisource.org (2026-12-20).
PINNED_REVISIONS = {
    7: (533087, 4),
    8: (533953, 4),
    9: (533952, 4),
    10: (533954, 4),
    11: (533955, 4),
    12: (533957, 4),
    13: (533542, 3),
    14: (533938, 3),
    15: (533545, 3),
    16: (533942, 3),
    17: (533547, 3),
    18: (533940, 3),
    19: (533549, 3),
    21: (531791, 3),
    22: (532763, 3),
    23: (531358, 3),
    24: (531357, 3),
    25: (531564, 3),
    26: (531789, 3),
    27: (531566, 3),
    28: (531571, 3),
    29: (531790, 3),
    30: (531584, 3),
    31: (531588, 3),
    32: (534650, 3),
    33: (532062, 3),
    34: (533094, 3),
    35: (532739, 3),
}

CONVENTION = (
    'Printed late-17th-century bilingual Kariri (Kipeá / Quiriri)–Portuguese '
    'grammar (Luís Vincêncio Mamiani, S.J., Lisbon, 1699). Omit running headers, '
    'signature marks, catchwords, and decorative rules. Preserve historical '
    'long-s (ſ, U+017F), combining tildes and diacritics, original spellings, '
    'and printed abbreviations verbatim as published in the pinned Portuguese '
    'Wikisource (pt.wikisource.org) ProofreadPage revisions (for {{cph}}, '
    '{{tph}}, and {{tooltip}}, keep the first argument printed on the page). '
    'The pronoun declension table on leaf 35 is linearized cell-by-cell in '
    'table source order, NFC-normalized.'
)

QUALITY = re.compile(r'<pagequality\s+level="(\d+)"[^>]*/>')
NOINCLUDE = re.compile(r'<noinclude>.*?</noinclude>', re.S)
INCLUDEONLY = re.compile(r'</?includeonly>')
SECTION_TAG = re.compile(r'<section\b[^>]*/?>', re.I)
CENTER_TAG = re.compile(r'</?center>', re.I)
BR_TAG = re.compile(r'<br\s*/?>', re.I)
DROP_TEMPLATE = re.compile(r'\{\{(?:nop|gap)(?:\|[^{}]*)?\}\}', re.I)
TITLE_2_TEMPLATE = re.compile(r'\{\{t[23]\|([^{}|]*)\|([^{}]*)\}\}', re.I)
TITLE_1_TEMPLATE = re.compile(r'\{\{t[23]\|([^{}]*)\}\}', re.I)
CAPITULAR_TEMPLATE = re.compile(r'\{\{capitular\|([^{}|]*)(?:\|[^{}]*)?\}\}', re.I)
FIRST_ARG_TEMPLATE = re.compile(
    r'\{\{(?:cph|tph|tooltip)\|([^{}|]*)(?:\|[^{}]*)?\}\}',
    re.I,
)
UNWRAP_BLOCK = re.compile(r'\{\{c\|([^{}]*)\}\}', re.I)
UNWRAP_INLINE = re.compile(r'\{\{(?:larger|xxxx-larger)\|([^{}]*)\}\}', re.I)
TABLE_ATTR = re.compile(
    r'^(?:(?:width|valign|align|colspan|rowspan|style|class|cellpadding|cellspacing|border)\s*=\s*"[^"]*"\s*)+\|\s*'
)


def strip_wikitable_lines(text: str) -> str:
    out_lines = []
    for raw in text.splitlines():
        s = raw.strip()
        if s.startswith('{|') or s == '|}' or s.startswith('|-'):
            continue
        if s.startswith('|') or s.startswith('!'):
            body = s[1:].lstrip()
            parts = re.split(r'\s*\|\|\s*', body)
            for part in parts:
                cleaned = TABLE_ATTR.sub('', part).strip()
                if cleaned:
                    out_lines.append(cleaned)
            continue
        out_lines.append(raw)
    return '\n'.join(out_lines)


def proofread_body(wikitext: str) -> str:
    qm = QUALITY.search(wikitext)
    if not qm or int(qm[1]) < 3:
        raise ValueError('Wikisource page is not proofread (quality < 3).')
    text = NOINCLUDE.sub('', wikitext)
    text = INCLUDEONLY.sub('', text)
    text = SECTION_TAG.sub('', text)
    text = CENTER_TAG.sub('\n', text)
    text = DROP_TEMPLATE.sub('\n', text)

    for _ in range(6):
        updated = TITLE_2_TEMPLATE.sub(r'\n\2\n\1\n', text)
        updated = TITLE_1_TEMPLATE.sub(r'\n\1\n', updated)
        updated = CAPITULAR_TEMPLATE.sub(r'\1', updated)
        updated = FIRST_ARG_TEMPLATE.sub(r'\1', updated)
        updated = UNWRAP_BLOCK.sub(r'\n\1\n', updated)
        updated = UNWRAP_INLINE.sub(r'\1', updated)
        if updated == text:
            break
        text = updated

    text = strip_wikitable_lines(text)
    text = BR_TAG.sub('\n', text)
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
                'pdftoppm', '-png', '-r', '200', '-singlefile',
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


def build_stage(
    pdf_path: Path,
    revisions_path: Path,
    stage_dir: Path,
    keep_dir: Path | None = None,
) -> list[dict]:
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
        if int(entry['q']) != pinned_q:
            raise ValueError(f'Page {page_num} quality mismatch: {entry["q"]} != {pinned_q}')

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
            'collection': 'Arte de gramática da língua brasílica da nação quiriri (Luís Vincêncio Mamiani, S.J., Lisbon, 1699)',
            'contamination': 'Public historical 1699 Kariri (Kipeá / Quiriri)–Portuguese grammar (Portuguese Wikisource, q3/q4 proofread). See the L60 pinned CHURRO-DS audit.',
            'convention': CONVENTION,
            'era': 'Early Modern Brazil / Lisbon imprint (1699)',
            'height': height,
            'image_sha256': img_sha,
            'image_url': f'{PDF_URL}#page={page_num}',
            'item_url': f'{ITEM_URL}?page={page_num}',
            'kind': 'Printed bilingual Indigenous grammar',
            'language': 'Kariri (Kipeá / Quiriri) / Portuguese',
            'licence': 'Public Domain (1699 Lisbon imprint on Wikimedia Commons, Biblioteca Brasiliana Guita e José Mindlin copy). Portuguese Wikisource contributors, pinned revision under CC BY-SA 4.0.',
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
