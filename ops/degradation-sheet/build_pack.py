#!/usr/bin/env python3
"""Builds the rating sheet's image pack (W52.bench-index-degradation-sheet-prep).

Run: uv run --no-project --with pillow python3 ops/degradation-sheet/build_pack.py
Writes the private pack (images, never committed) and the committed key that maps page codes back to
source clusters. Every image is checked against its frozen checksum first.
"""
import argparse
import hashlib
import json
import random
from pathlib import Path

from PIL import Image

REPO = Path(__file__).resolve().parents[2]
BENCH = REPO / 'ArchiveProcessor/segbench-results'
CANDIDATES = BENCH / 'archiveocr-index/degradation-candidates.json'
KEY = BENCH / 'archiveocr-index/degradation-sheet-key.json'
MANIFEST = BENCH / 'bench-corpus/manifest-ext-v1.jsonl'
STORE = Path.home() / 'Models/archive-suite/bench-corpus'
MAX_WIDTH = 2600
SEED = 20261223


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def samples():
    rows = {(r['stratum'], r['page_id']): r for r in map(json.loads, MANIFEST.read_text().splitlines())}
    for cand in json.loads(CANDIDATES.read_text())['candidates']:
        stratum = cand['source_cluster_id'].split(':')[0]
        for page in cand['sample_page_ids']:
            want = rows[(stratum, page)]['image_sha256']
            folder = STORE / 'extension-v1/kept' / stratum
            found = next((f for f in sorted(folder.rglob('*'))
                          if f.suffix.lower() in ('.jpg', '.jpeg', '.png', '.tif') and sha256(f) == want), None)
            if found is None:
                raise SystemExit(f'no image matching the frozen checksum: {stratum} {page}')
            yield {'source_cluster_id': cand['source_cluster_id'], 'page_id': page, 'image_sha256': want}, found


def export(source, target):
    Image.MAX_IMAGE_PIXELS = None
    with Image.open(source) as image:
        if image.mode in ('RGBA', 'LA', 'P'):
            image = image.convert('RGBA')
            image = Image.alpha_composite(Image.new('RGBA', image.size, 'white'), image)
        image = image.convert('L' if image.mode == 'L' else 'RGB')
        if image.width > MAX_WIDTH:
            image = image.resize((MAX_WIDTH, round(image.height * MAX_WIDTH / image.width)), Image.LANCZOS)
        image.save(target, 'JPEG', quality=92)
        return image.size


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, default=STORE / 'degradation-sheet/pack/ArchiveDegradationPack')
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    found = list(samples())
    random.Random(SEED).shuffle(found)
    pack, key = [], {}
    for number, (entry, source) in enumerate(found, 1):
        code = f'p{number:02d}'
        width, height = export(source, args.out / f'{code}.jpg')
        pack.append({'code': code, 'file': f'{code}.jpg', 'width': width, 'height': height})
        key[code] = entry
    (args.out / 'pack.json').write_text(json.dumps({'schema': 'archive-degradation-pack/1', 'pages': pack}, indent=1) + '\n')
    KEY.write_text(json.dumps({'schema': 'archive-degradation-key/1', 'seed': SEED, 'pages': key}, indent=1) + '\n')
    print(f'{len(pack)} pages -> {args.out}')


if __name__ == '__main__':
    main()
