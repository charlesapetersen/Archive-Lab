#!/usr/bin/env python3
"""Stage paired whole-page and PP-DocLayoutV3 periodical reads for Colab.

Run under heavy-run.py with the Vision OCR lab Python. Only the frozen public
images and their crops are staged. Local truth stays with the original pack.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

import ext_colab_batch as E
import regions_cluster as C

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import layout_photo as L


def selected_periodicals() -> list[dict]:
    return [
        row for line in E.MANIFEST.read_text().splitlines()
        if (row := json.loads(line))['stratum'] == 'L13'
        or (row['stratum'] == 'E27' and row['kind'] == 'Printed science periodical')
    ]


def pack_candidates(directory: Path) -> tuple[list[dict], list[dict]]:
    lighton = json.loads((directory / 'b1s-lo.candidates.json').read_text())
    qwen = json.loads((directory / 'b2-qwen36-27b.candidates.json').read_text())
    glm = {
        'key': 'glm-ocr', 'model': 'zai-org/GLM-OCR',
        'ref': '2e85a62840ccac27daa451df36c736c4636b8628',
        'expected_sha': '2e85a62840ccac27daa451df36c736c4636b8628',
        'licence': 'MIT', 'adapter': 'vllm', 'mode': 'chat',
        'prompt': 'Text Recognition:', 'reduce': 'plain',
        'weight_limit_bytes': 4_000_000_000, 'pilot_min_ok': 1,
    }
    return [glm, *lighton], qwen


def stage(work: Path, kept: Path, *, full_size: bool = True) -> None:
    pages = selected_periodicals()
    if {group: sum(p['stratum'] == group for p in pages) for group in ('L13', 'E27')} != {'L13': 35, 'E27': 20}:
        raise ValueError('Frozen periodical coverage changed')
    files = E.index_names([kept, *E.default_search()], {E.slug(row) for row in pages})
    inputs = [(row, E.locate(row, files.get(E.slug(row), []))[0]) for row in pages]
    if not full_size:
        print(f'Verified {len(inputs)} frozen images and references')
        return

    source = work / 'periodicals-small'
    images = source / 'images'
    images.mkdir(parents=True)
    detections = work / 'pp.json'
    L.run_detector('pp', [{'id': E.slug(row), 'image': image} for row, image in inputs], detections)
    detected = json.loads(detections.read_text())['pages']

    manifest = []
    pairs = []
    for row, image in inputs:
        page = E.slug(row)
        meta = detected[page]
        whole = images / (page + image.suffix.lower())
        shutil.copyfile(image, whole)
        manifest.append({'id': page, 'image': whole.relative_to(source).as_posix(),
                         'sha256': row['image_sha256'], 'stratum': row['stratum']})
        raw = whole.read_bytes()
        regions = C.crops_for('pp', {'id': page}, {'pp': {page: meta['regions']}}, meta['w'], meta['h'])
        crop_ids = []
        for index, region in enumerate(regions, 1):
            crop_id = f'{page}--pp--{index:03d}'
            crop = images / (crop_id + '.jpg')
            data, _ = C.jpeg_crop(raw, region['px'])
            crop.write_bytes(data)
            manifest.append({'id': crop_id, 'image': crop.relative_to(source).as_posix(),
                             'sha256': hashlib.sha256(data).hexdigest(), 'stratum': row['stratum']})
            crop_ids.append(crop_id)
        pairs.append({'id': page, 'stratum': row['stratum'], 'truth_sha256': row['truth_sha256'], 'regions': crop_ids})

    E.jsonl(work / 'pairs.jsonl', pairs)
    E.jsonl(source / 'ext_manifest.jsonl', manifest)
    # Exercise both arms and both titles in the runner's standard three-image pilot.
    sample_ids = [pairs[0]['id'], next(c for pair in pairs if pair['stratum'] == 'L13' for c in pair['regions']),
                  next(pair['id'] for pair in pairs if pair['stratum'] == 'E27')]
    by_id = {row['id']: row for row in manifest}
    E.jsonl(source / 'pilot3.jsonl', [by_id[pid] for pid in sample_ids])
    (source / 'pack-type.json').write_text('{"pack_type":"vllm-ocr-ext"}\n')
    large = work / 'periodicals-large'
    shutil.copytree(source, large, copy_function=lambda src, dst: Path(dst).hardlink_to(src))
    for candidates, dest in zip(pack_candidates(Path(__file__).with_name('ext-batches')), (source, large), strict=True):
        (dest / 'candidates.json').write_text(json.dumps(candidates, indent=2) + '\n')

    size = sum(image.stat().st_size for image in images.iterdir())
    print(f'{len(pairs)} pages, {len(manifest) - len(pairs)} regions, {size / 1_000_000:.1f} MB per pack')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    parser.add_argument('--kept', type=Path, required=True)
    parser.add_argument('--verify-inputs', action='store_true')
    args = parser.parse_args()
    stage(args.work, args.kept, full_size=not args.verify_inputs)
