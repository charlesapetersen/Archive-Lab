#!/usr/bin/env python3
"""Stage Emakhuwa column crops of Gino Centis, "Método Macua" (2000), from the LIACC post-correction dataset.

Dataset: huggingface.co/datasets/LIACC/Emakhuwa-Portuguese-OCR-post-correction (Ali et al., EMNLP 2024).
Images are the parquet's `img_vmw` bytes; truth is its `post_correction_vmw` text, untouched apart from NFC.
Needs pyarrow and Pillow.
"""

import argparse
from hashlib import sha256
from pathlib import Path
import random

import pyarrow.parquet as pq

import extension_manifest as E

STRATUM = 'N263'
SOURCE = 'liacc-vmw-metodo-macua'
REVISION = 'fc1f155da4dd0ec1f9750dc306d0f43fb58d2d52'
PARQUET_SHA256 = '8f2e79da4c4b15244d3f833379e64f58c0ab120164fa070d742439f5f24b87c7'
DATASET_URL = 'https://huggingface.co/datasets/LIACC/Emakhuwa-Portuguese-OCR-post-correction'
MIN_CHARS = 300
PAGES = 30
SEED = 'N263'

FIELDS = {
    'stratum': STRATUM,
    'source': SOURCE,
    'collection': 'Gino Centis, Método Macua (2000), Emakhuwa columns, LIACC OCR post-correction dataset',
    'language': 'Makhuwa',
    'script': 'Latn',
    'era': '2000 printing',
    'kind': 'Printed Emakhuwa tales and lesson texts, single-column crops',
    'licence': (
        'Dataset card states CC BY 4.0; the rights status of the underlying book is unconfirmed. Private '
        'benchmark storage, publish_image=false.'
    ),
    'edition_url': DATASET_URL,
    'publication_country': 'Mozambique',
    'publish_image': False,
    'convention': (
        'Dataset text as deposited: Google Vision output corrected by two volunteers against the images. It '
        'breaks lines by sentence rather than printed line, rejoins hyphenated words, can omit attribution '
        'lines, and does not always keep the printed accents.'
    ),
    'contamination': (
        'Images and text are public on Hugging Face (2024), so a web-trained model may have seen them. No '
        'CHURRO-DS overlap (N263-churro-audit.json).'
    ),
    'gt_origin': 'external-human-unreviewed',
    'track': 'breadth',
}


def draw(rows):
    """One crop (the longest reference) per filename page number, then a seeded sample of those numbers."""
    best = {}
    for row in sorted(rows, key=lambda r: r['filename']):
        chars = len(row['post_correction_vmw'].strip())
        number = int(row['filename'].split('_')[0])
        if chars >= MIN_CHARS and (number not in best or chars > best[number][0]):
            best[number] = (chars, row)
    return [(n, best[n][1]) for n in sorted(random.Random(SEED).sample(sorted(best), PAGES))]


def stage(parquet, output, *, verify=True):
    if sha256(parquet.read_bytes()).hexdigest() != PARQUET_SHA256:
        raise ValueError('source parquet digest differs')
    rows = pq.read_table(parquet, columns=['filename', 'img_vmw', 'post_correction_vmw']).to_pylist()
    staged = []
    for number, row in draw(rows):
        image = row['img_vmw']['bytes']
        name = Path(row['filename']).stem
        staged.append(E.StagedPage(f'c{name}', image, row['post_correction_vmw'].strip(), {
            'source_page': number,
            'item_url': DATASET_URL,
            'reference_url': f'{DATASET_URL}/tree/{REVISION}',
            'source_filename': row['filename'],
            'source_image_sha256': sha256(image).hexdigest(),
        }, suffix='.png'))
    return E.stage_stratum(output, staged, fields=FIELDS, image_checks={'fmt': 'PNG', 'min_side': 600},
                           verify=verify)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('parquet', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--draft', action='store_true', help='Stage before registering the draw pin')
    args = parser.parse_args()
    stage(args.parquet, args.output, verify=not args.draft)


if __name__ == '__main__':
    main()
