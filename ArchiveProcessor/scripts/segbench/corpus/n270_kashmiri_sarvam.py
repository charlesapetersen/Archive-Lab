#!/usr/bin/env python3
"""Stage 30 real scanned Kashmiri (Perso-Arabic Nastaliq) text blocks from sarvamai/indic-ocr-bench.

Images: original PNG crops from test/test-00001-of-00002.parquet (semantic block level,
filtered to genuine photographed/scanned pages with zero pure-white synthetic background).
Transcription: ground-truth Unicode Perso-Arabic Kashmiri text double-reviewed by human
language experts (per the sarvamai/indic-ocr-bench dataset card, Apache 2.0).
"""

import argparse
from hashlib import sha256
from pathlib import Path
import unicodedata

import extension_manifest as E

STRATUM = 'N270'
SOURCE = 'sarvam-indic-ocr-bench-kas'
REPO_URL = 'https://huggingface.co/datasets/sarvamai/indic-ocr-bench'
PARQUET_URL = f'{REPO_URL}/blob/main/test/test-00001-of-00002.parquet'
PARQUET_SHA256 = '41c84f9af43e18462d71cc48a0e15e3b56c8310d01d27c7980a2e5d692209f9f'

# Top 30 longest genuine scanned Kashmiri (Perso-Arabic Nastaliq) blocks from the
# official test split (all unique PNG crops and ground-truth texts; 0% pure-white
# background to exclude synthetic exam-notice renders; min side 131 px;
# 98-788 chars per block, 7,547 chars total). Mix of printed Nastaliq books,
# poetry, literary criticism, cultural essays, and calligraphic/handwritten prose
# blocks (e.g., kas_160, kas_165); zero scriptural/canonical texts.
DRAW = (
    'indic_ocr_bench_test_kas_9',
    'indic_ocr_bench_test_kas_13',
    'indic_ocr_bench_test_kas_14',
    'indic_ocr_bench_test_kas_27',
    'indic_ocr_bench_test_kas_28',
    'indic_ocr_bench_test_kas_29',
    'indic_ocr_bench_test_kas_30',
    'indic_ocr_bench_test_kas_33',
    'indic_ocr_bench_test_kas_34',
    'indic_ocr_bench_test_kas_35',
    'indic_ocr_bench_test_kas_37',
    'indic_ocr_bench_test_kas_38',
    'indic_ocr_bench_test_kas_39',
    'indic_ocr_bench_test_kas_41',
    'indic_ocr_bench_test_kas_42',
    'indic_ocr_bench_test_kas_44',
    'indic_ocr_bench_test_kas_45',
    'indic_ocr_bench_test_kas_48',
    'indic_ocr_bench_test_kas_52',
    'indic_ocr_bench_test_kas_53',
    'indic_ocr_bench_test_kas_57',
    'indic_ocr_bench_test_kas_60',
    'indic_ocr_bench_test_kas_61',
    'indic_ocr_bench_test_kas_62',
    'indic_ocr_bench_test_kas_65',
    'indic_ocr_bench_test_kas_66',
    'indic_ocr_bench_test_kas_157',
    'indic_ocr_bench_test_kas_160',
    'indic_ocr_bench_test_kas_165',
    'indic_ocr_bench_test_kas_168',
)

FIELDS = {
    'stratum': STRATUM,
    'source': SOURCE,
    'collection': (
        'Sarvam Indic OCR Bench (sarvamai/indic-ocr-bench), Kashmiri (Perso-Arabic Nastaliq) '
        'test-split scanned book and prose text blocks'
    ),
    'language': 'Kashmiri',
    'script': 'Arab',
    'era': '20th-21st-century scanned printed books, poetry, essays, and calligraphic/handwritten prose',
    'kind': 'Scanned Kashmiri (Perso-Arabic Nastaliq) book pages, literary criticism, poetry, and prose blocks',
    'licence': 'Apache 2.0 (sarvamai/indic-ocr-bench dataset card)',
    'edition_url': f'{REPO_URL}?language=Kashmiri',
    'publication_city': 'Srinagar',
    'publication_country': 'India',
    'publish_image': False,
    'convention': (
        '30 longest genuine photographed/scanned Kashmiri (Perso-Arabic Nastaliq) semantic text-block '
        'PNG crops from the official test split (language="Kashmiri", zero pure-white synthetic '
        'background pixels to exclude synthetic born-digital 2021 exam-notice renders; min side 131 px; '
        '98-788 chars per block, 7,547 chars total). Mix of printed Nastaliq books and calligraphic/'
        'handwritten prose blocks (e.g., kas_160, kas_165). Ground truth is taken verbatim from the gt '
        'column (NFC, CRLF->LF, whitespace collapsed per line, blank lines collapsed, stripped). Per the '
        'dataset card, all ground-truth text was reviewed twice by human language experts. Note: blocks '
        'are cropped semantic units rather than full pages.'
    ),
    'contamination': (
        'Drawn exclusively from the official sarvamai/indic-ocr-bench test split (Apache 2.0, published '
        '2026-09). Synthetic born-digital exam-notice templates excluded. No CHURRO-DS overlap '
        '(N270-churro-audit.json).'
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
            if row['language'] != 'Kashmiri':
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
        if len(text) < 90:
            raise ValueError(f'{item_id} unexpectedly short: {len(text)} chars')
        idx = int(item_id.rsplit('_', 1)[1])
        label = f'kas_{idx:03d}'
        staged.append(E.StagedPage(label, img_bytes, text, {
            'source_page': idx,
            'source_item_id': item_id,
            'item_url': f'{PARQUET_URL}?language=Kashmiri#{item_id}',
            'reference_url': f'{REPO_URL}?language=Kashmiri',
            'source_image_sha256': sha256(img_bytes).hexdigest(),
            'source_parquet_sha256': PARQUET_SHA256,
        }, suffix='.png'))
    return E.stage_stratum(output, staged, fields=FIELDS, image_checks={'fmt': 'PNG', 'min_side': 120},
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
