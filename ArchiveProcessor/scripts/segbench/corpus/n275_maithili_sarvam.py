#!/usr/bin/env python3
"""Stage 30 real scanned Maithili (Devanagari) text blocks from sarvamai/indic-ocr-bench.

Images: original PNG crops from test/test-00001-of-00002.parquet (semantic block level,
visually verified genuine scanned/photographed printed prose book pages mai_197..279,
excluding synthetic digital renders, exam/COVID notices, and Hindi-dominant dialogue blocks).
Transcription: ground-truth Unicode Devanagari Maithili text double-reviewed by human
language experts (per the sarvamai/indic-ocr-bench dataset card, Apache 2.0).
"""

import argparse
from hashlib import sha256
from pathlib import Path
import unicodedata

import extension_manifest as E

STRATUM = 'N275'
SOURCE = 'sarvam-indic-ocr-bench-mai'
REPO_URL = 'https://huggingface.co/datasets/sarvamai/indic-ocr-bench'
PARQUET_URL = f'{REPO_URL}/blob/main/test/test-00001-of-00002.parquet'
PARQUET_SHA256 = '41c84f9af43e18462d71cc48a0e15e3b56c8310d01d27c7980a2e5d692209f9f'

# Top 30 longest genuine scanned Maithili (Devanagari) book blocks in mai_197..279
# from test/test-00001-of-00002.parquet (all unique PNG crops and ground-truth texts;
# visually verified aged printed prose fiction/stories on contact sheets 06-09, excluding
# synthetic exam/COVID notices mai_181..196, tiny fragments min_side < 30 px, and
# Hindi-dialogue-heavy blocks mai_249/mai_254; min side 45 px; 174-1,111 chars per block,
# 9,665 chars total).
DRAW = (
    'indic_ocr_bench_test_mai_197',
    'indic_ocr_bench_test_mai_198',
    'indic_ocr_bench_test_mai_199',
    'indic_ocr_bench_test_mai_201',
    'indic_ocr_bench_test_mai_208',
    'indic_ocr_bench_test_mai_209',
    'indic_ocr_bench_test_mai_215',
    'indic_ocr_bench_test_mai_216',
    'indic_ocr_bench_test_mai_218',
    'indic_ocr_bench_test_mai_222',
    'indic_ocr_bench_test_mai_230',
    'indic_ocr_bench_test_mai_231',
    'indic_ocr_bench_test_mai_232',
    'indic_ocr_bench_test_mai_235',
    'indic_ocr_bench_test_mai_239',
    'indic_ocr_bench_test_mai_243',
    'indic_ocr_bench_test_mai_246',
    'indic_ocr_bench_test_mai_247',
    'indic_ocr_bench_test_mai_248',
    'indic_ocr_bench_test_mai_252',
    'indic_ocr_bench_test_mai_253',
    'indic_ocr_bench_test_mai_263',
    'indic_ocr_bench_test_mai_264',
    'indic_ocr_bench_test_mai_265',
    'indic_ocr_bench_test_mai_266',
    'indic_ocr_bench_test_mai_267',
    'indic_ocr_bench_test_mai_269',
    'indic_ocr_bench_test_mai_271',
    'indic_ocr_bench_test_mai_276',
    'indic_ocr_bench_test_mai_279',
)

FIELDS = {
    'stratum': STRATUM,
    'source': SOURCE,
    'collection': (
        'Sarvam Indic OCR Bench (sarvamai/indic-ocr-bench), Maithili (Devanagari) '
        'test-split scanned printed book prose fiction and dialogue text blocks'
    ),
    'language': 'Maithili',
    'script': 'Deva',
    'era': '20th-21st-century scanned printed books, novels, and short fiction',
    'kind': 'Scanned Maithili (Devanagari) printed book pages, prose fiction and dialogue',
    'licence': 'Apache 2.0 (sarvamai/indic-ocr-bench dataset card)',
    'edition_url': f'{REPO_URL}?language=Maithili',
    'publication_city': 'Darbhanga',
    'publication_country': 'India',
    'publish_image': False,
    'convention': (
        '30 longest genuine photographed/scanned Maithili (Devanagari) semantic text-block PNG crops '
        'in the printed book range mai_197..279 from test/test-00001-of-00002.parquet '
        '(language="Maithili"; visually verified on contact sheets 06-09 to exclude synthetic exam/COVID '
        'notices mai_181..196, tiny fragments with min side < 30 px, and Hindi-dialogue-heavy blocks '
        'mai_249 and mai_254; min side 45 px; 174-1,111 chars per block, 9,665 chars total). '
        'Ground truth is taken verbatim from the gt column (NFC, CRLF->LF, whitespace collapsed per line, '
        'blank lines collapsed, stripped). Per the dataset card, all ground-truth text was reviewed twice '
        'by human language experts. Note: blocks are cropped semantic units rather than full pages.'
    ),
    'contamination': (
        'Drawn exclusively from the official sarvamai/indic-ocr-bench test split (Apache 2.0, published '
        '2026-09). Synthetic renders, exam/COVID notices, and Hindi-dominant dialogue blocks excluded. '
        'No CHURRO-DS overlap (N275-churro-audit.json).'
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
            if row['language'] != 'Maithili':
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
        if len(text) < 120:
            raise ValueError(f'{item_id} unexpectedly short: {len(text)} chars')
        idx = int(item_id.rsplit('_', 1)[1])
        label = f'mai_{idx:03d}'
        staged.append(E.StagedPage(label, img_bytes, text, {
            'source_page': idx,
            'source_item_id': item_id,
            'item_url': f'{PARQUET_URL}?language=Maithili#{item_id}',
            'reference_url': f'{REPO_URL}?language=Maithili',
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
