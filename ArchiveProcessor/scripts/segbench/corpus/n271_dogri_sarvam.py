#!/usr/bin/env python3
"""Stage 30 real scanned Dogri (Devanagari) text blocks from sarvamai/indic-ocr-bench.

Images: original PNG crops from test/test-00001-of-00002.parquet (semantic block level,
filtered to genuine photographed/scanned pages with zero pure-white synthetic background).
Transcription: ground-truth Unicode Devanagari Dogri text double-reviewed by human
language experts (per the sarvamai/indic-ocr-bench dataset card, Apache 2.0).
"""

import argparse
from hashlib import sha256
from pathlib import Path
import unicodedata

import extension_manifest as E

STRATUM = 'N271'
SOURCE = 'sarvam-indic-ocr-bench-doi'
REPO_URL = 'https://huggingface.co/datasets/sarvamai/indic-ocr-bench'
PARQUET_URL = f'{REPO_URL}/blob/main/test/test-00001-of-00002.parquet'
PARQUET_SHA256 = '41c84f9af43e18462d71cc48a0e15e3b56c8310d01d27c7980a2e5d692209f9f'

# Top 30 longest genuine scanned Dogri (Devanagari) blocks from the official test
# split (all unique PNG crops and ground-truth texts; 0% pure-white background;
# synthetic renders doi_1, doi_4, doi_10, doi_11, doi_64 and Gita commentary blocks
# doi_300, doi_301, doi_302 excluded; min side 33 px; 89-686 chars per block,
# 4,763 chars total). Mix of printed fiction, drama, essays, and verse couplets.
DRAW = (
    'indic_ocr_bench_test_doi_119',
    'indic_ocr_bench_test_doi_122',
    'indic_ocr_bench_test_doi_133',
    'indic_ocr_bench_test_doi_134',
    'indic_ocr_bench_test_doi_144',
    'indic_ocr_bench_test_doi_147',
    'indic_ocr_bench_test_doi_149',
    'indic_ocr_bench_test_doi_162',
    'indic_ocr_bench_test_doi_163',
    'indic_ocr_bench_test_doi_164',
    'indic_ocr_bench_test_doi_165',
    'indic_ocr_bench_test_doi_166',
    'indic_ocr_bench_test_doi_170',
    'indic_ocr_bench_test_doi_181',
    'indic_ocr_bench_test_doi_196',
    'indic_ocr_bench_test_doi_197',
    'indic_ocr_bench_test_doi_198',
    'indic_ocr_bench_test_doi_200',
    'indic_ocr_bench_test_doi_201',
    'indic_ocr_bench_test_doi_202',
    'indic_ocr_bench_test_doi_203',
    'indic_ocr_bench_test_doi_204',
    'indic_ocr_bench_test_doi_205',
    'indic_ocr_bench_test_doi_218',
    'indic_ocr_bench_test_doi_220',
    'indic_ocr_bench_test_doi_223',
    'indic_ocr_bench_test_doi_225',
    'indic_ocr_bench_test_doi_299',
    'indic_ocr_bench_test_doi_304',
    'indic_ocr_bench_test_doi_305',
)

FIELDS = {
    'stratum': STRATUM,
    'source': SOURCE,
    'collection': (
        'Sarvam Indic OCR Bench (sarvamai/indic-ocr-bench), Dogri (Devanagari) '
        'test-split scanned book prose, drama, and verse text blocks'
    ),
    'language': 'Dogri',
    'script': 'Deva',
    'era': '20th-21st-century scanned printed books, fiction, drama, essays, and poetry',
    'kind': 'Scanned Dogri (Devanagari) book pages, fiction, drama, essays, and verse couplets',
    'licence': 'Apache 2.0 (sarvamai/indic-ocr-bench dataset card)',
    'edition_url': f'{REPO_URL}?language=Dogri',
    'publication_city': 'Jammu',
    'publication_country': 'India',
    'publish_image': False,
    'convention': (
        '30 longest genuine photographed/scanned Dogri (Devanagari) semantic text-block PNG crops '
        'from the official test split (language="Dogri", zero pure-white synthetic background pixels; '
        'synthetic UI/caption renders doi_1, doi_4, doi_10, doi_11, doi_64 and Gita commentary blocks '
        'doi_300, doi_301, doi_302 excluded; min side 33 px; 89-686 chars per block, 4,763 chars total). '
        'Mix of printed prose fiction, dramatic dialogue, essays, and verse couplets with aged paper and '
        'bleed-through. Ground truth is taken verbatim from the gt column (NFC, CRLF->LF, whitespace '
        'collapsed per line, blank lines collapsed, stripped). Per the dataset card, all ground-truth '
        'text was reviewed twice by human language experts. Note: blocks are cropped semantic units '
        'rather than full pages.'
    ),
    'contamination': (
        'Drawn exclusively from the official sarvamai/indic-ocr-bench test split (Apache 2.0, published '
        '2026-09). Synthetic renders and Gita commentary excluded. No CHURRO-DS overlap '
        '(N271-churro-audit.json).'
    ),
    'gt_origin': 'external-human-verified',
    'track': 'breadth',
}


def normalize_text(text):
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    out_lines = []
    for line in text.splitlines():
        s = ' '.join(line.split())
        if s:
            out_lines.append(s)
        elif out_lines and out_lines[-1] != '':
            out_lines.append('')
    while out_lines and out_lines[-1] == '':
        out_lines.pop()
    return unicodedata.normalize('NFC', '\n'.join(out_lines)).strip()


def load_rows(parquet_path):
    import pyarrow.parquet as pq

    raw_sha = sha256(parquet_path.read_bytes()).hexdigest()
    if raw_sha != PARQUET_SHA256:
        raise ValueError(f'parquet digest differs: got {raw_sha}, expected {PARQUET_SHA256}')
    tbl = pq.read_table(parquet_path, columns=['image', 'image_name', 'gt', 'language'])
    out = {}
    for row in tbl.to_pylist():
        name = row['image_name']
        if name in DRAW:
            if row['language'] != 'Dogri':
                raise ValueError(f"unexpected language for {name}: {row['language']}")
            out[name] = (row['image']['bytes'], row['gt'])
    return out


def stage(parquet_path, output, *, verify=True):
    rows = load_rows(parquet_path)
    staged = []
    for item_id in DRAW:
        if item_id not in rows:
            raise KeyError(item_id)
        img_bytes, raw_text = rows[item_id]
        text = normalize_text(raw_text)
        if len(text) < 85:
            raise ValueError(f'{item_id} unexpectedly short: {len(text)} chars')
        idx = int(item_id.rsplit('_', 1)[1])
        label = f'doi_{idx:03d}'
        staged.append(E.StagedPage(label, img_bytes, text, {
            'source_page': idx,
            'source_item_id': item_id,
            'item_url': f'{PARQUET_URL}?language=Dogri#{item_id}',
            'reference_url': f'{REPO_URL}?language=Dogri',
            'source_image_sha256': sha256(img_bytes).hexdigest(),
            'source_parquet_sha256': PARQUET_SHA256,
        }, suffix='.png'))
    return E.stage_stratum(output, staged, fields=FIELDS, image_checks={'fmt': 'PNG', 'min_side': 30},
                           verify=verify)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('parquet_path', type=Path, help='Path to test/test-00001-of-00002.parquet')
    parser.add_argument('output', type=Path)
    parser.add_argument('--draft', action='store_true', help='Stage before registering the draw pin')
    args = parser.parse_args()
    stage(args.parquet_path, args.output, verify=not args.draft)


if __name__ == '__main__':
    main()
