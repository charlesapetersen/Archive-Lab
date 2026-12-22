#!/usr/bin/env python3
"""Gemini 3.8 Flash whole/PP comparison using the panel's capped request ledger."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ocr_cloud as C
import ocr_panel as P

from regions_cluster import jpeg_crop

CACHE = Path.home() / 'Library/Caches/ArchiveSuiteRehearsal'
ROUTE = 'gemini3.8-flash'
CAP = 7.0
BASELINE = CACHE / 'ocr-panel-cloud'
GEOMETRY = CACHE / 'ocr-regions-gateway'


def stage(root: Path) -> None:
    freeze = json.loads((GEOMETRY / 'manifest.json').read_text())
    original = json.loads((BASELINE / 'manifest.json').read_text())
    if not freeze['prompt'] == original['prompt'] == P.PROMPT:
        raise ValueError('Panel and region prompts differ')
    if not freeze['max_tokens'] == original['max_tokens'] == P.MAX_TOKENS:
        raise ValueError('Panel and region token caps differ')
    if original['models'][ROUTE] != list(C.MODELS[ROUTE]):
        raise ValueError('The existing panel used a different model or provider')

    owner = {job['page']: job for job in original['jobs'] if job['scale'] == 'original'}
    pages = [p for p in freeze['pages'] if p['stratum'] != 'L9']
    if sum(p['set'] == 'owner99' for p in pages) != 96 or len(pages) != 105:
        raise ValueError('Expected the 96 and three frozen public pages per planned stratum')
    old_catalog = json.loads((BASELINE / 'catalog' / f'{ROUTE}.json').read_text())
    prices = next(e['pricing'] for e in old_catalog['data']['endpoints'] if e['tag'] == C.MODELS[ROUTE][1])

    images = root / 'images'
    responses = root / 'responses' / ROUTE
    images.mkdir(parents=True)
    responses.mkdir(parents=True)
    P.CACHE = root
    P.MODELS = {ROUTE: C.MODELS[ROUTE]}
    jobs, pairs = [], []
    for p in pages:
        pid = p['id']
        data = Path(p['image']).read_bytes()
        truth = Path(p['truth'])
        truth_sha = P.digest(truth.read_bytes())
        if p['set'] == 'owner99':
            if truth.resolve() != (P.TRUTH / 'truth' / (pid + '.txt')).resolve():
                raise ValueError(f'{pid}: unexpected owner reference path')
        elif truth_sha != p['truth_sha256']:
            raise ValueError(f'{pid}: frozen public reference differs')
        if P.digest(data) != p['sha256']:
            raise ValueError(f'{pid}: frozen image differs')
        page_job = dict(page=pid, id=pid + '-original', scale='original', sha256=p['sha256'])
        (images / (page_job['id'] + '.jpg')).write_bytes(data)
        if p['set'] == 'owner99':
            baseline = owner[pid]
            older = BASELINE / 'responses' / ROUTE / (baseline['id'] + '.json')
            reply = json.loads(older.read_text())
            expected = C.body(ROUTE, page_job, prices)
            request_digest = P.digest(json.dumps(expected, sort_keys=True).encode())
            if baseline['sha256'] != p['sha256'] or reply['meta']['request_sha256'] != request_digest:
                raise ValueError(f'{pid}: cached whole-page request differs')
            # Reuse the reply, without adding its prior charge to this item's ledger.
            P.save(responses / older.name, reply)
        jobs.append(page_job)

        crops = []
        for index, crop in enumerate(p['crops']['pp-doclayoutv3'], 1):
            crop_id = f'{pid}--pp--{index:03d}'
            cut, _ = jpeg_crop(data, crop['px'])
            (images / (crop_id + '.jpg')).write_bytes(cut)
            jobs.append(dict(page=pid, id=crop_id, scale='original', sha256=P.digest(cut)))
            crops.append(crop_id)
        pairs.append({**{k: p[k] for k in ('truth', 'stratum', 'annotations', 'kind', 'set')},
                      'truth_sha256': truth_sha, 'prior_truth_sha256': p['truth_sha256'],
                      'id': pid, 'whole': page_job['id'], 'regions': crops})

    P.save(root / 'manifest.json', {
        'jobs': jobs, 'pairs': pairs, 'cap': CAP, 'prompt': P.PROMPT, 'max_tokens': P.MAX_TOKENS,
        'model': list(C.MODELS[ROUTE]), 'probe': freeze['pilot'],
    })
    print(f'{len(pairs)} pairs, {len(jobs) - len(pairs)} crops, {len(jobs) - len(list(responses.iterdir()))} new requests')


def collect(root: Path, mode: str) -> None:
    def manifest():
        m = json.loads((root / 'manifest.json').read_text())
        if (m['cap'], m['prompt'], m['max_tokens'], m['model']) != (
            CAP, P.PROMPT, P.MAX_TOKENS, list(C.MODELS[ROUTE]),
        ):
            raise ValueError('Frozen paid-run settings differ')
        return m

    P.CACHE, P.MODELS, P.CAP = root, {ROUTE: C.MODELS[ROUTE]}, CAP
    P.manifest, P.endpoint, P.body, P.reservation = manifest, C.endpoint, C.body, C.reservation
    P.PROBE = set(manifest()['probe'])
    P.estimate = lambda: print(f'New charges so far USD {P.spent():.4f}')
    if mode == 'catalog':
        endpoint = C.endpoint(ROUTE)
        print(f"{endpoint['tag']}: each pending request reserves USD {C.reservation(endpoint):.4f}")
    else:
        P.collect(probe=mode == 'pilot', only=ROUTE)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('stage', 'catalog', 'pilot', 'collect'))
    parser.add_argument('work', type=Path)
    args = parser.parse_args()
    if args.mode == 'stage':
        stage(args.work)
    else:
        collect(args.work, args.mode)
