#!/usr/bin/env python3
"""Stage 30 real scanned Bodo (Devanagari) text blocks from sarvamai/indic-ocr-bench.

Images: original PNG crops from test/test-00000-of-00002.parquet (semantic block level,
visually verified genuine scanned/photographed printed prose book pages brx_164..219,
excluding synthetic UI renders and brochure/notice templates).
Transcription: ground-truth Unicode Devanagari Bodo text double-reviewed by human
language experts (per the sarvamai/indic-ocr-bench dataset card, Apache 2.0).
"""

import argparse
from hashlib import sha256
from pathlib import Path
import unicodedata

import extension_manifest as E

STRATUM = 'N274'
SOURCE = 'sarvam-indic-ocr-bench-brx'
REPO_URL = 'https://huggingface.co/datasets/sarvamai/indic-ocr-bench'
PARQUET_URL = f'{REPO_URL}/blob/main/test/test-00000-of-00002.parquet'
PARQUET_SHA256 = 'f7ba403891c7661383c048a03261fef0d5bab6666502cdf6450bd83b63e1a70a'

# Top 30 longest genuine scanned Bodo (Devanagari) book blocks in brx_164..219
# from test/test-00000-of-00002.parquet (all unique PNG crops and ground-truth texts;
# visually verified aged printed prose fiction/novels on contact sheet, excluding
# synthetic digital renders, brochure templates, and COVID notice duplicates;
# min side 40 px; 126-1,036 chars per block, 9,396 chars total).
DRAW = (
    'indic_ocr_bench_test_brx_165',
    'indic_ocr_bench_test_brx_166',
    'indic_ocr_bench_test_brx_169',
    'indic_ocr_bench_test_brx_170',
    'indic_ocr_bench_test_brx_171',
    'indic_ocr_bench_test_brx_174',
    'indic_ocr_bench_test_brx_176',
    'indic_ocr_bench_test_brx_177',
    'indic_ocr_bench_test_brx_178',
    'indic_ocr_bench_test_brx_179',
    'indic_ocr_bench_test_brx_182',
    'indic_ocr_bench_test_brx_183',
    'indic_ocr_bench_test_brx_184',
    'indic_ocr_bench_test_brx_187',
    'indic_ocr_bench_test_brx_190',
    'indic_ocr_bench_test_brx_192',
    'indic_ocr_bench_test_brx_196',
    'indic_ocr_bench_test_brx_198',
    'indic_ocr_bench_test_brx_200',
    'indic_ocr_bench_test_brx_201',
    'indic_ocr_bench_test_brx_203',
    'indic_ocr_bench_test_brx_204',
    'indic_ocr_bench_test_brx_207',
    'indic_ocr_bench_test_brx_208',
    'indic_ocr_bench_test_brx_209',
    'indic_ocr_bench_test_brx_210',
    'indic_ocr_bench_test_brx_211',
    'indic_ocr_bench_test_brx_213',
    'indic_ocr_bench_test_brx_216',
    'indic_ocr_bench_test_brx_217',
)

FIELDS = {
    'stratum': STRATUM,
    'source': SOURCE,
    'collection': (
        'Sarvam Indic OCR Bench (sarvamai/indic-ocr-bench), Bodo (Devanagari) '
        'test-split scanned printed book prose fiction text blocks'
    ),
    'language': 'Bodo',
    'script': 'Deva',
    'era': '20th-21st-century scanned printed books, novels, and short fiction',
    'kind': 'Scanned Bodo (Devanagari) printed book pages, prose fiction and dialogue',
    'licence': 'Apache 2.0 (sarvamai/indic-ocr-bench dataset card)',
    'edition_url': f'{REPO_URL}?language=Bodo',
    'publication_city': 'Kokrajhar',
    'publication_country': 'India',
    'publish_image': False,
    'convention': (
        '30 longest genuine photographed/scanned Bodo (Devanagari) semantic text-block PNG crops '
        'in the printed book range brx_164..219 from test/test-00000-of-00002.parquet '
        '(language="Bodo"; visually verified on contact sheet to exclude synthetic UI renders, '
        'trifold brochure templates, and digital notice duplicates; min side 40 px; 126-1,036 chars '
        'per block, 9,396 chars total). Mix of Bodo prose fiction and translated literary novels '
        'with dialogue and aged paper texture. Ground truth is taken verbatim from the gt column '
        '(NFC, CRLF->LF, whitespace collapsed per line, blank lines collapsed, stripped). Per the '
        'dataset card, all ground-truth text was reviewed twice by human language experts. Note: '
        'blocks are cropped semantic units rather than full pages.'
    ),
    'contamination': (
        'Drawn exclusively from the official sarvamai/indic-ocr-bench test split (Apache 2.0, published '
        '2026-09). Synthetic renders and brochure/notice duplicates excluded. No CHURRO-DS overlap '
        '(N274-churro-audit.json).'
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
            if row['language'] != 'Bodo':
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
        label = f'brx_{idx:03d}'
        staged.append(E.StagedPage(label, img_bytes, text, {
            'source_page': idx,
            'source_item_id': item_id,
            'item_url': f'{PARQUET_URL}?language=Bodo#{item_id}',
            'reference_url': f'{REPO_URL}?language=Bodo',
            'source_image_sha256': sha256(img_bytes).hexdigest(),
            'source_parquet_sha256': PARQUET_SHA256,
        }, suffix='.png'))
    return E.stage_stratum(output, staged, fields=FIELDS, image_checks={'fmt': 'PNG', 'min_side': 30},
                           verify=verify)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('parquet_path', type=Path, help='Path to test/test-00000-of-00002.parquet')
    parser.add_argument('output', type=Path)
    parser.add_argument('--draft', action='store_true', help='Stage before registering the draw pin')
    args = parser.parse_args()
    stage(args.parquet_path, args.output, verify=not args.draft)


if __name__ == '__main__':
    main()
