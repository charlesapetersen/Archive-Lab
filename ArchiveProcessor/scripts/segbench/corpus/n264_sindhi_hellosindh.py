#!/usr/bin/env python3
"""Stage 12 full-page Sindhi printed scans/photos from hellosindh/Sindhi-OCR-Benchmark.

Images: JPEG pages from images/pages/hs{n}.jpg in the public Hugging Face dataset.
Transcription: human-entered transcripts from metadata.csv (type=full_page).
"""

import argparse
import csv
from hashlib import sha256
import io
from pathlib import Path
import unicodedata

import extension_manifest as E

STRATUM = 'N264'
SOURCE = 'hellosindh-sd-ocr-benchmark'
REPO_URL = 'https://huggingface.co/datasets/hellosindh/Sindhi-OCR-Benchmark'
METADATA_SHA256 = 'b140f0a5bb79c47b34473ff4952e886ff5514a90f388433e5267a4308c86caf0'
# 12 black-on-white printed Sindhi pages:
# - hs18..hs25: 8 curved phone-photo pages from Abbas Korejo, Jadid Kahani: Fan ain Mauzoo (post-2014)
# - hs11: author biography page (Mir Rahimdad Khan Molai Shaidai, 1894-)
# - hs27: historical journal article page (P. Hardy on Chachnama)
# - hs1, hs2: dense printed editorial/news prose excerpts
# Excluded: hs17 (omits English words and email footer), hs15/hs26 (white text on glossy/red covers),
# hs16 (title page, 53 chars), and hs3..hs10, hs12..hs14 (short 4-9 line excerpts under 400 chars).
DRAW = (1, 2, 11, 18, 19, 20, 21, 22, 23, 24, 25, 27)

FIELDS = {
    'stratum': STRATUM,
    'source': SOURCE,
    'collection': 'Hello Sindh, Sindhi OCR Benchmark (full_page subset from Sindh Salamat and Sindh.org books)',
    'language': 'Sindhi',
    'script': 'Arab',
    'era': 'late 20th to early 21st century Sindhi print (incl. post-2014 literary criticism monograph)',
    'kind': 'Printed Sindhi books, editorial prose, biography, and historical journal pages in Arabic script',
    'licence': (
        'Hugging Face dataset card declares no explicit licence; books credited to Sindh Salamat and Sindh.org. '
        'Private benchmark storage, publish_image=false.'
    ),
    'edition_url': REPO_URL,
    'publication_city': 'Sindh',
    'publication_country': 'Pakistan',
    'publish_image': False,
    'convention': (
        '12 black-on-white printed pages drawn from the 27 full_page items (excluding short snippets under 400 chars, '
        'cover pages with white-on-colour text, title page, and hs17 which omits printed English words and footer). '
        'Ground truth is taken verbatim from metadata.csv (NFC, CRLF->LF, stripped). Running footers and page numbers '
        'on hs18..hs25 are kept as transcribed. Mixed Latin terms (e.g. Plot, Characters, Monologue, Original) are kept '
        'verbatim. Dataset README notes Unicode heh variants (ه U+0647, ہ U+06C1, ھ U+06BE) vary across Sindhi print '
        'and keyboards; transcripts are left unedited.'
    ),
    'contamination': (
        'Public test benchmark on Hugging Face (explicitly released for evaluation, not training). '
        'No CHURRO-DS overlap (N264-churro-audit.json). Check specialist overlap with hellosindh/Sindhi-OCR '
        'and bodhan-ai/indic-ocr when interpreting specialist scores.'
    ),
    'gt_origin': 'external-human-unreviewed',
    'track': 'breadth',
}


def normalize_text(text):
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    lines = [' '.join(line.split()) for line in text.splitlines()]
    return unicodedata.normalize('NFC', '\n'.join(l for l in lines if l)).strip()


def load_rows(meta_path):
    raw = meta_path.read_bytes()
    if sha256(raw).hexdigest() != METADATA_SHA256:
        raise ValueError(f'metadata.csv digest differs: {meta_path.name}')
    out = {}
    for row in csv.DictReader(io.StringIO(raw.decode('utf-8'))):
        if row.get('type') == 'full_page':
            out[row['file_name']] = row['text']
    return out


def stage(src_dir, output, *, verify=True):
    rows = load_rows(src_dir / 'metadata.csv')
    staged = []
    for n in DRAW:
        rel = f'images/pages/hs{n}.jpg'
        img_path = src_dir / rel
        if not img_path.exists():
            raise FileNotFoundError(img_path)
        if rel not in rows:
            raise KeyError(rel)
        img_bytes = img_path.read_bytes()
        text = normalize_text(rows[rel])
        if len(text) < 400:
            raise ValueError(f'hs{n} unexpectedly short: {len(text)} chars')
        staged.append(E.StagedPage(f'hs{n:02d}', img_bytes, text, {
            'source_page': n,
            'item_url': f'{REPO_URL}/blob/main/{rel}',
            'reference_url': f'{REPO_URL}/blob/main/metadata.csv',
            'source_image_sha256': sha256(img_bytes).hexdigest(),
            'source_metadata_sha256': METADATA_SHA256,
        }, suffix='.jpg'))
    return E.stage_stratum(output, staged, fields=FIELDS, image_checks={'fmt': 'JPEG', 'min_side': 400},
                           verify=verify)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('src_dir', type=Path, help='Directory containing metadata.csv and images/pages/hs*.jpg')
    parser.add_argument('output', type=Path)
    parser.add_argument('--draft', action='store_true', help='Stage before registering the draw pin')
    args = parser.parse_args()
    stage(args.src_dir, args.output, verify=not args.draft)


if __name__ == '__main__':
    main()
