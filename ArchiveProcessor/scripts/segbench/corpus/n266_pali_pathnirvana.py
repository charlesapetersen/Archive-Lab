#!/usr/bin/env python3
"""Stage 30 full-page Pali (Sinhala script) printed scans from pathnirvana/sinhala-pali-ocr.

Images: original JPEG bytes from data/test-00000-of-00001.parquet (held-out BJT volumes 12, 29, 47).
Transcription: human-entered Unicode Sinhala-script Pali text from tipitaka.lk (aligned to printed lines).
"""

import argparse
from hashlib import sha256
from pathlib import Path
import unicodedata

import extension_manifest as E

STRATUM = 'N266'
SOURCE = 'pathnirvana-bjt-pali-test'
REPO_URL = 'https://huggingface.co/datasets/pathnirvana/sinhala-pali-ocr'
PARQUET_URL = f'{REPO_URL}/blob/main/data/test-00000-of-00001.parquet'
PARQUET_SHA256 = 'a8488a5ccfcc406a53e8c3b48cfd2b1615b69fb87439fc55a28e1d9c099c2438'

# 30 clean full-page Pali scans (10 evenly spaced pages from each held-out BJT test volume:
# Vol 12 Digha Nikaya Pathikavagga, Vol 29 Sutta Nipata Mahavagga, Vol 47 Vibhangappakarana).
# All selected rows have source='bjt', lang='pali', prompt=None, crop=None, no '**bold**' markup,
# and >=700 characters of body text.
DRAW = (
    'bjt/12/8', 'bjt/12/106', 'bjt/12/150', 'bjt/12/162', 'bjt/12/218',
    'bjt/12/284', 'bjt/12/300', 'bjt/12/312', 'bjt/12/336', 'bjt/12/360',
    'bjt/29/6', 'bjt/29/16', 'bjt/29/48', 'bjt/29/58', 'bjt/29/90',
    'bjt/29/180', 'bjt/29/190', 'bjt/29/216', 'bjt/29/254', 'bjt/29/322',
    'bjt/47/8', 'bjt/47/70', 'bjt/47/74', 'bjt/47/136', 'bjt/47/198',
    'bjt/47/212', 'bjt/47/242', 'bjt/47/272', 'bjt/47/302', 'bjt/47/322',
)

FIELDS = {
    'stratum': STRATUM,
    'source': SOURCE,
    'collection': (
        'Path Nirvana Foundation, Sinhala and Pali OCR (old prints), '
        'Buddha Jayanti Tripitaka (BJT) held-out test split (volumes 12, 29, 47)'
    ),
    'language': 'Pali',
    'script': 'Sinh',
    'era': '1960s-1980s (Buddha Jayanti Tripitaka, Sri Lanka government edition)',
    'kind': 'Printed Pali Buddhist canonical texts in Sinhala script (prose and verse)',
    'licence': 'CC BY 4.0 (pathnirvana/sinhala-pali-ocr dataset card)',
    'edition_url': REPO_URL,
    'publication_city': 'Colombo',
    'publication_country': 'Sri Lanka',
    'publish_image': False,
    'convention': (
        '30 full-page Pali scans (10 evenly spaced pages each from held-out BJT volumes 12, 29 and 47; '
        'all have crop=None, prompt=None, no **bold** markdown markup, and >=700 chars). '
        'Ground truth is taken verbatim from the parquet text column (NFC, CRLF->LF, stripped; blank lines preserved '
        'between paragraphs/verses). Per the dataset card, one printed line corresponds to one text line, '
        'end-of-line hyphens are kept, superscript digits mark footnote references, and running headers, '
        'page numbers, and printer footers are omitted. Dataset card notes ~1-2% character differences '
        'from corrected tipitaka.lk editions versus the physical print.'
    ),
    'contamination': (
        'Drawn exclusively from the official held-out test split (whole BJT volumes 12, 29 and 47 never trained on '
        'by pathnirvana/sinhala-pali-ocr-lightonocr-1b). No CHURRO-DS overlap (N266-churro-audit.json).'
    ),
    'gt_origin': 'external-human-unreviewed',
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
    tbl = pq.read_table(parquet_path, columns=['id', 'image', 'crop', 'text', 'prompt', 'source', 'lang'])
    out = {}
    for row in tbl.to_pylist():
        if row['id'] in DRAW:
            if row['source'] != 'bjt' or row['lang'] != 'pali':
                raise ValueError(f"unexpected source/lang for {row['id']}: {row['source']}/{row['lang']}")
            if row['crop'] is not None or row['prompt'] is not None:
                raise ValueError(f"unexpected crop/prompt for {row['id']}")
            out[row['id']] = (row['image']['bytes'], row['text'])
    return out


def stage(parquet_path, output, *, verify=True):
    rows = load_rows(parquet_path)
    staged = []
    for item_id in DRAW:
        if item_id not in rows:
            raise KeyError(item_id)
        img_bytes, raw_text = rows[item_id]
        text = normalize_text(raw_text)
        if '**' in text:
            raise ValueError(f'unexpected bold markup in {item_id}')
        if len(text) < 700:
            raise ValueError(f'{item_id} unexpectedly short: {len(text)} chars')
        _, vol, page_num = item_id.split('/')
        label = f'bjt{vol}_p{int(page_num):03d}'
        staged.append(E.StagedPage(label, img_bytes, text, {
            'source_page': int(page_num),
            'source_item_id': item_id,
            'source_volume': f'BJT-{vol}',
            'item_url': f'{PARQUET_URL}#{item_id}',
            'reference_url': f'{REPO_URL}',
            'source_image_sha256': sha256(img_bytes).hexdigest(),
            'source_parquet_sha256': PARQUET_SHA256,
        }, suffix='.jpg'))
    return E.stage_stratum(output, staged, fields=FIELDS, image_checks={'fmt': 'JPEG', 'min_side': 400},
                           verify=verify)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('parquet_path', type=Path, help='Path to data/test-00000-of-00001.parquet')
    parser.add_argument('output', type=Path)
    parser.add_argument('--draft', action='store_true', help='Stage before registering the draw pin')
    args = parser.parse_args()
    stage(args.parquet_path, args.output, verify=not args.draft)


if __name__ == '__main__':
    main()
