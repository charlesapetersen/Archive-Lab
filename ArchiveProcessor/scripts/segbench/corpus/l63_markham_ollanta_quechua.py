#!/usr/bin/env python3
"""Freeze L63 from the Commons PDF and pinned English Wikisource revisions.

Source: *Ollanta: An Ancient Ynca Drama. Translated from the Original Quichua*,
edited and translated by Clements R. Markham (London: Trübner & Co., 1871;
Google Books scan Wk9KAAAAcAAJ). Public-domain scan on Wikimedia Commons
(140 pages, PDF SHA-256
``77b6906cc619cafcd2ed87b783b4d6d20473a7c70f1dd7dddc956c65ed34acd1``).

Draw rule, applied before any reader ran: all 40 consecutive ProofreadPage
quality-4 (independently validated) pages covering *Dramatis Personæ* (leaf
26) and the complete *Act I* (leaves 27–65) on ``en.wikisource.org`` as of
2026-12-20. Bilingual Quechua (left column) and English (right column)
parallel verse drama. No cherry-picking.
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

STRATUM = 'L63'
SOURCE = 'commons-markham-ollanta-quechua-1871'
PDF_URL = (
    'https://upload.wikimedia.org/wikipedia/commons/b/bd/'
    'Ollanta_An_Ancient_Ynca_Drama.pdf'
)
PDF_SHA256 = '77b6906cc619cafcd2ed87b783b4d6d20473a7c70f1dd7dddc956c65ed34acd1'
PDF_SHA1 = '5e2d17bfcadb8068d5af041e58a585965cbbdb7d'
ITEM_URL = (
    'https://commons.wikimedia.org/wiki/'
    'File:Ollanta_An_Ancient_Ynca_Drama.pdf'
)
REVISION_BASE = 'https://en.wikisource.org/wiki/Special:PermanentLink/'

DRAW = tuple(range(26, 66))

# Pinned ProofreadPage q4 (validated) revisions from en.wikisource.org (2026-12-20).
PINNED_REVISIONS = {
    26: (13794449, 4),
    27: (13794413, 4),
    28: (14613570, 4),
    29: (13989191, 4),
    30: (14613569, 4),
    31: (14002372, 4),
    32: (14613568, 4),
    33: (14002402, 4),
    34: (14002784, 4),
    35: (14002792, 4),
    36: (14002801, 4),
    37: (14002804, 4),
    38: (14613567, 4),
    39: (14002821, 4),
    40: (14613566, 4),
    41: (14002824, 4),
    42: (14613565, 4),
    43: (14613564, 4),
    44: (14613563, 4),
    45: (14004399, 4),
    46: (14613562, 4),
    47: (14004410, 4),
    48: (14613561, 4),
    49: (14004420, 4),
    50: (14004618, 4),
    51: (14004603, 4),
    52: (14613560, 4),
    53: (14004606, 4),
    54: (14613559, 4),
    55: (14004626, 4),
    56: (14613558, 4),
    57: (14004657, 4),
    58: (14613557, 4),
    59: (14004674, 4),
    60: (14613556, 4),
    61: (14004698, 4),
    62: (14613555, 4),
    63: (14004725, 4),
    64: (14613554, 4),
    65: (14004762, 4),
}

CONVENTION = (
    'Printed 19th-century bilingual Quechua (Quichua)–English parallel verse '
    'drama (*Ollanta: An Ancient Ynca Drama*, ed./trans. Clements R. Markham, '
    'London: Trübner & Co., 1871). Omit running headers, rules, decorative '
    'braces, and Google Books digitization watermarks. Preserve original '
    '19th-century spellings (including {{SIC}} printed readings), inline '
    'superscript note markers, and italic variant readings verbatim as '
    'published in the pinned English Wikisource (en.wikisource.org) '
    'ProofreadPage q4-validated revisions. Each speaker block is linearized in '
    'table source order: speaker header, left column (Quechua verse), then '
    'right column (English verse). Page footnotes from <ref> tags are appended '
    'at the bottom of the page in source order. NFC-normalized.'
)

QUALITY = re.compile(r'<pagequality\s+level="(\d+)"[^>]*/>')
NOINCLUDE = re.compile(r'<noinclude>.*?</noinclude>', re.S)
INCLUDEONLY = re.compile(r'</?includeonly>')
REF_TAG = re.compile(r'<ref\b[^>]*>(.*?)</ref>', re.S | re.I)
POEM_TAG = re.compile(r'</?poem>', re.I)
BR_TAG = re.compile(r'<br\s*/?>', re.I)
WIKILINK_LABELED = re.compile(r'\[\[[^|\]]+\|([^\]]+)\]\]')
WIKILINK_SIMPLE = re.compile(r'\[\[([^\]]+)\]\]')
DROP_TEMPLATE = re.compile(
    r'\{\{(?:nop|nopt|brace2|custom rule|block center/s|block center/e)(?:\|[^{}]*)?\}\}',
    re.I,
)
GAP_TEMPLATE = re.compile(r'\{\{gap(?:\|[^{}]*)?\}\}', re.I)
DITTO_TEMPLATE = re.compile(r'\{\{ditto\|[^{}]*\}\}', re.I)
SIC_TEMPLATE = re.compile(r'\{\{SIC\|([^{}|]*)(?:\|[^{}]*)?\}\}', re.I)
UNWRAP_BLOCK = re.compile(r'\{\{(?:c|center|right)\|([^{}]*)\}\}', re.I)
UNWRAP_INLINE = re.compile(
    r'\{\{(?:sc|asc|bl|sup|larger|x-larger|xx-larger)\|([^{}]*)\}\}',
    re.I,
)
TABLE_ATTR = re.compile(
    r'^(?:(?:width|valign|align|colspan|rowspan|style|class|cellpadding|cellspacing|border)\s*=\s*(?:"[^"]*"|\S+);?\s*)+\|\s*'
)


def strip_wikitable_lines(text: str) -> str:
    out_lines = []
    for raw in text.splitlines():
        s = raw.strip()
        if s.startswith('{|') or s == '|}' or s.startswith('|-'):
            continue
        if s.startswith('|') or s.startswith('!'):
            body = s[1:].lstrip()
            cleaned = TABLE_ATTR.sub('', body).strip()
            if cleaned:
                out_lines.append(cleaned)
            continue
        out_lines.append(raw)
    return '\n'.join(out_lines)


def _clean_fragment(text: str) -> str:
    text = WIKILINK_LABELED.sub(r'\1', text)
    text = WIKILINK_SIMPLE.sub(r'\1', text)
    text = DROP_TEMPLATE.sub('', text)
    text = GAP_TEMPLATE.sub(' ', text)
    text = DITTO_TEMPLATE.sub('', text)
    for _ in range(8):
        updated = SIC_TEMPLATE.sub(r'\1', text)
        updated = UNWRAP_BLOCK.sub(r'\n\1\n', updated)
        updated = UNWRAP_INLINE.sub(r'\1', updated)
        if updated == text:
            break
        text = updated
    text = BR_TAG.sub('\n', text)
    text = text.replace("'''", '').replace("''", '')
    return text


def proofread_body(wikitext: str) -> str:
    qm = QUALITY.search(wikitext)
    if not qm or int(qm[1]) < 4:
        raise ValueError('Wikisource page is not q4 validated (quality < 4).')
    text = NOINCLUDE.sub('', wikitext)
    text = INCLUDEONLY.sub('', text)

    # Extract <ref> footnotes cleanly in source order before stripping tags.
    refs: list[str] = []

    def _capture_ref(match: re.Match[str]) -> str:
        note = _clean_fragment(match.group(1))
        note = ' '.join(note.split()).strip()
        if note:
            refs.append(note)
        return ''

    text = REF_TAG.sub(_capture_ref, text)
    text = POEM_TAG.sub('\n', text)
    text = _clean_fragment(text)
    text = strip_wikitable_lines(text)
    # Run fragment clean one more time in case templates spanned table markup.
    text = _clean_fragment(text)

    lines = []
    for raw in text.splitlines():
        s = re.sub(r'\s+', ' ', raw).strip()
        if s:
            lines.append(s)
    if refs:
        lines.extend(refs)

    out = unicodedata.normalize('NFC', '\n'.join(lines).strip())
    if not out:
        raise ValueError('Empty extracted text.')
    # Bracketed stage directions like [Exeunt.] and [Anchatatac...] are legitimate printed text.
    if re.search(r'[<>{}|]|\[\[|\]\]', out):
        bad = re.findall(r'[<>{}|]|\[\[|\]\]', out)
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
        if int(entry['quality']) != pinned_q:
            raise ValueError(f'Page {page_num} quality mismatch: {entry["quality"]} != {pinned_q}')

        pid = f'p{page_num:03d}'
        png_path = stage_dir / f'{pid}.png'
        txt_path = stage_dir / f'{pid}.txt'

        width, height = render_page(pdf_path, page_num, png_path)
        text = proofread_body(entry['content'])
        txt_bytes = (text + '\n').encode('utf-8')
        txt_path.write_bytes(txt_bytes)

        with png_path.open('rb') as fh:
            img_sha = file_digest(fh, 'sha256').hexdigest()
        truth_sha = sha256(txt_bytes).hexdigest()

        rows.append({
            'collection': 'Ollanta: An Ancient Ynca Drama (ed./trans. Clements R. Markham, London: Trübner & Co., 1871)',
            'contamination': 'Public historical 1871 bilingual Quechua–English printed verse drama (English Wikisource, q4 validated). See the L63 pinned CHURRO-DS audit.',
            'convention': CONVENTION,
            'era': '19th-century Andean literature / London imprint (1871)',
            'height': height,
            'image_sha256': img_sha,
            'image_url': f'{PDF_URL}#page={page_num}',
            'item_url': f'{ITEM_URL}?page={page_num}',
            'kind': 'Printed bilingual Indigenous verse drama',
            'language': 'Quechua (Quichua) / English',
            'licence': 'Public Domain (1871 London imprint on Wikimedia Commons, Google Books copy). English Wikisource contributors, pinned q4-validated revision under CC BY-SA 4.0.',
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
