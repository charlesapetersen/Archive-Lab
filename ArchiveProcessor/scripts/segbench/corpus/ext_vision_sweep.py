"""Native Apple Vision OCR sweep across locally-verified extension strata (W52.bench-lang-script-expand).

Usage:
  python3 ops/autonomous/heavy-run.py run -- python3 ArchiveProcessor/scripts/segbench/corpus/ext_vision_sweep.py run
  /Users/cp1/Library/Caches/ArchiveSuiteRehearsal/torch-env/bin/python ArchiveProcessor/scripts/segbench/corpus/ext_vision_sweep.py report

Runs VNRecognizeTextRequest (revision 3, .accurate, usesLanguageCorrection = true) with:
  1. automaticallyDetectsLanguage = true across the retained draws
  2. explicit recognitionLanguages = [lang] on the retained languages supported by macOS 27.2.1 Vision
     as a diagnostic comparison (reported in the measurement card and JSON metadata).

Batch mode (W52.bench-expand-local) covers every frozen stratum with no Vision score:
  python3 ops/autonomous/heavy-run.py run -- python3 ArchiveProcessor/scripts/segbench/corpus/ext_vision_sweep.py run --name NAME
  python3 ArchiveProcessor/scripts/segbench/corpus/ext_vision_sweep.py report --name NAME
It resumes past finished pages, writes bench-corpus/ext-NAME.json and .md, and pairs PaddleOCR only where every
cached receipt matches the frozen image and reproduces its published mean.

All image and truth SHA-256 digests are verified against manifest-ext-v1.jsonl before inference and scoring.
Per-page TSV replies remain in the private ArchiveSuiteRehearsal cache under extension-v1/routes/.
"""
from __future__ import annotations

import argparse
import collections
import datetime
import hashlib
import json
import os
import platform
import random
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import common as C               # noqa: E402
import ext_colab_batch as B      # noqa: E402
import extension_manifest as E   # noqa: E402

RESULTS = HERE.parents[2] / 'segbench-results' / 'bench-corpus'
RUN = C.CACHE / 'extension-v1' / 'routes'
OUT_JSON = RESULTS / 'ext-wave1-apple-vision-20261214.json'
REPORT_MD = 'bench-corpus/ext-wave1-apple-vision-20261214.md'

TARGET_STRATA = ['E3', 'N11']
NAMED_LANGS = {'E3': 'en-US'}
VERTICAL_STRATA = set()


def _find_image(stratum_dir: Path, stem: str) -> Path:
    for ext in ('.jpg', '.png', '.jpeg', '.tif', '.tiff'):
        cand = stratum_dir / f'{stem}{ext}'
        if cand.exists():
            return cand
    raise FileNotFoundError(f'Missing image for {stratum_dir.name}/{stem}')


def load_verified_pages(strata: list[str] | None = None) -> dict[str, list[tuple[dict, Path, Path]]]:
    want = strata or TARGET_STRATA
    want_set = set(want)
    manifest_rows = [r for r in E.read(RESULTS / E.NAME, C.read_jsonl(RESULTS / 'manifest.jsonl')) if r['stratum'] in want_set]
    by_stratum: dict[str, list[tuple[dict, Path, Path]]] = {s: [] for s in want}
    kept = E.kept_root()
    for r in manifest_rows:
        s = r['stratum']
        stem = f"{r['source']}__{r['page_id'].replace('/', '_')}"
        img = _find_image(kept / s, stem)
        txt = kept / s / f'{stem}.txt'
        if not txt.exists():
            raise FileNotFoundError(f'Missing truth for {s}/{stem}')
        img_sha = hashlib.sha256(img.read_bytes()).hexdigest()
        txt_sha = hashlib.sha256(txt.read_bytes()).hexdigest()
        if img_sha != r['image_sha256']:
            raise ValueError(f'Image SHA-256 mismatch on {s}/{stem}')
        if txt_sha != r['truth_sha256']:
            raise ValueError(f'Truth SHA-256 mismatch on {s}/{stem}')
        by_stratum[s].append((r, img, txt))
    for s in want:
        if len(by_stratum[s]) != 40:
            raise ValueError(f'Expected 40 pages for {s}, found {len(by_stratum[s])}')
    return by_stratum


def run():
    by_stratum = load_verified_pages()
    total_pages = sum(len(v) for v in by_stratum.values())
    print(f'Verified {total_pages} images and {total_pages} truths across {len(by_stratum)} strata (0 mismatches).')

    binary = Path('/tmp/segbench-ocr-auto-boxes')
    subprocess.run(['swiftc', '-O', str(HERE.parent / 'ocr_auto_boxes.swift'), '-o', str(binary)], check=True)

    timing_path = RUN / 'vision-auto' / 'ext-wave1-timing.json'
    timing_path.parent.mkdir(parents=True, exist_ok=True)
    timing = json.loads(timing_path.read_text()) if timing_path.exists() else {'auto': {}, 'named': {}}

    try:
        # 1. Automatic language detection across all 19 strata
        for s in TARGET_STRATA:
            out_dir = RUN / 'vision-auto' / s
            out_dir.mkdir(parents=True, exist_ok=True)
            jobs = out_dir / '_jobs.tsv'
            lines = []
            for _, img, _ in by_stratum[s]:
                lines.append(f'{img}\t{out_dir / (img.stem + ".tsv")}\n')
            jobs.write_text(''.join(lines))
            t0 = time.monotonic()
            subprocess.run([str(binary), str(jobs), 'auto'], check=True)
            dt = time.monotonic() - t0
            timing['auto'][s] = {'total_s': round(dt, 2), 'pages': len(by_stratum[s]),
                                 'mean_s': round(dt / len(by_stratum[s]), 3)}
            timing_path.write_text(json.dumps(timing, indent=2) + '\n')
            print(f'[auto] {s}: {len(by_stratum[s])} pages in {dt:.2f}s ({dt/len(by_stratum[s]):.3f}s/page)')

        # 2. Explicit named-language diagnostic pass on Vision-supported strata
        for s, lang in NAMED_LANGS.items():
            out_dir = RUN / 'vision-named' / s
            out_dir.mkdir(parents=True, exist_ok=True)
            jobs = out_dir / '_jobs.tsv'
            lines = []
            for _, img, _ in by_stratum[s]:
                lines.append(f'{img}\t{out_dir / (img.stem + ".tsv")}\n')
            jobs.write_text(''.join(lines))
            t0 = time.monotonic()
            subprocess.run([str(binary), str(jobs), lang], check=True)
            dt = time.monotonic() - t0
            timing['named'][s] = {'lang': lang, 'total_s': round(dt, 2), 'pages': len(by_stratum[s]),
                                  'mean_s': round(dt / len(by_stratum[s]), 3)}
            timing_path.write_text(json.dumps(timing, indent=2) + '\n')
            print(f'[named:{lang}] {s}: {len(by_stratum[s])} pages in {dt:.2f}s ({dt/len(by_stratum[s]):.3f}s/page)')
    finally:
        if binary.exists():
            binary.unlink()


def reading_horizontal(path: Path) -> str:
    lines = []
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        parts = line.split('\t', 4)
        if len(parts) == 5:
            s = parts[4].strip()
            if s:
                lines.append(s)
    return '\n'.join(lines)


def reading_vertical(path: Path) -> str:
    """Observations in vertical reading order: right column first, each top to bottom."""
    obs = []
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        x, y, w, h, text = line.split('\t', 4)
        obs.append((float(x) + float(w) / 2, float(y) + float(h), float(w), text))
    if not obs:
        return ''
    width = sorted(o[2] for o in obs)[len(obs) // 2] / 2
    obs.sort(key=lambda o: -o[0])
    columns = []
    for o in obs:
        if columns and abs(columns[-1][0][0] - o[0]) <= width:
            columns[-1].append(o)
        else:
            columns.append([o])
    return '\n'.join(''.join(o[3] for o in sorted(c, key=lambda o: -o[1])) for c in columns)


def bootstrap_ci(values: list[float], seed: int = 52, iters: int = 10000) -> list[float]:
    rng = random.Random(seed)
    n = len(values)
    means = sorted(sum(values[rng.randrange(n)] for _ in range(n)) / n for _ in range(iters))
    return [means[int(0.025 * iters)], means[int(0.975 * iters)]]


def _score_stratum(S, s: str, entries: list[tuple[dict, Path, Path]], tsv_dir: Path) -> tuple[dict, list[dict]]:
    reader_fn = reading_vertical if s in VERTICAL_STRATA else reading_horizontal
    scored = []
    truth_chars = sum(
        r['truth_chars'] if 'truth_chars' in r
        else r['char_count'] if 'char_count' in r
        else r['chars'] if 'chars' in r
        else len(txt.read_text(encoding='utf-8').strip())
        for r, _, txt in entries
    )
    for r, img, txt in entries:
        tsv = tsv_dir / f'{img.stem}.tsv'
        if not tsv.exists():
            raise FileNotFoundError(f'Missing Vision output {tsv}')
        text = reader_fn(tsv)
        joined = ''.join(text.split())
        sc = S.score(txt.read_text(), text, 'extension-v1')
        scored.append({
            'page': r['page_id'],
            'ok': bool(joined),
            'chars': len(joined),
            **sc,
        })
    agg = S.aggregate(scored)
    nes_ci = bootstrap_ci([p['nes'] for p in scored], seed=52)
    wf1_ci = bootstrap_ci([p['word_f1'] for p in scored], seed=52)
    summary = {
        'stratum': s,
        'reader': 'Apple Vision',
        'setting': 'Automatic language (macOS 27.2.1)',
        'pages': agg['n'],
        'with_text': agg['ok'],
        'nes': agg['nes'],
        'word_f1': agg['word_f1'],
        'chars_read': sum(p['chars'] for p in scored),
        'truth_chars': truth_chars,
        'terms_found': 0,
        'terms': 0,
        'nes_ci95': nes_ci,
        'word_f1_ci95': wf1_ci,
    }
    clean_pages = [{k: p[k] for k in ('page', 'ok', 'chars', 'nes', 'word_f1')} for p in scored]
    return summary, clean_pages


def report(out_path: Path | None = None):
    import ocr_panel_score as S   # noqa: E402
    by_stratum = load_verified_pages()
    timing_path = RUN / 'vision-auto' / 'ext-wave1-timing.json'
    timing = json.loads(timing_path.read_text()) if timing_path.exists() else {}
    timing = {key: {s: value for s, value in times.items() if s in TARGET_STRATA}
              for key, times in timing.items()}

    rows = []
    pages_out = {}
    for s in TARGET_STRATA:
        summary, scored = _score_stratum(S, s, by_stratum[s], RUN / 'vision-auto' / s)
        rows.append(summary)
        pages_out[s] = scored

    named_cmp = {}
    for s, lang in NAMED_LANGS.items():
        summary, _ = _score_stratum(S, s, by_stratum[s], RUN / 'vision-named' / s)
        named_cmp[s] = {
            'lang': lang,
            'with_text': summary['with_text'],
            'nes': summary['nes'],
            'word_f1': summary['word_f1'],
            'chars_read': summary['chars_read'],
            'nes_ci95': summary['nes_ci95'],
            'word_f1_ci95': summary['word_f1_ci95'],
        }

    out = {
        'report': REPORT_MD,
        'runtime': f'Apple Vision VNRecognizeTextRequest rev 3 (.accurate, language correction on), macOS {platform.mac_ver()[0]} (26B131)',
        'rows': rows,
        'named_comparison': named_cmp,
        'timing': timing,
        'pages': pages_out,
    }
    target = out_path or OUT_JSON
    target.write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n')
    print(f'Wrote {target} ({len(rows)} strata, {sum(r["pages"] for r in rows)} pages)')
    for r in rows:
        s = r['stratum']
        nc = named_cmp.get(s)
        nc_str = f' | named({nc["lang"]}): NES {100*nc["nes"]:.2f}%, WF1 {100*nc["word_f1"]:.2f}%' if nc else ''
        print(f'  {s:4s}: text {r["with_text"]:2d}/{r["pages"]} | NES {100*r["nes"]:6.2f}% '
              f'({100*r["nes_ci95"][0]:.2f}-{100*r["nes_ci95"][1]:.2f}%) | '
              f'WF1 {100*r["word_f1"]:6.2f}% | chars {r["chars_read"]}/{r["truth_chars"]}{nc_str}')


# Strata whose conventions read vertical columns right to left.
VERTICAL = {'E18', 'N65', 'L103'}


def work_dir(name: str) -> Path:
    return C.CACHE / f'W52.bench-expand-local-{name}_NoBackup'


def result_rows():
    for path in sorted(RESULTS.glob('ext-*.json')):
        data = json.loads(path.read_text())
        for row in (data.get('rows') or []) if isinstance(data, dict) else []:
            if row.get('stratum'):
                yield path, data, row


def manifest_by_stratum() -> dict[str, list[dict]]:
    out = collections.defaultdict(list)
    for r in E.read(RESULTS / E.NAME, C.read_jsonl(RESULTS / 'manifest.jsonl')):
        out[r['stratum']].append(r)
    return out


def missing_strata() -> list[str]:
    active = manifest_by_stratum()
    digests = {sid: E.gt.draw_digest(rows) for sid, rows in active.items()}
    done = set()
    for _, receipt, row in result_rows():
        sid = row['stratum']
        if (sid not in active or 'vision' not in row.get('reader', '').lower()
                or row.get('eligibility') == 'recall-diagnostic' or row['pages'] != len(active[sid])):
            continue
        # Legacy scores can lack a fingerprint. When present, it must identify the current draw.
        if receipt.get('input_draw_sha256', {}).get(sid, digests[sid]) == digests[sid]:
            done.add(sid)
    return [sid for sid in active if sid not in done]


def locate_all(rows: list[dict]) -> list[tuple[dict, Path, Path]]:
    by_stem = collections.defaultdict(list)
    for top in B.default_search():
        for dirpath, dirnames, filenames in os.walk(top, followlinks=True):
            dirnames[:] = [d for d in dirnames if d not in B.SKIP_DIRS and not d.startswith('.')]
            for name in filenames:
                path = Path(dirpath) / name
                by_stem[os.path.splitext(name)[0]].append(path)
                if name.endswith('.gt.txt'):
                    by_stem[name[:-len('.gt.txt')]].append(path)
    out, lost = [], []
    for r in rows:
        image, text = B.find(r, by_stem.get(B.slug(r), []) + by_stem.get(r['page_id'], []))
        if image is None or text is None:
            lost.append(f"{r['stratum']} {B.slug(r)}")
        else:
            out.append((r, image, text))
    if lost:
        print(f'{len(lost)} pages without a hash-verified image and reference, e.g. {lost[:5]}')
    return out


def run_slice(name: str, strata: list[str] | None):
    work = work_dir(name)
    work.mkdir(parents=True, exist_ok=True)
    plan_path = work / 'plan.json'
    plan = json.loads(plan_path.read_text()) if plan_path.exists() else {'strata': strata or missing_strata()}
    by_stratum = manifest_by_stratum()
    located = collections.defaultdict(list)
    for entry in locate_all([r for s in plan['strata'] for r in by_stratum[s]]):
        located[entry[0]['stratum']].append(entry)
    # A draw is scored whole or not at all.
    plan['inputs'] = {s: [[str(i), str(t)] for _, i, t in located[s]]
                      for s in plan['strata'] if len(located[s]) == len(by_stratum[s])}
    plan['skipped'] = [s for s in plan['strata'] if s not in plan['inputs']]
    plan.setdefault('timing', {})
    plan_path.write_text(json.dumps(plan, indent=1) + '\n')
    print(f"{len(plan['inputs'])} strata ready, skipped: {plan['skipped']}")

    binary = work / 'segbench-ocr-auto-boxes'
    subprocess.run(['swiftc', '-O', str(HERE.parent / 'ocr_auto_boxes.swift'), '-o', str(binary)], check=True)
    for s, pairs in plan['inputs'].items():
        out = work / 'replies' / s
        out.mkdir(parents=True, exist_ok=True)
        todo = [(i, out / (Path(i).stem + '.tsv')) for i, _ in pairs]
        todo = [(i, t) for i, t in todo if not t.exists()]
        if not todo:
            continue
        jobs = out / '_jobs.tsv'
        jobs.write_text(''.join(f'{i}\t{t}\n' for i, t in todo))
        start = time.monotonic()
        with (work / f'inference-{s}.log').open('a') as log:
            try:   # Vision can hang on a page; finished pages are kept and a rerun resumes.
                code = subprocess.run([str(binary), str(jobs), 'auto'], stdout=log, stderr=log,
                                      timeout=max(300, 10 * len(todo))).returncode
            except subprocess.TimeoutExpired:
                code = 'timeout'
        prior = plan['timing'].get(s, {'pages': 0, 'wall_seconds': 0})
        plan['timing'][s] = {'pages': prior['pages'] + len(todo),
                             'wall_seconds': round(prior['wall_seconds'] + time.monotonic() - start, 2)}
        plan_path.write_text(json.dumps(plan, indent=1) + '\n')
        print(f'{s}: {len(todo)} pages, exit {code}, {plan["timing"][s]["wall_seconds"]}s', flush=True)


def paddle_pairs(S, sid: str, entries) -> tuple[str, dict] | None:
    """(result file, page_id -> scores) for the newest PaddleOCR run that can be re-scored exactly."""
    artifacts = Path(os.environ.get('AGENT_STATE', Path.home() / '.local/state/archive-autonomous')) / 'artifacts'
    found = [(p, d, r) for p, d, r in result_rows()
             if r['stratum'] == sid and 'paddle' in r.get('reader', '').lower() and d.get('pack_name')]
    for path, data, row in sorted(found, key=lambda f: f[0].name.split('-')[-1], reverse=True):
        cand = data.get('candidate')
        base = artifacts / data['pack_name'] / 'ext' / str(cand) / 'results' / 'ocr' / str(cand)
        scores = {}
        for r, _, truth in entries:
            receipt_path = base / f'{B.slug(r)}.json'
            if not receipt_path.exists():
                break
            receipt = json.loads(receipt_path.read_text())
            if receipt.get('sha256') != r['image_sha256']:
                break
            scores[r['page_id']] = S.score(truth.read_text(), receipt.get('raw') or '', 'extension-v1')
        if len(scores) == len(entries) and all(
                abs(sum(x[m] for x in scores.values()) / len(scores) - row[m]) < 1e-9 for m in ('nes', 'word_f1')):
            return path.name, scores
    return None


def report_slice(name: str):
    import ocr_panel_score as S   # noqa: E402
    work = work_dir(name)
    plan = json.loads((work / 'plan.json').read_text())
    by_stratum = manifest_by_stratum()
    review = json.loads((HERE / 'gt_review.json').read_text())['strata']
    rows, pages_out, paired, digests, tiers = [], {}, {}, {}, {}
    for sid, pairs in plan['inputs'].items():
        manifest = by_stratum.get(sid)
        if not manifest:
            continue
        E.gt.verify_draws(manifest)
        entries = [(r, Path(i), Path(t)) for r, (i, t) in zip(manifest, pairs, strict=True)]
        for r, image, truth in entries:
            if hashlib.sha256(image.read_bytes()).hexdigest() != r['image_sha256']:
                raise ValueError(f'Image changed: {sid} {B.slug(r)}')
            if hashlib.sha256(truth.read_bytes()).hexdigest() != r['truth_sha256']:
                raise ValueError(f'Truth changed: {sid} {B.slug(r)}')
        VERTICAL_STRATA.update(VERTICAL)
        row, pages = _score_stratum(S, sid, entries, work / 'replies' / sid)
        row['setting'] = f'Automatic language (macOS {platform.mac_ver()[0]})'
        rows.append(row)
        pages_out[sid] = pages
        digests[sid] = E.gt.draw_digest(manifest)
        tiers[sid] = {'external-human-verified': 1, 'external-human-unreviewed': 2}.get(
            review.get(sid, {}).get('gt_origin'))
        match = paddle_pairs(S, sid, entries)
        if match:
            source, scores = match
            paired[sid] = {'comparison': source}
            for metric in ('nes', 'word_f1'):
                diffs = [p[metric] - scores[p['page']][metric] for p in pages]
                paired[sid][metric] = {'paddle': sum(x[metric] for x in scores.values()) / len(scores),
                                       'delta': sum(diffs) / len(diffs), 'ci95': bootstrap_ci(diffs)}

    build = subprocess.check_output(['sw_vers', '-buildVersion'], text=True).strip()
    out = {
        'report': f'bench-corpus/ext-{name}.md',
        'runtime': f'Apple Vision VNRecognizeTextRequest, system default revision, macOS {platform.mac_ver()[0]} ({build})',
        'settings': {'recognition': 'accurate', 'language': 'automatic', 'language_correction': True,
                     'input': 'whole frozen page',
                     'text_order': f'observation order; right-to-left columns for {sorted(VERTICAL)}'},
        'input_draw_sha256': digests,
        'runner_sha256': hashlib.sha256((HERE.parent / 'ocr_auto_boxes.swift').read_bytes()).hexdigest(),
        'timing': plan['timing'], 'gt_tier': tiers, 'skipped_strata': plan['skipped'],
        'real_spend_usd': 0, 'colab_units': 0,
        'bootstrap': {'unit': 'page', 'iterations': 10000, 'seed': 52},
        'paired_vision_minus_paddle': paired, 'rows': rows,
    }
    (RESULTS / f'ext-{name}.json').write_text(json.dumps(out, indent=1) + '\n')
    (work / 'page-scores.json').write_text(json.dumps(pages_out, indent=1) + '\n')
    (RESULTS / f'ext-{name}.md').write_text(card(out))
    print(f'{len(rows)} strata, {sum(r["pages"] for r in rows)} pages, {len(paired)} paired')


def verdict(pair: dict) -> str:
    low, high = pair['nes']['ci95']
    return 'Vision' if low > 0 else 'PaddleOCR' if high < 0 else 'inconclusive'


def card(out: dict) -> str:
    rows, paired = out['rows'], out['paired_vision_minus_paddle']
    pages = sum(r['pages'] for r in rows)
    tally = collections.Counter(verdict(p) for p in paired.values())
    pct = lambda x: f'{100 * x:.2f}%'
    lines = [
        f'# Apple Vision on {len(rows)} frozen extension strata', '',
        f'{datetime.date.today():%B %-d, %Y} · {pages:,} frozen pages · macOS {platform.mac_ver()[0]} · $0', '',
        f'Apple Vision returned text on {sum(r["with_text"] for r in rows):,} of {pages:,} pages. {len(paired)} strata could be paired page by page with cached PaddleOCR-VL-1.6: '
        f'on character similarity PaddleOCR led on {tally["PaddleOCR"]}, Vision led on {tally["Vision"]} and '
        f'{tally["inconclusive"]} were inconclusive because the 95% paired interval included zero. '
        'Establishing equivalence would require a prespecified tolerance and an interval entirely within it. '
        'Strata differ in language, script and size, so no pooled average is given.', '',
        '| Stratum | Tier | Pages (with text) | Vision character similarity | Vision exact-word F1 | '
        'PaddleOCR character similarity | Vision minus PaddleOCR, points (95%) |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: |',
    ]
    for r in rows:
        sid = r['stratum']
        p = paired.get(sid)
        other = pct(p['nes']['paddle']) if p else 'not paired'
        delta = (f'{100 * p["nes"]["delta"]:+.2f} ({100 * p["nes"]["ci95"][0]:+.2f} to '
                 f'{100 * p["nes"]["ci95"][1]:+.2f})') if p else ''
        note = ' (recall diagnostic)' if r.get('eligibility') else ''
        lines.append(f'| {sid}{note} | {out["gt_tier"][sid]} | {r["pages"]} ({r["with_text"]}) | {pct(r["nes"])} | '
                     f'{pct(r["word_f1"])} | {other} | {delta} |')
    name = Path(out['report']).stem
    sweep = any(r['stratum'] == 'N7' for r in rows)  # the N7 stall and page check belong to that run only
    lines += [
        '', f'[Aggregate scores, settings and comparator files]({name}.json). '
        '[Runner](../../scripts/segbench/corpus/ext_vision_sweep.py).', '',
        '## Measurement card', '',
        '- **Truth.** Pinned external human references, Tier 1 or Tier 2 as listed (`gt_review.json`). No model '
        'authored or corrected them. Each score records the fingerprint of its reviewed draw.',
        '- **Selection.** Every frozen extension stratum that had no Apple Vision result, whole draws only. '
        f'Skipped for missing hash-verified inputs: {", ".join(out["skipped_strata"]) or "none"}. '
        'Images and references matched their registered SHA-256.',
        '- **Comparison.** Accurate whole-page recognition, language correction, automatic language detection. '
        'PaddleOCR used its recorded Colab T4 runs on the same image bytes, scored by the same extension scorer; '
        'a pair is shown only where the cached receipts reproduce the published mean.',
        '- **Noise.** Vision ran once. Intervals resample paired pages 10,000 times (seed 52) within a stratum; '
        'they are not corrected for the number of strata compared.',
        '- **Speed.** Not measured. The run shared the Mac with other work' + (' and stalled at least once' if sweep else '')
        + '; the per-stratum wall times in the JSON are not reader speed.',
        '- **Scope.** Whole-page text only. A low score can reflect reading order or transcription convention '
        'as well as character recognition. '
        + ('On vertical East Asian print, a near-zero score can be a layout failure: one N7 page was checked, '
           'correct input, and Vision returned scattered fragments. ' if sweep else '')
        + 'No layout or per-language breakdown within a stratum.', '',
    ]
    return '\n'.join(lines)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', choices=['run', 'report'])
    ap.add_argument('--out', type=Path, default=None)
    ap.add_argument('--name', help='batch mode: result name under bench-corpus/ext-NAME')
    ap.add_argument('--strata', help='comma-separated; default: every stratum without a Vision score')
    args = ap.parse_args()
    if args.name and args.command == 'run':
        run_slice(args.name, args.strata.split(',') if args.strata else None)
    elif args.name:
        report_slice(args.name)
    elif args.command == 'run':
        run()
    else:
        report(args.out)
