#!/usr/bin/env python3
"""Freeze L56 from the Commons PDF and pinned multilingual Wikisource revisions.

Source: *A Grammar of the Language of the Lenni Lenape or Delaware Indians*,
translated from the German manuscript of the late Rev. David Zeisberger by
Peter Stephen Duponceau (*Transactions of the American Philosophical Society*,
vol. 3, 1827; presented 2 December 1816). Public-domain scan on Wikimedia
Commons (187 pages, PDF SHA-256
``b24920b4acf65f025200dc8c933f390f3add5fe186dea59a261514ae3a64d9d0``).

Draw rule, applied before any reader ran: all 23 ProofreadPage quality-3
(human-proofread) pages on ``wikisource.org`` as of 2026-12-19 — leaves 1–4
(Translator's Preface) and leaves 34–52 (19 consecutive bilingual Delaware /
English grammar pages covering nouns, adjectives, degrees of comparison,
numerals, pronouns, verbs, and the First Conjugation). No cherry-picking.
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

STRATUM = 'L56'
SOURCE = 'commons-zeisberger-lenni-lenape-grammar-1827'
PDF_URL = (
    'https://upload.wikimedia.org/wikipedia/commons/c/c5/'
    'A_Grammar_of_the_Language_of_the_Lenni_Lenape_or_Delaware_Indians._'
    'Translated_from_the_German_Manuscript_of_the_Late_Rev._David_Zeisberger%2C_'
    'for_the_American_Philosophical_Society_%28IA_jstor-1005135%29.pdf'
)
PDF_SHA256 = 'b24920b4acf65f025200dc8c933f390f3add5fe186dea59a261514ae3a64d9d0'
PDF_SHA1 = '0844e4787ae2ed78525ec2078a2441198b145b2f'
ITEM_URL = (
    'https://commons.wikimedia.org/wiki/'
    'File:A_Grammar_of_the_Language_of_the_Lenni_Lenape_or_Delaware_Indians.'
    '_Translated_from_the_German_Manuscript_of_the_Late_Rev._David_Zeisberger,'
    '_for_the_American_Philosophical_Society_(IA_jstor-1005135).pdf'
)
REVISION_BASE = 'https://wikisource.org/wiki/Special:PermanentLink/'

DRAW = (
    1, 2, 3, 4,
    34, 35, 36, 37, 38, 39, 40, 41, 42, 43,
    44, 45, 46, 47, 48, 49, 50, 51, 52,
)

# Pinned ProofreadPage revisions from wikisource.org (2026-12-19).
PINNED_REVISIONS = {
    1: (1363878, 3),
    2: (1333997, 3),
    3: (1363879, 3),
    4: (1363881, 3),
    34: (1342898, 3),
    35: (1342913, 3),
    36: (1336661, 3),
    37: (1336663, 3),
    38: (1336664, 3),
    39: (1336662, 3),
    40: (1336888, 3),
    41: (1337748, 3),
    42: (1337747, 3),
    43: (1337757, 3),
    44: (1342879, 3),
    45: (1339068, 3),
    46: (1342894, 3),
    47: (1358483, 3),
    48: (1359000, 3),
    49: (1359002, 3),
    50: (1359653, 3),
    51: (1363624, 3),
    52: (1363638, 3),
}

CONVENTION = (
    'Printed early-19th-century bilingual Lenni Lenape (Delaware)–English '
    'grammar (David Zeisberger, trans. Peter Stephen Duponceau, American '
    'Philosophical Society, 1827). Omit running headers, signature marks, and '
    'decorative rules. Preserve original Delaware/English spellings, diacritics, '
    'footnote symbols (*, †, ‡, §), and printed typos verbatim as published in '
    'the pinned multilingual Wikisource (wikisource.org) ProofreadPage '
    'revisions. Two-column vocabulary and conjugation tables are linearized '
    'cell-by-cell in table source order, NFC-normalized.'
)

QUALITY = re.compile(r'<pagequality\s+level="(\d+)"[^>]*/>')
NOINCLUDE = re.compile(r'<noinclude>.*?</noinclude>', re.S)
INCLUDEONLY = re.compile(r'</?includeonly>')
REF_TAG = re.compile(r'<ref[^>]*>(.*?)</ref>', re.S)
BR_TAG = re.compile(r'<br\s*/?>', re.I)
DROP_TEMPLATE = re.compile(r'\{\{(?:nop|rule|dhr)(?:\|[^{}]*)?\}\}', re.I)
UNWRAP_BLOCK = re.compile(r'\{\{(?:c|hi)\|([^{}]*)\}\}', re.I)
UNWRAP_INLINE = re.compile(
    r'\{\{(?:sc|larger|x-larger|x-smaller)\|([^{}]*)\}\}',
    re.I,
)
INDENT_TEMPLATE = re.compile(r'\{\{indent\|\d+\|([^{}]*)\}\}', re.I)
TABLE_ATTR = re.compile(r'^(?:(?:width|valign|align|colspan|rowspan|style|class|cellpadding|cellspacing|border)\s*=\s*"[^"]*"\s*)+\|\s*')


def strip_wikitable_lines(text: str) -> str:
    out_lines = []
    for raw in text.splitlines():
        s = raw.strip()
        if s.startswith('{|') or s == '|}' or s.startswith('|-'):
            continue
        if s.startswith('|') or s.startswith('!'):
            # Remove leading cell marker and optional HTML attributes.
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
    text = REF_TAG.sub(r'\1', text)
    text = DROP_TEMPLATE.sub('\n', text)

    for _ in range(6):
        updated = INDENT_TEMPLATE.sub(r'\n\1\n', text)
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
            'collection': 'A Grammar of the Language of the Lenni Lenape or Delaware Indians (David Zeisberger, trans. P. S. Duponceau, 1827)',
            'contamination': 'Public historical 1827 Lenni Lenape (Delaware)–English grammar (multilingual Wikisource, q3 proofread). See the L56 pinned CHURRO-DS audit.',
            'convention': CONVENTION,
            'era': 'Early 19th-century North America (1827)',
            'height': height,
            'image_sha256': img_sha,
            'image_url': f'{PDF_URL}#page={page_num}',
            'item_url': f'{ITEM_URL}?page={page_num}',
            'kind': 'Printed bilingual Indigenous grammar',
            'language': 'Lenni Lenape (Delaware) / English',
            'licence': 'Public Domain (1827 American Philosophical Society imprint on Wikimedia Commons). Wikisource contributors, pinned revision under CC BY-SA 4.0.',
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
