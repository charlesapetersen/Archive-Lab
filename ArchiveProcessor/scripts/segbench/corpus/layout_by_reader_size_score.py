#!/usr/bin/env python3
"""Score verified whole/region pairs and summarize the saved October experiment."""
from __future__ import annotations

import argparse
import hashlib
import json
import statistics
from collections import defaultdict
from pathlib import Path

import layout_by_reader_size as L
import layout_by_reader_size_cloud as G
from layout_pair_newspapers import paired
from ocr_panel_score import score
from regions_orderfree import page_scores

RESULTS = L.E.REPO / 'ArchiveProcessor/segbench-results'
GROUPS = ('the 96', 'clippings', 'tables', 'handwritten', 'typed, no table or clipping',
          'L1', 'L3', 'L4', 'L13', 'E27')
LABELS = {
    'glm-ocr': 'GLM-OCR', 'paddleocr-vl1.5': 'PaddleOCR-VL 1.5', 'lightonocr3-4b': 'LightOnOCR-3 4B',
    'qwen3.6-27b': 'Qwen3.6-27B FP8', 'gemini-3.7-flash-gw': 'Gemini 3.7 Flash', G.ROUTE: 'Gemini 3.8 Flash',
}


def jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines()]


def cached_rows() -> list[dict]:
    data = json.loads((RESULTS / 'bench-corpus/regions-orderfree-20261030.json').read_text())['rows']
    whole = {(r['route'], r['group']): r for r in data if r['arm'] == 'whole'}
    return [
        dict(route=r['route'], group=r['group'], arm=r['arm'], n=r['n'], metric='NewsBench bowF1',
             whole=whole[r['route'], r['group']]['bowf1'], regions=r['bowf1'],
             delta=r['d_bowf1'], strict=r['d_nes'], answered=[whole[r['route'], r['group']]['ok'], r['ok']])
        for r in data if r['group'] in GROUPS and r['arm'] in ('pp-doclayoutv3', 'doclayout_yolo')
    ]


def read_cloud(root: Path) -> tuple[list[dict], dict]:
    source = json.loads((root / 'manifest.json').read_text())
    if list((root / 'pending').glob('*.json')):
        raise ValueError('Unsettled Gemini request')
    jobs = {r['id']: r for r in source['jobs']}
    calls = jsonl(root / 'calls.jsonl')
    new = {r['job']: r for r in calls}
    if len(calls) != len(new):
        raise ValueError('Duplicate paid call records')

    def read(rid):
        job = jobs[rid]
        r = json.loads((root / 'responses' / G.ROUTE / (rid + '.json')).read_text())
        rec = r['meta']
        if (rec['job'], rec['page'], rec['model'], rec['provider_slug']) != (
            rid, job['page'], source['model'][0], source['model'][1],
        ):
            raise ValueError(f'{rid}: Gemini receipt identity differs')
        if rid in new and new[rid] != rec:
            raise ValueError(f'{rid}: Gemini receipt and ledger differ')
        return (r['parsed'] or {}).get('text', '')

    rows = []
    chart = defaultdict(list)
    for p in source['pairs']:
        ref = Path(p['truth'])
        if L.E.sha(ref) != p['truth_sha256']:
            raise ValueError(f"{p['id']}: Gemini reference changed")
        truth = ref.read_text()
        if p['set'] == 'owner99':
            groups = ['the 96', *p['annotations']]
        else:
            groups = [p['stratum']]
        texts = [read(p['whole']), '\n\n'.join(filter(None, map(read, p['regions'])))]
        scores = [page_scores(truth, t, p['stratum'], True) for t in texts]
        rows.append((groups, scores))
        if p['set'] == 'owner99':
            cost = sum(new[rid]['cost'] for rid in p['regions'])
            stats = (scores[1]['nes'], scores[1]['ok'], cost)
            chart['overall'].append(stats)
            chart[p['kind']].append(stats)
    return summarize(G.ROUTE, rows, 'bowf1', 'NewsBench bowF1'), {
        'calls': len(calls), 'failed': sum(r['status'] != 'ok' for r in calls),
        'usd': round(sum(r['cost'] for r in calls), 6),
        'updated_truth_pages': sum(p['prior_truth_sha256'] != p['truth_sha256'] for p in source['pairs']),
        'chart': {group: {'n': len(items), 'nes': statistics.mean(x[0] for x in items),
                          'ok': sum(x[1] for x in items), 'cost': sum(x[2] for x in items)}
                  for group, items in chart.items()},
    }


def read_periodicals(work: Path, kept: Path, pack_size: str) -> tuple[list[dict], dict]:
    name = 'w46-layout-size-periodicals-' + pack_size
    pack = work / 'colab/packs' / name
    result = work / 'colab/results' / name
    status = json.loads((result / 'run_status.json').read_text())
    jobs = {r['id']: r for r in jsonl(pack / 'ext_manifest.jsonl')}
    pairs = jsonl(work / 'pairs.jsonl')
    sources = {L.E.slug(r): r for r in L.selected_periodicals()}
    inputs = L.E.index_names([kept, *L.E.default_search()], set(sources))
    if status['state'] != 'COMPLETED' or status['verified_images'] != len(jobs):
        raise ValueError(f'{name}: incomplete or unverified Colab run')
    expected = [rid for p in pairs for rid in [p['id'], *p['regions']]]
    if len(set(expected)) != len(expected) or set(expected) != set(jobs) or set(sources) != {p['id'] for p in pairs}:
        raise ValueError(f'{name}: frozen page, crop and request inventories differ')

    def ref(p):
        r = sources[p['id']]
        if (p['stratum'], p['truth_sha256'], jobs[p['id']]['sha256']) != (
            r['stratum'], r['truth_sha256'], r['image_sha256'],
        ):
            raise ValueError(f"{p['id']}: frozen periodical identity differs")
        return L.E.locate(r, inputs[p['id']])[1].read_text()

    references = {p['id']: ref(p) for p in pairs}
    out = []
    receipts = {}
    for candidate in json.loads((pack / 'candidates.json').read_text()):
        key = candidate['key']
        directory = result / 'ext' / key
        folders = list(directory.glob('results/ocr/*'))
        if len(folders) != 1:
            raise ValueError(f'{key}: expected one terminal receipt directory')
        contract = json.loads((directory / 'cache-contract.json').read_text())
        run = json.loads((directory / 'status.json').read_text())
        prompt_sha = hashlib.sha256(candidate['prompt'].encode()).hexdigest()
        if (contract['model'], contract['revision'], contract['prompt_sha256'], contract['greedy']) != (
            candidate['model'], candidate['expected_sha'], prompt_sha, True,
        ) or run['state'] != 'completed_raw' or run['terminal'] != len(jobs):
            raise ValueError(f'{key}: completed run settings or coverage differ from the pack')
        records = {}
        for rid, entry in jobs.items():
            r = json.loads((folders[0] / (rid + '.json')).read_text())
            if (r['id'], r['sha256'], r['model']) != (rid, entry['sha256'], candidate['model']):
                raise ValueError(f'{key}/{rid}: periodical receipt identity differs')
            records[rid] = r
        rows = []
        for p in pairs:
            ids = [[p['id']], p['regions']]
            scores = []
            for arm in ids:
                text = '\n\n'.join(records[rid]['raw'] for rid in arm if records[rid]['status'] == 'ok')
                scores.append({'ok': bool(text), **score(references[p['id']], text, 'extension-v1')})
            rows.append(([p['stratum']], scores))
        route = 'qwen3.6-27b' if key == 'qwen36-27b' else key
        out.extend(summarize(route, rows, 'word_f1', 'Unicode word F1'))
        receipts[route] = {'runtime_seconds': run['wall_s'], 'requests': len(records), 'capped': sum(r['status'] == 'cap' for r in records.values()),
                           'errors': sum(r['status'] == 'error' for r in records.values()),
                           'model': contract['model'], 'revision': contract['revision'],
                           'max_new_tokens': contract['max_new_tokens'], 'versions': contract['versions']}
    return out, receipts


def summarize(route: str, rows: list, field: str, metric: str) -> list[dict]:
    groups = defaultdict(list)
    for names, pair in rows:
        for name in names:
            groups[name].append(pair)
    result = []
    for name, pairs in groups.items():
        whole, regions = zip(*pairs)
        w = [r[field] for r in whole]
        q = [r[field] for r in regions]
        result.append(dict(route=route, group=name, arm='pp-doclayoutv3', metric=metric, n=len(pairs),
                           whole=statistics.mean(w), regions=statistics.mean(q), delta=paired(q, w),
                           strict=paired([r['nes'] for r in regions], [r['nes'] for r in whole]),
                           answered=[sum(r['ok'] for r in whole), sum(r['ok'] for r in regions)]))
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--kept', type=Path, required=True)
    parser.add_argument('--include', nargs='*', choices=('cloud', 'small', 'large'), default=('cloud', 'small', 'large'))
    args = parser.parse_args()
    out = {'rows': cached_rows(), 'paid': None, 'periodical_runs': {}}
    if 'cloud' in args.include:
        rows, out['paid'] = read_cloud(args.work / 'gemini38-v2')
        out['rows'].extend(rows)
    for size in ('small', 'large'):
        if size not in args.include:
            continue
        rows, receipts = read_periodicals(args.work, args.kept, size)
        out['rows'].extend(rows)
        out['periodical_runs'].update(receipts)
    out['rows'].sort(key=lambda r: (GROUPS.index(r['group']), r['route'], r['arm']))
    for row in out['rows']:
        row['reader'] = LABELS[row['route']]
    args.output.write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n')


if __name__ == '__main__':
    main()
