#!/usr/bin/env python3
"""Build a `vllm-ocr-ext` Colab batch pack over frozen extension strata (W52.bench-lang-script-expand batch mode).

  ext_colab_batch.py scan [--strata L17,N14,...] [--search DIR ...]   which strata have every page hash-verified on disk
  ext_colab_batch.py plan [--gpu L4|T4-hm|T4-std] [--limit N] [--json] [--no-queue]
                          rank next highest-value Colab (stratum, reader, gpu, rank) jobs by local/specialist coverage
  ext_colab_batch.py autoqueue [--apply] [--max-packs 2] [--max-age-h 12] [--json]
                          queue the next standard-reader reads that run on Colab (PaddleOCR; OvisOCR3 and LightOnOCR
                          are left for the Sherlock bundle). Dry run without --apply
  ext_colab_batch.py build NAME --strata L17,N14,... --candidates CANDS.json [--pilot STRATUM:RANK ...]
                          [--search DIR ...] [--work DIR]

Selects every frozen row of the named strata from `manifest-ext-v1.jsonl`, finds each page's image and reference in
the bench cache by name and checks both against the manifest's SHA-256 (a page whose hashes do not match is not
packed, and the build fails). Writes `<work>/source/` (images, `ext_manifest.jsonl`, `pilot3.jsonl`,
`candidates.json`, `pack-type.json`) plus `<work>/manifest-ext-v1.jsonl` (the selected frozen lines, byte for byte)
and `<work>/batch.json`, then stages the pack with `colab/colab_pack.py pack`. References stay on the Mac; Colab
receives scans and the runner only.
"""
from __future__ import annotations

import argparse
import collections
import contextlib
import datetime
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import extension_manifest

REPO = HERE.parents[3]
MANIFEST = REPO / 'ArchiveProcessor/segbench-results/bench-corpus/manifest-ext-v1.jsonl'
COLAB_JOB_BIN = Path.home() / 'Claude/Agent Manager/bin/colab-job'
CACHE = Path.home() / 'Library/Caches/ArchiveSuiteRehearsal'
COLAB_STAGING_ROOT = Path.home() / 'Library/Application Support/Archive Suite/ArchiveSuite-Colab'
IMAGE_SUFFIXES = {'.jpg', '.jpeg', '.png', '.tif', '.tiff', '.webp'}
SKIP_DIRS = {'results', 'routes', 'tmp', 'packs', '__pycache__', 'replies', 'scoring-python'}

# Consolidation defaults: keep batches inside Colab's ~25-45 min sweet spot (below the ~50-60 min disconnect cliff)
CONSOLIDATE_MIN_PACKS = 2
CONSOLIDATE_SMALL_BELOW_PAGES = 160
CONSOLIDATE_MAX_PAGES = 220
CONSOLIDATE_MAX_MB = 450.0
CONSOLIDATE_ITEM = 'W52.bench-lang-script-expand'
CONSOLIDATE_ALLOWED_PACK_TYPES = frozenset({
    'vllm-ocr-ext',
    'surya-ocr-ext',
    'peft-vlm-ocr-ext',
    'honkoku-ocr-ext',
    'calamari-ocr-ext',
})

# Priority-3 sub-priority ranks (lower starts first in Agent Manager colab-job --priority 3 --rank N)
RANK_ZERO_LOCAL = 100
RANK_SPECIALIST = 200
RANK_ONE_LOCAL = 300
RANK_TWO_LOCAL = 400
RANK_CHALLENGER = 500

CORE_COLAB_READERS = (
    ('paddle-vl16', 'T4-std'),
    ('ovisocr3', 'T4-hm'),
    ('lightonocr3-4b', 'L4'),
)

# Verified single-key Colab GPU specialists by ISO-15924 script code (from script-specialist-catalog.md)
# Invalid/compound/Mac-CPU keys (e.g. Hebr, Armn, Cyrl tesseract/ppocrv6 pairs) are intentionally excluded.
SCRIPT_SPECIALISTS: dict[str, tuple[str, str]] = {
    'Arab': ('qari-ocr-v03-2b', 'T4-hm'),
    'Aran': ('urdu-nastaliq-qwen3vl-2b', 'L4'),
    'Beng': ('indic-ocr-09b', 'T4-std'),
    'Deva': ('indic-ocr-09b', 'T4-std'),
    'Taml': ('indic-ocr-09b', 'T4-std'),
    'Mlym': ('indic-ocr-09b', 'T4-std'),
    'Telu': ('indic-ocr-09b', 'T4-std'),
    'Knda': ('indic-ocr-09b', 'T4-std'),
    'Orya': ('indic-ocr-09b', 'T4-std'),
    'Guru': ('indic-ocr-09b', 'T4-std'),
    'Gujr': ('indic-ocr-09b', 'T4-std'),
    'Ethi': ('surya-fidel-hhd-ethiopic', 'L4'),
    'Tibt': ('bdrc-tibetan-ocr', 'L4'),
    'Sinh': ('sinhala-pali-lightonocr-1b', 'L4'),
    'Jpan': ('honkoku-ocr', 'L4'),
    'Hang': ('bandit-ocr', 'L4'),
    'Kore': ('bandit-ocr', 'L4'),
    'Copt': ('coptic-all-calamari', 'T4-std'),
}

# Specialists whose prompt/training is restricted to specific languages.
# `urdu-nastaliq-qwen3vl-2b` (`b6-spec-urdu-nastaliq.candidates.json`) uses an Urdu-specific prompt
# ("Read all the Urdu text in this image exactly as written."), so do not offer it for Persian Aran strata (e.g. N246).
SPECIALIST_LANGUAGES: dict[str, frozenset[str]] = {
    'urdu-nastaliq-qwen3vl-2b': frozenset({'Urdu'}),
}

# Verified T4-compatible specialists that normally target L4 (for opt-in `colab-job submit --fallback-gpu`).
# Excludes `bandit-ocr` (explicit `dtype: bfloat16`), `bdrc-tibetan-ocr` (unverified on T4),
# and `urdu-nastaliq-qwen3vl-2b` (OOM'd on 15.6 GiB T4 VRAM in b205c/154456; `--high-mem` only adds CPU RAM).
SPECIALIST_FALLBACK_GPU: dict[str, str] = {
    'surya-fidel-hhd-ethiopic': 'T4:high-mem',
    'sinhala-pali-lightonocr-1b': 'T4:high-mem',
    'honkoku-ocr': 'T4:high-mem',
}


def _default_fallback_gpu(reader: str, gpu: str) -> str | None:
    """Default secondary Colab GPU slot (owner, 2026-12-22): T4 benchmark jobs spill to idle L4."""
    if reader in SPECIALIST_FALLBACK_GPU:
        return SPECIALIST_FALLBACK_GPU[reader]
    if gpu in ('T4-std', 'T4-hm'):
        return 'L4'
    return None

# Short/pack candidate keys that refer to a canonical SCRIPT_SPECIALISTS key.
SPECIALIST_KEY_ALIASES: dict[str, str] = {
    'urdu-nastaliq': 'urdu-nastaliq-qwen3vl-2b',
}

# Verified (stratum, specialist) pilot holds — do not re-offer unchanged in `plan`.
# Remove an entry only when switching models or changing runner/sampling parameters.
SPECIALIST_PILOT_HOLDS: dict[tuple[str, str], str] = {
    (
        'N38',
        'sinhala-pali-lightonocr-1b',
    ): 'b203b pilot 0/3 collapsed into "lock" loop (6144 tokens, 24576 chars); Sinhala-script Pali model vs. modern Sinhala legal acts',
    (
        'N266',
        'sinhala-pali-lightonocr-1b',
    ): '95dd8f (mc150-sinhala-pali-r200-20261224c) pilot 0/3 collapsed into "lock" loop (6144 tokens, 24576 chars, repetition_penalty=1.05) on Pali target domain; vLLM logs fix_mistral_regex=True warning',
    (
        'N40',
        'qari-ocr-v03-2b',
    ): 'mc23/mc23b pilot 0/3 looped Arabic HTML to 8192 tokens even at repetition_penalty=1.05 (images already 1800x2292..2328, prompt_tokens ~5316-5380)',
    (
        'N45',
        'qari-ocr-v03-2b',
    ): '840963 (n45-qari-max-side-2800-20261222) pilot 2/3 ok; p062 looped Arabic HTML to 8192 tokens (finish=length, status=cap) even at max_side=2800',
    (
        'N153',
        'qari-ocr-v03-2b',
    ): 'a6426c (n151-n161-qari-r200-20261223) pilot 2/3 ok; 3201_751169 hit 8192-token cap (11736 chars)',
    (
        'N151',
        'qari-ocr-v03-2b',
    ): '52e046 (mc138) pilot 2/3 ok; openiti-makhzan-sayf-al-muluk-loc-1790s 135_21332 hit the 8192-token cap (8209 chars)',
    (
        'N163',
        'qari-ocr-v03-2b',
    ): 'ba21ea (n163-n171-qari-r200-20261223) pilot 2/3 ok; liege-25806 ran to the 8192-token cap',
    (
        'N201',
        'qari-ocr-v03-2b',
    ): '7616fe (mc141-qari-r200-20261224) pilot 1/3 ok; fa-wikisource-nezamiyeh-manuscript-1865__nezam-0030 looped HTML to 8192-token cap (11400 chars)',
    (
        'N206',
        'qari-ocr-v03-2b',
    ): '7616fe (mc141-qari-r200-20261224) pilot 1/3 ok; fa-wikisource-ettelaat-newspaper-1926__ettelaat-13050527-1 looped HTML to 8192-token cap (13305 chars)',
    (
        'N298',
        'qari-ocr-v03-2b',
    ): '14fcdd (n298-qari-r200-20261225c) pilot 0/3 looped Arabic HTML to 8192-token cap on Malay Jawi cursive manuscript (leiden-or3346-syair-kampung-gelam-1847)',
    (
        'N229',
        'bandit-ocr',
    ): 'Sherlock 20261224b (57014920) pilot 0/3 answered (1 needed); all 3 pages (ko-aks-eongan__b0001-14,-20,-29) entered repetition loops inside dots JSON output hitting max_tokens=8192 (model_raw_len 8219-8309)',
    (
        'N375',
        'qari-ocr-v03-2b',
    ): 'd79692 (n375-qari-r200-20261225b, T4-hm) pilot 0/3 answered (1 needed); all 3 pages (ar-tuhfa-1869-tables__N375-p031,-p048,-p068) looped Arabic HTML to max_tokens=8192 (raw_len 10540-12743)',
}


# Holds documented in the L124, N162 and N195 benchmark slice records.
COLAB_SOURCE_HOLDS = {
    'L124': 'Nyingarn access conditions require local processing until cloud permission is established',
}
COLAB_EXPOSURE_HOLDS = {
    ('N162', 'qari-ocr-v03-2b'): 'Qari training exposure to the edition and Geniza text mirrors needs review',
    ('N195', 'qari-ocr-v03-2b'): 'Qari training inventory is not cleared for the ten PGP shelfmarks',
}


def _canonical_candidate_key(key: str) -> str:
    return SPECIALIST_KEY_ALIASES.get(key, key)

_CLOUD_KEYS = ('gpt-', 'gemini', 'claude', 'hydrogen', 'sol', 'sonnet', 'opus', '27b', '35b', '26b')
_CHALL_KEYS = ('chandra', 'olmocr', 'deepseek', 'xiaomi', 'dots.ocr', 'churro', 'qwen3.5-9b',
               'qwen3-vl-8b', 'glm-ocr', 'surya', 'unlimited-ocr', 'nemotron', 'infinity-parser')


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def slug(row: dict) -> str:
    return (row['source'] + '__' + row['page_id']).replace('/', '_')


def default_search() -> list[Path]:
    kept = extension_manifest.kept_root()
    dirs = [kept]
    legacy = CACHE / 'bench-corpus/extension-v1/kept'
    if legacy.resolve() != kept.resolve():
        print(f"[storage-audit] note: legacy fallback search dir added: {legacy}", file=sys.stderr)
        dirs.append(legacy)
    ext_kept = CACHE / 'extension-v1/kept'
    if ext_kept.is_dir() and ext_kept.resolve() != kept.resolve():
        dirs.append(ext_kept)
    cache_kept = CACHE / 'kept'
    if cache_kept.is_dir() and cache_kept.resolve() != kept.resolve():
        dirs.append(cache_kept)
    dirs += sorted(p for p in CACHE.glob('W52.bench-lang-script-expand-*') if p.is_dir())
    dirs += sorted(p for p in CACHE.glob('W52.bench-expand-acquire*') if p.is_dir())
    dirs += sorted(p for p in CACHE.glob('W52.bench-expand-depth*') if p.is_dir())
    dirs += sorted(p for p in CACHE.glob('W52.bench-expand-strata-*') if p.is_dir())
    return dirs


def index_names(dirs: list[Path], wanted: set[str]) -> dict[str, list[Path]]:
    """Every file whose name contains a wanted page id, keyed by that id (names only; hashing comes later)."""
    found: dict[str, list[Path]] = collections.defaultdict(list)
    for top in dirs:
        for dirpath, dirnames, filenames in os.walk(top, followlinks=True):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith('.')]
            for name in filenames:
                for key in wanted:
                    if key in name:
                        found[key].append(Path(dirpath) / name)
    return found


def find(row: dict, files: list[Path]) -> tuple[Path | None, Path | None]:
    image = text = None
    for path in files:
        suffix = path.suffix.lower()
        if image is None and suffix in IMAGE_SUFFIXES and sha(path) == row['image_sha256']:
            image = path
        elif text is None and suffix == '.txt' and sha(path) == row['truth_sha256']:
            text = path
        if image and text:
            break
    return image, text


def locate(row: dict, files: list[Path]) -> tuple[Path, Path]:
    image, text = find(row, files)
    if image is None or text is None:
        raise SystemExit(f"{row['stratum']} {slug(row)}: no hash-verified {'image' if image is None else 'reference'}"
                         f" among {len(files)} name match(es)")
    return image, text


def jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text(''.join(json.dumps(r, sort_keys=True, ensure_ascii=False) + '\n' for r in rows), encoding='utf-8')


def build(args: argparse.Namespace) -> int:
    strata = [s.strip() for s in args.strata.split(',') if s.strip()]
    for stratum in strata:
        if stratum in COLAB_SOURCE_HOLDS:
            raise SystemExit(f'{stratum}: {COLAB_SOURCE_HOLDS[stratum]}')
    work = Path(args.work or CACHE / f'W52.bench-lang-script-expand-{args.name}')
    if (work / MANIFEST.name).resolve() == MANIFEST.resolve():
        raise SystemExit(f'--work cannot resolve to the canonical manifest directory ({MANIFEST.parent})')
    source = work / 'source'
    if source.exists():
        raise SystemExit(f'{source} exists; choose a new batch name')
    lines = [(line, json.loads(line)) for line in MANIFEST.read_bytes().splitlines(keepends=True) if line.strip()]
    selected = [(line, row) for s in strata for line, row in lines if row['stratum'] == s]
    missing = [s for s in strata if not any(row['stratum'] == s for _, row in selected)]
    if missing:
        raise SystemExit(f'not in the frozen manifest: {missing}')
    rows = [row for _, row in selected]
    if len({slug(r) for r in rows}) != len(rows):
        raise SystemExit('duplicate page slugs in the selection')
    for r in rows:
        if not (r['licence'] and r['contamination'] and r['convention']) or r['publish_image'] is not False:
            raise SystemExit(f"{slug(r)}: frozen row lacks licence/contamination/convention or allows publication")

    candidate_bytes = Path(args.candidates).read_bytes()
    cands = json.loads(candidate_bytes)
    if not isinstance(cands, list) or not cands:
        raise SystemExit('candidates must be a non-empty list')
    pack_type = getattr(args, 'pack_type', 'vllm-ocr-ext') or 'vllm-ocr-ext'
    adapter_pack_types = {
        'calamari': 'calamari-ocr-ext',
        'honkoku': 'honkoku-ocr-ext',
        'surya': 'surya-ocr-ext',
        'peft-vlm': 'peft-vlm-ocr-ext',
        'transformers': 'peft-vlm-ocr-ext',
    }
    for candidate in cands:
        adapter = candidate.get('adapter')
        required_pack_type = adapter_pack_types.get(adapter)
        if required_pack_type and pack_type != required_pack_type:
            raise SystemExit(f"{candidate['key']}: adapter {adapter} needs --pack-type {required_pack_type}")
    for stratum in strata:
        for candidate in cands:
            key = _canonical_candidate_key(candidate['key'])
            hold = COLAB_EXPOSURE_HOLDS.get((stratum, key))
            if hold:
                raise SystemExit(f'{stratum} / {key}: {hold}')

    dirs = default_search() + [Path(d) for d in args.search] if args.search else default_search()
    names = index_names(dirs, {r['page_id'] for r in rows} | {slug(r) for r in rows})
    (source / 'images').mkdir(parents=True)
    remote = []
    for r in rows:
        files = list(dict.fromkeys(names.get(slug(r), []) + names.get(r['page_id'], [])))
        image, _ = locate(r, files)
        rel = Path('images') / (slug(r) + image.suffix.lower())
        shutil.copyfile(image, source / rel)
        remote.append({'id': slug(r), 'image': rel.as_posix(), 'sha256': r['image_sha256'], 'stratum': r['stratum']})

    pilot = []
    by_id = {x['id']: x for x in remote}
    for spec in args.pilot or []:
        stratum, rank = spec.split(':')
        ordered = sorted((r['truth_chars'], slug(r)) for r in rows if r['stratum'] == stratum)
        pilot.append(by_id[ordered[int(rank)][1]])
    if len(pilot) != 3 or len({p['id'] for p in pilot}) != 3:
        raise SystemExit('give exactly three distinct --pilot STRATUM:RANK pages')

    (source / 'candidates.json').write_bytes(candidate_bytes)
    (source / 'pack-type.json').write_text(json.dumps({'pack_type': pack_type}) + '\n', encoding='utf-8')
    ext_runners = {
        'surya-ocr-ext': 'surya_ocr_ext_run.py',
        'peft-vlm-ocr-ext': 'peft_vlm_ocr_ext_run.py',
        'honkoku-ocr-ext': 'honkoku_ocr_ext_run.py',
        'calamari-ocr-ext': 'calamari_ocr_ext_run.py',
    }
    if pack_type in ext_runners:
        rname = ext_runners[pack_type]
        shutil.copyfile(HERE.parent / 'colab' / rname, source / rname)
    jsonl(source / 'ext_manifest.jsonl', remote)
    jsonl(source / 'pilot3.jsonl', pilot)
    (work / MANIFEST.name).write_bytes(b''.join(line for line, _ in selected))
    counts = collections.Counter(r['stratum'] for r in rows)
    image_bytes = sum((source / x['image']).stat().st_size for x in remote)
    batch = {'name': args.name, 'strata': dict(counts), 'pages': len(rows), 'image_bytes': image_bytes,
             'candidates': [c['key'] for c in cands], 'candidates_sha256': sha(source / 'candidates.json'),
             'manifest_sha256': sha(work / MANIFEST.name), 'pilot': [p['id'] for p in pilot]}
    (work / 'batch.json').write_text(json.dumps(batch, indent=2) + '\n', encoding='utf-8')
    pack_cmd = [sys.executable, str(HERE.parent / 'colab/colab_pack.py'), 'pack', str(source), '--name', args.name]
    dest = getattr(args, 'dest', None)
    if dest:
        pack_cmd.extend(['--dest', str(dest)])
    subprocess.check_call(pack_cmd)
    print(json.dumps(batch, indent=2))
    return 0


def scan(args: argparse.Namespace) -> int:
    rows = [json.loads(line) for line in MANIFEST.read_bytes().splitlines() if line.strip()]
    if args.strata:
        keep = {s.strip() for s in args.strata.split(',')}
        rows = [r for r in rows if r['stratum'] in keep]
    dirs = default_search() + [Path(d) for d in args.search] if args.search else default_search()
    names = index_names(dirs, {r['page_id'] for r in rows} | {slug(r) for r in rows})
    tally: dict[str, list[int]] = collections.defaultdict(lambda: [0, 0])
    for r in rows:
        files = list(dict.fromkeys(names.get(slug(r), []) + names.get(r['page_id'], [])))
        image, text = find(r, files)
        tally[r['stratum']][0] += 1
        tally[r['stratum']][1] += bool(image and text)
    for stratum, (total, ok) in sorted(tally.items()):
        print(f"{stratum}\t{ok}/{total}\t{'ready' if ok == total else 'needs reconstruction'}")
    return 0


def _canonical_core_key(reader_name: str) -> str | None:
    """Return the Colab Core-3 key only for cloud-GPU Core-3 reads (excludes Apple Vision and Mac MLX Paddle)."""
    rl = reader_name.lower()
    if 'apple vision' in rl:
        return None
    if 'lightonocr' in rl:
        return 'lightonocr3-4b'
    if 'ovisocr' in rl:
        return 'ovisocr3'
    if ('paddleocr-vl' in rl or 'paddle-vl16' in rl) and 'mlx' not in rl and '(mac' not in rl:
        return 'paddle-vl16'
    return None


def _classify_reader(reader_name: str) -> tuple[str, str]:
    """Return (bucket, key) where bucket is cloud|core|challenger|specialist."""
    rl = reader_name.lower()
    if any(k in rl for k in _CLOUD_KEYS):
        return ('cloud', rl)
    core = _canonical_core_key(reader_name)
    if core is not None:
        return ('core', core)
    if 'apple vision' in rl:
        return ('challenger', 'apple-vision')
    if ('paddleocr-vl' in rl or 'paddle-vl16' in rl) and ('mlx' in rl or '(mac' in rl):
        return ('challenger', 'paddle-vl16-mlx')
    if 'surya' in rl and ('fidel' in rl or 'ethiopic' in rl or 'hhd' in rl):
        return ('specialist', 'surya-fidel-hhd-ethiopic')
    if any(k in rl for k in _CHALL_KEYS):
        return ('challenger', rl)
    return ('specialist', rl)


def _load_inflight_pairs(cache_dir: Path = CACHE, colab_bin: Path = COLAB_JOB_BIN) -> set[tuple[str, str]]:
    """Return {(stratum, model_key)} currently running or queued in the Colab lane."""
    pairs: set[tuple[str, str]] = set()
    if not colab_bin.exists():
        return pairs
    try:
        out = subprocess.check_output([str(colab_bin), 'status', '--json'], text=True, timeout=10)
        doc = json.loads(out)
    except Exception:
        return pairs
    for bucket in ('running', 'queued'):
        for job in doc.get(bucket, []):
            argv = job.get('argv') or []
            run_name = argv[argv.index('run') + 1] if 'run' in argv and argv.index('run') + 1 < len(argv) else ''
            if run_name:
                bj = cache_dir / f'W52.bench-lang-script-expand-{run_name}' / 'batch.json'
                if bj.exists():
                    try:
                        bd = json.loads(bj.read_text(encoding='utf-8'))
                    except (OSError, ValueError):
                        pass
                    else:
                        if isinstance(bd, dict):
                            strata, candidates = bd.get('strata'), bd.get('candidates')
                            if (
                                isinstance(strata, dict) and strata
                                and isinstance(candidates, list) and candidates
                                and all(isinstance(c, str) and c for c in candidates)
                            ):
                                pairs.update((s, _canonical_candidate_key(c)) for s in strata for c in candidates)
                                continue
                            stratum, candidate = bd.get('stratum'), bd.get('candidate')
                            if isinstance(stratum, str) and stratum and isinstance(candidate, str) and candidate:
                                pairs.add((stratum, _canonical_candidate_key(candidate)))
                                continue
            # Fallback: infer from run_name + note
            text = f"{run_name} {job.get('note', '')}"
            strata_found = set(re.findall(r'\b([ELN]\d+[a-z]?)\b', text.upper()))
            model_key = None
            tl = text.lower()
            if '-lo-' in tl or 'lighton' in tl:
                model_key = 'lightonocr3-4b'
            elif '-ov-' in tl or '-ovl-' in tl or 'ovis' in tl:
                model_key = 'ovisocr3'
            elif 'paddle' in tl:
                model_key = 'paddle-vl16'
            else:
                for _, (spec_key, _) in SCRIPT_SPECIALISTS.items():
                    stem = spec_key.split('-')[0]
                    if spec_key in tl or (len(stem) >= 4 and re.search(rf'\b{re.escape(stem)}\b', tl)):
                        model_key = spec_key
                        break
            if model_key:
                for s in strata_found:
                    pairs.add((s, model_key))
    return pairs


def _is_specialist_excluded(spec_reader: str, contamination: str) -> bool:
    """Return True if a stratum's contamination note excludes the specialist model."""
    cl = (contamination or '').lower()
    if not cl or 'exclude' not in cl:
        return False
    # Only scan clauses starting from "exclude" to avoid false positives on neutral mentions.
    excl = cl[cl.index('exclude'):]
    key = spec_reader.lower()
    if key in excl:
        return True
    # Match family prefix like "bdrc/tibetan-ocr" for "bdrc-tibetan-ocr"
    tokens = [t for t in re.split(r'[-_/]+', key) if len(t) >= 4 and t not in ('qwen3vl', 'lightonocr', 'calamari')]
    if len(tokens) >= 2 and all(t in excl for t in tokens[:2]):
        return True
    return False


COVERAGE_PLAN = REPO / 'ArchiveOCRBench' / 'data' / 'bench_coverage_plan.json'
TIER_PRIORITY = {'1.a': 0, '1.b': 1, '2': 2, '3': 3}


def _load_tier_map(path: Path = COVERAGE_PLAN) -> dict[str, str]:
    """Map stratum ID -> coverage tier ('1.a', '1.b', '2', '3') from bench_coverage_plan.json."""
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        assignments = data.get('stratum_assignments', {})
        return {st: str(info.get('tier', '3')) for st, info in assignments.items() if isinstance(info, dict)}
    except (OSError, ValueError):
        return {}


def compute_plan(
    manifest_rows: list[dict],
    scores: list[dict],
    inflight: set[tuple[str, str]],
    *,
    ready_strata: set[str] | None = None,
    tier_map: dict[str, str] | None = None,
    readers: tuple[tuple[str, str], ...] | None = None,
) -> tuple[dict[str, int], list[dict]]:
    """Compute coverage summary and prioritized next Colab jobs (rank 100..400).

    `readers` limits which core readers may be offered (a stratum's read count still covers all three).
    Within each rank tier, prioritize Tier 1.a -> 1.b -> 2 -> 3 from bench_coverage_plan.json.
    """
    tiers = _load_tier_map() if tier_map is None else tier_map
    strata_meta: dict[str, dict] = {}
    for r in manifest_rows:
        s = r['stratum']
        if s not in strata_meta:
            strata_meta[s] = {
                'stratum': s,
                'pages': 0,
                'language': r.get('language', ''),
                'script': r.get('script', ''),
                'kind': r.get('kind', ''),
                'contamination': r.get('contamination', ''),
            }
        strata_meta[s]['pages'] += 1

    cov: dict[str, dict] = {
        s: {'core': set(), 'all_local': set(), 'specialist': set(), 'best_local_nes': None}
        for s in strata_meta
    }
    for row in scores:
        s = row.get('stratum')
        if s not in cov:
            continue
        bucket, key = _classify_reader(row.get('reader', ''))
        if bucket == 'cloud':
            continue
        cov[s]['all_local'].add(key)
        if bucket == 'core':
            cov[s]['core'].add(key)
        elif bucket == 'specialist':
            cov[s]['specialist'].add(key)
        nes = row.get('nes')
        if isinstance(nes, (int, float)):
            prev = cov[s]['best_local_nes']
            if prev is None or nes > prev:
                cov[s]['best_local_nes'] = nes

    summary = {
        'active_strata': len(strata_meta),
        'zero_local': sum(1 for s in cov if len(cov[s]['all_local']) == 0),
        'one_local': sum(1 for s in cov if len(cov[s]['all_local']) == 1),
        'two_local': sum(1 for s in cov if len(cov[s]['all_local']) == 2),
        'three_plus_local': sum(1 for s in cov if len(cov[s]['all_local']) >= 3),
        'core_zero': sum(1 for s in cov if len(cov[s]['core']) == 0),
        'core_one': sum(1 for s in cov if len(cov[s]['core']) == 1),
        'core_two': sum(1 for s in cov if len(cov[s]['core']) == 2),
        'core_three': sum(1 for s in cov if len(cov[s]['core']) >= 3),
        'with_specialist': sum(1 for s in cov if cov[s]['specialist']),
    }

    items: list[dict] = []
    pilot_holds_active: list[str] = []
    exposure_holds_active: list[str] = []
    core_keys = {k for k, _ in CORE_COLAB_READERS}
    offered = readers or CORE_COLAB_READERS
    # Rotate GPU slots across 0-, 1-, and 2-core strata so L4, T4-hm, and T4-std drain in parallel.
    zero_idx = 0
    one_idx = 0
    two_idx = 0
    for s in sorted(strata_meta):
        if s in COLAB_SOURCE_HOLDS:
            continue
        meta = strata_meta[s]
        n_local = len(cov[s]['all_local'])
        scored_core = cov[s]['core'] & core_keys
        inflight_core = {c for st, c in inflight if st == s and c in core_keys}
        effective_core = len(scored_core | inflight_core)
        is_ready = True if ready_strata is None else (s in ready_strata)

        # Rank 100: 0 Colab Core-3 reads -> schedule 1st core generalist
        if effective_core == 0:
            reader, gpu = offered[zero_idx % len(offered)]
            zero_idx += 1
            items.append({
                'rank': RANK_ZERO_LOCAL,
                'tier': '0-local (1st read)',
                'stratum': s,
                'pages': meta['pages'],
                'language': meta['language'],
                'script': meta['script'],
                'reader': reader,
                'gpu': gpu,
                'fallback_gpu': _default_fallback_gpu(reader, gpu),
                'local_reads': n_local,
                'core_reads': len(scored_core),
                'inflight': len(inflight_core),
                'ready': is_ready,
            })

        # Rank 200: matching script specialist when none scored yet and not excluded by contamination/language scope
        spec = SCRIPT_SPECIALISTS.get(meta['script'])
        if spec and not cov[s]['specialist']:
            spec_reader, spec_gpu = spec
            allowed_langs = SPECIALIST_LANGUAGES.get(spec_reader)
            if allowed_langs is not None and meta['language'] not in allowed_langs:
                pass
            elif (s, spec_reader) in SPECIALIST_PILOT_HOLDS:
                pilot_holds_active.append(f'{s}:{spec_reader}')
            elif (s, spec_reader) in COLAB_EXPOSURE_HOLDS:
                exposure_holds_active.append(f'{s}:{spec_reader}')
            elif (s, spec_reader) not in inflight and not _is_specialist_excluded(spec_reader, meta['contamination']):
                items.append({
                    'rank': RANK_SPECIALIST,
                    'tier': 'specialist',
                    'stratum': s,
                    'pages': meta['pages'],
                    'language': meta['language'],
                    'script': meta['script'],
                    'reader': spec_reader,
                    'gpu': spec_gpu,
                    'fallback_gpu': _default_fallback_gpu(spec_reader, spec_gpu),
                    'local_reads': n_local,
                    'core_reads': len(scored_core),
                    'inflight': len(inflight_core),
                    'best_local_nes': cov[s]['best_local_nes'],
                    'ready': is_ready,
                })

        # Rank 300: 1 Colab Core-3 read -> schedule 2nd core generalist (rotated across missing GPUs)
        if effective_core == 1:
            missing = [(k, g) for k, g in offered if k not in scored_core and k not in inflight_core]
            if missing:
                reader, gpu = missing[one_idx % len(missing)]
                one_idx += 1
                items.append({
                    'rank': RANK_ONE_LOCAL,
                    'tier': '1-local (2nd read)',
                    'stratum': s,
                    'pages': meta['pages'],
                    'language': meta['language'],
                    'script': meta['script'],
                    'reader': reader,
                    'gpu': gpu,
                    'fallback_gpu': _default_fallback_gpu(reader, gpu),
                    'local_reads': n_local,
                    'core_reads': len(scored_core),
                    'inflight': len(inflight_core),
                    'ready': is_ready,
                })

        # Rank 400: 2 Colab Core-3 reads -> schedule 3rd core generalist (rotated across missing GPUs)
        if effective_core == 2:
            missing = [(k, g) for k, g in offered if k not in scored_core and k not in inflight_core]
            if missing:
                reader, gpu = missing[two_idx % len(missing)]
                two_idx += 1
                items.append({
                    'rank': RANK_TWO_LOCAL,
                    'tier': '2-local (3rd read)',
                    'stratum': s,
                    'pages': meta['pages'],
                    'language': meta['language'],
                    'script': meta['script'],
                    'reader': reader,
                    'gpu': gpu,
                    'fallback_gpu': _default_fallback_gpu(reader, gpu),
                    'local_reads': n_local,
                    'core_reads': len(scored_core),
                    'inflight': len(inflight_core),
                    'ready': is_ready,
                })

    # Demote un-reconstructed cache strata behind ready strata; within each rank tier,
    # prioritize Tier 1.a -> 1.b -> 2 -> 3, then lowest NES.
    def sort_key(it: dict) -> tuple:
        nes = it.get('best_local_nes')
        nes_sort = -1.0 if nes is None else float(nes)
        not_ready = 0 if it.get('ready', True) else 1
        tier_sort = TIER_PRIORITY.get(tiers.get(it['stratum'], '3'), 4)
        return (not_ready, it['rank'], tier_sort, nes_sort, it['stratum'])

    items.sort(key=sort_key)
    summary['pilot_holds'] = len(pilot_holds_active)
    summary['pilot_hold_pairs'] = pilot_holds_active
    summary['source_hold_strata'] = sorted(COLAB_SOURCE_HOLDS.keys() & strata_meta.keys())
    summary['exposure_hold_pairs'] = exposure_holds_active
    return summary, items


def group_planned_batches(
    items: list[dict],
    *,
    max_pages: int = CONSOLIDATE_MAX_PAGES,
) -> list[dict]:
    """Group ready planned items with the same (rank, gpu, reader, fallback_gpu) into ~160-220p batches."""
    batches: list[dict] = []
    open_bins: dict[tuple, list[dict]] = {}
    for it in items:
        if not it.get('ready', True):
            continue
        key = (it['rank'], it['gpu'], it['reader'], it.get('fallback_gpu'))
        pages = int(it.get('pages') or 0)
        cur = open_bins.get(key)
        if cur is not None and (cur['pages'] + pages > max_pages):
            cur = None
        if cur is None:
            cur = {
                'rank': it['rank'],
                'tier': it['tier'],
                'gpu': it['gpu'],
                'fallback_gpu': it.get('fallback_gpu'),
                'reader': it['reader'],
                'pages': 0,
                'strata': [],
            }
            batches.append(cur)
            open_bins[key] = cur
        cur['strata'].append(it['stratum'])
        cur['pages'] += pages
    return batches


def _normalize_gpu_slot(argv: list[str]) -> tuple[str, list[str]]:
    """Extract normalized `(slot, gpu_flags)` from a `colab_cli_run.py run ...` argv (last-flag-wins)."""
    gpu = 'L4'  # colab_cli_run.py defaults --gpu to L4 when omitted
    high_mem: bool | None = None
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == '--gpu' and i + 1 < len(argv):
            gpu = argv[i + 1].upper()
            i += 2
            continue
        if a.startswith('--gpu='):
            gpu = a.split('=', 1)[1].upper()
        elif a == '--no-high-mem':
            high_mem = False
        elif a == '--high-mem':
            high_mem = True
        i += 1
    if gpu in ('L4', 'G4'):
        return gpu, ['--gpu', gpu]
    if high_mem is False:
        return f'{gpu}:standard', ['--gpu', gpu, '--no-high-mem']
    return f'{gpu}:high-mem', ['--gpu', gpu, '--high-mem'] if high_mem is True else ['--gpu', gpu]


def _parse_colab_run_argv(argv: list[str]) -> dict | None:
    """Parse a standard `colab_cli_run.py run <pack> ...` argv; return None if custom/incompatible."""
    if not isinstance(argv, list) or 'run' not in argv:
        return None
    run_idx = argv.index('run')
    if run_idx == 0 or run_idx + 1 >= len(argv):
        return None
    script = str(argv[run_idx - 1])
    if not script.endswith('colab_cli_run.py'):
        return None
    pack_name = argv[run_idx + 1]
    if not pack_name or pack_name.startswith('-'):
        return None
    disallowed = {'--session', '--reuse-session', '--keep-session', '--no-upload', '--no-download', '--env', '--dest', '--artifact'}
    slot, gpu_flags = _normalize_gpu_slot(argv)
    runner_max_wall_s = 0
    value_opts: dict[str, str] = {}
    bool_opts: set[str] = set()
    i = run_idx + 2
    while i < len(argv):
        a = argv[i]
        opt = a.split('=', 1)[0]
        if opt in disallowed:
            return None
        if a == '--gpu' and i + 1 < len(argv):
            i += 2
            continue
        if a.startswith('--gpu=') or a in ('--high-mem', '--no-high-mem'):
            i += 1
            continue
        if a == '--max-wall-s' and i + 1 < len(argv):
            try:
                runner_max_wall_s = int(argv[i + 1])
            except ValueError:
                return None
            i += 2
            continue
        if a.startswith('--max-wall-s='):
            try:
                runner_max_wall_s = int(a.split('=', 1)[1])
            except ValueError:
                return None
            i += 1
            continue
        if a in ('--snapshot-interval-s', '--tag', '--drive-root') and i + 1 < len(argv):
            value_opts[a] = argv[i + 1]  # last-flag-wins matches argparse
            i += 2
            continue
        if a.startswith(('--snapshot-interval-s=', '--tag=', '--drive-root=')):
            k, v = a.split('=', 1)
            value_opts[k] = v
            i += 1
            continue
        if a in ('--upload-results', '--no-release', '--include-resume'):
            bool_opts.add(a)
            i += 1
            continue
        return None
    extra_flags = tuple(sorted((k, v) for k, v in value_opts.items()) + [(k, None) for k in sorted(bool_opts)])
    return {
        'prefix': list(argv[: run_idx + 1]),
        'pack_name': pack_name,
        'slot': slot,
        'gpu_flags': gpu_flags,
        'runner_max_wall_s': runner_max_wall_s,
        'extra_flags': extra_flags,
    }


def _reader_slug(candidates: list[dict]) -> str:
    if len(candidates) == 1:
        key = str(candidates[0].get('key') or '').lower()
        if 'lighton' in key:
            return 'lo'
        if 'ovis' in key:
            return 'ov'
        if 'paddle' in key:
            return 'paddle'
        slug_str = re.sub(r'[^a-z0-9]+', '-', key).strip('-')
        return slug_str[:16] or 'ext'
    return f'm{len(candidates)}'


def _next_mc_number(packs_root: Path, cache_root: Path) -> int:
    highest = 0
    pat = re.compile(r'^mc(\d+)(?:[^0-9]|$)')
    for root in (packs_root, cache_root):
        if not root.is_dir():
            continue
        for entry in root.iterdir():
            name = entry.name
            if name.startswith('W52.bench-lang-script-expand-'):
                name = name[len('W52.bench-lang-script-expand-'):]
            m = pat.match(name)
            if m:
                highest = max(highest, int(m.group(1)))
    return highest + 1


def _pick_consolidated_pilots(strata: list[str], manifest_rows: list[dict]) -> list[str]:
    """Choose 3 distinct STRATUM:RANK pilot specs spread across the merged strata."""
    counts = collections.Counter(r['stratum'] for r in manifest_rows if r['stratum'] in set(strata))
    ordered_strata = [s for s in strata if counts.get(s, 0) > 0]
    if not ordered_strata:
        raise ValueError('no manifest rows for consolidated strata')
    picks: list[str] = []
    used: set[tuple[str, int]] = set()
    # First pass: median page of up to 3 distinct strata
    for s in ordered_strata:
        if len(picks) == 3:
            break
        n = counts[s]
        rank = n // 2
        if (s, rank) not in used:
            used.add((s, rank))
            picks.append(f'{s}:{rank}')
    # Fill remaining slots if < 3 strata
    for frac in (0.25, 0.75, 0.1, 0.9, 0.0):
        if len(picks) == 3:
            break
        for s in ordered_strata:
            if len(picks) == 3:
                break
            n = counts[s]
            rank = min(n - 1, max(0, int(n * frac)))
            if (s, rank) not in used:
                used.add((s, rank))
                picks.append(f'{s}:{rank}')
    if len(picks) != 3:
        for s in ordered_strata:
            for rank in range(counts[s]):
                if len(picks) == 3:
                    break
                if (s, rank) not in used:
                    used.add((s, rank))
                    picks.append(f'{s}:{rank}')
    if len(picks) != 3:
        raise ValueError(f'cannot select 3 distinct pilot pages from strata {ordered_strata}')
    return picks


def _has_local_results(results_dir: Path) -> bool:
    if not results_dir.is_dir():
        return False
    for _, _, files in os.walk(results_dir):
        if any(not f.startswith('.') for f in files):
            return True
    return False


def plan_consolidations(
    queued_jobs: list[dict],
    manifest_rows: list[dict],
    *,
    packs_root: Path = COLAB_STAGING_ROOT / 'packs',
    results_root: Path = COLAB_STAGING_ROOT / 'results',
    item: str = CONSOLIDATE_ITEM,
    min_packs: int = CONSOLIDATE_MIN_PACKS,
    small_below_pages: int = CONSOLIDATE_SMALL_BELOW_PAGES,
    max_pages: int = CONSOLIDATE_MAX_PAGES,
    max_mb: float = CONSOLIDATE_MAX_MB,
) -> list[dict]:
    """Identify compatible groups of small queued Colab packs that can be safely merged."""
    manifest_by_stratum: dict[str, set[tuple[str, str]]] = collections.defaultdict(set)
    for r in manifest_rows:
        manifest_by_stratum[r['stratum']].add((slug(r), str(r.get('image_sha256') or '')))
    grouped: dict[tuple, list[dict]] = collections.defaultdict(list)
    ordered_jobs = sorted(
        queued_jobs,
        key=lambda j: (int(j.get('priority', 2)), int(j.get('rank', 500)), float(j.get('submitted', 0) or 0)),
    )
    for job in ordered_jobs:
        if job.get('item') != item:
            continue
        parsed = _parse_colab_run_argv(job.get('argv') or [])
        if parsed is None:
            continue
        pack_name = parsed['pack_name']
        pdir = packs_root / pack_name
        cpath = pdir / 'candidates.json'
        ptpath = pdir / 'pack-type.json'
        mpath = pdir / 'ext_manifest.jsonl'
        if not (pdir.is_dir() and cpath.is_file() and ptpath.is_file() and mpath.is_file()):
            continue
        if _has_local_results(results_root / pack_name):
            continue
        try:
            cands = json.loads(cpath.read_text(encoding='utf-8'))
            pt_doc = json.loads(ptpath.read_text(encoding='utf-8'))
            mrows = [json.loads(ln) for ln in mpath.read_text(encoding='utf-8').splitlines() if ln.strip()]
        except (OSError, ValueError):
            continue
        # Require plain pack-type.json with no extra metadata (e.g. extra_pip) that build() would drop.
        if not isinstance(pt_doc, dict) or set(pt_doc.keys()) != {'pack_type'}:
            continue
        pack_type = pt_doc.get('pack_type')
        if pack_type not in CONSOLIDATE_ALLOWED_PACK_TYPES or not isinstance(cands, list) or not cands or not mrows:
            continue
        pack_identities: dict[str, set[tuple[str, str]]] = collections.defaultdict(set)
        strata_list: list[str] = []
        valid_rows = True
        for r in mrows:
            if not isinstance(r, dict) or not r.get('stratum') or not r.get('id') or not r.get('sha256'):
                valid_rows = False
                break
            st = str(r['stratum'])
            if st not in pack_identities:
                strata_list.append(st)
            pack_identities[st].add((str(r['id']), str(r['sha256'])))
        if not valid_rows or not strata_list:
            continue
        if any(manifest_by_stratum.get(s) != pack_identities[s] for s in strata_list):
            continue
        if sum(len(v) for v in pack_identities.values()) != len(mrows):
            continue
        pages = len(mrows)
        if pages >= small_below_pages:
            continue
        img_dir = pdir / 'images'
        size_bytes = sum(
            (Path(dp) / f).stat().st_size
            for dp, _, fs in os.walk(img_dir if img_dir.is_dir() else pdir)
            for f in fs
        )
        size_mb = size_bytes / (1024 * 1024)
        if size_mb > max_mb:
            continue
        cands_canon = json.dumps(cands, sort_keys=True, ensure_ascii=False).encode('utf-8')
        cands_sha = hashlib.sha256(cands_canon).hexdigest()
        # Local results are already rejected above, so a stale --upload-results flag is a no-op
        # and should neither block consolidation nor be carried into the fresh consolidated pack.
        # Likewise, consolidated jobs under the Colab lane always run with --no-release (without
        # calling plan-edit.sh release, which caused false rc=1 on fb46a4), so normalize it out
        # of the grouping key and append it unconditionally in consolidate().
        extra_flags = tuple(
            flag for flag in parsed['extra_flags']
            if flag not in {('--upload-results', None), ('--no-release', None)}
        )
        key = (
            int(job.get('priority', 2)),
            int(job.get('rank', 500)),
            parsed['slot'],
            job.get('fallback_gpu') or None,
            pack_type,
            cands_sha,
            extra_flags,
            job.get('project') or 'Archive Suite',
            job.get('cwd') or str(REPO),
        )
        grouped[key].append({
            'id': job['id'],
            'pack_name': pack_name,
            'pages': pages,
            'size_mb': size_mb,
            'strata': strata_list,
            'identities': {
                s: sorted(pack_identities[s]) for s in strata_list
            },
            'candidates': cands,
            'candidates_path': str(cpath),
            'parsed': parsed,
            'job_max_wall_s': int(job.get('max_wall_s') or 21600),
            'runner_max_wall_s': parsed['runner_max_wall_s'],
        })

    plans: list[dict] = []
    for key, entries in grouped.items():
        if len(entries) < min_packs:
            continue
        priority_v, rank_v, slot, fallback_gpu, pack_type, cands_sha, extra_flags, project, cwd = key
        bins: list[dict] = []
        for ent in entries:
            placed = False
            ent_strata = set(ent['strata'])
            for b in bins:
                if (
                    b['pages'] + ent['pages'] <= max_pages
                    and b['size_mb'] + ent['size_mb'] <= max_mb
                    and not (ent_strata & b['strata_set'])
                ):
                    b['jobs'].append(ent)
                    b['pages'] += ent['pages']
                    b['size_mb'] += ent['size_mb']
                    b['strata'].extend(ent['strata'])
                    b['strata_set'].update(ent_strata)
                    placed = True
                    break
            if not placed:
                bins.append({
                    'jobs': [ent],
                    'pages': ent['pages'],
                    'size_mb': ent['size_mb'],
                    'strata': list(ent['strata']),
                    'strata_set': set(ent_strata),
                })
        for b in bins:
            if len(b['jobs']) < min_packs:
                continue
            first = b['jobs'][0]
            expected_identities: dict[str, list[tuple[str, str]]] = {}
            for j in b['jobs']:
                expected_identities.update(j['identities'])
            plans.append({
                'project': project,
                'item': item,
                'cwd': cwd,
                'priority': priority_v,
                'rank': rank_v,
                'slot': slot,
                'fallback_gpu': fallback_gpu,
                'pack_type': pack_type,
                'candidates': first['candidates'],
                'candidates_path': first['candidates_path'],
                'candidates_sha256': cands_sha,
                'expected_identities': expected_identities,
                'reader_slug': _reader_slug(first['candidates']),
                'reader_keys': [str(c.get('key') or c.get('model') or '') for c in first['candidates']],
                'strata': b['strata'],
                'pages': b['pages'],
                'size_mb': round(b['size_mb'], 1),
                'source_ids': [j['id'] for j in b['jobs']],
                'source_packs': [j['pack_name'] for j in b['jobs']],
                'prefix': first['parsed']['prefix'],
                'gpu_flags': first['parsed']['gpu_flags'],
                'extra_flags': extra_flags,
                'job_max_wall_s': max(21600, max(j['job_max_wall_s'] for j in b['jobs'])),
                'runner_max_wall_s': max(7200, max(j['runner_max_wall_s'] for j in b['jobs'])),
            })
    return plans


def consolidate(args: argparse.Namespace) -> int:
    colab_bin = Path(os.environ.get('COLAB_JOB_BIN') or COLAB_JOB_BIN)
    if not colab_bin.exists():
        print(f'colab-job not found at {colab_bin}; nothing to consolidate')
        return 0
    staging_root = Path(os.environ.get('ARCHIVE_COLAB_STAGING_ROOT') or COLAB_STAGING_ROOT)
    packs_root = staging_root / 'packs'
    results_root = staging_root / 'results'
    status_doc = json.loads(subprocess.check_output([str(colab_bin), 'status', '--json'], text=True, timeout=15))
    queued_jobs = status_doc.get('queued') or []
    manifest_rows = [json.loads(line) for line in MANIFEST.read_bytes().splitlines() if line.strip()]
    plans = plan_consolidations(
        queued_jobs,
        manifest_rows,
        packs_root=packs_root,
        results_root=results_root,
        item=args.item,
        min_packs=args.min_packs,
        small_below_pages=args.small_below_pages,
        max_pages=args.max_pages,
        max_mb=args.max_mb,
    )
    if not plans:
        if args.json:
            print(json.dumps({'plans': [], 'applied': []}, indent=2))
        else:
            print('No small queued Colab packs eligible for consolidation.')
        return 0

    applied: list[dict] = []
    if args.apply:
        max_batches = int(getattr(args, 'max_batches', 0) or 0)
        to_apply = plans[:max_batches] if max_batches > 0 else plans
        today = datetime.date.today().strftime('%Y%m%d')
        next_num = _next_mc_number(packs_root, CACHE)
        for pl in to_apply:
            pack_name = f"mc{next_num}-{pl['reader_slug']}-r{pl['rank']}-{today}"
            while (packs_root / pack_name).exists() or (CACHE / f"W52.bench-lang-script-expand-{pack_name}").exists():
                next_num += 1
                pack_name = f"mc{next_num}-{pl['reader_slug']}-r{pl['rank']}-{today}"
            next_num += 1
            try:
                pilots = _pick_consolidated_pilots(pl['strata'], manifest_rows)
                # Write the already-verified candidates snapshot to a private temp file so build() cannot drift.
                with tempfile.NamedTemporaryFile('w', suffix='.candidates.json', delete=False, encoding='utf-8') as tf:
                    json.dump(pl['candidates'], tf, indent=2, ensure_ascii=False)
                    tf.write('\n')
                    tmp_cands_path = Path(tf.name)
                try:
                    build_args = argparse.Namespace(
                        name=pack_name,
                        strata=','.join(pl['strata']),
                        candidates=str(tmp_cands_path),
                        pack_type=pl['pack_type'],
                        pilot=pilots,
                        search=None,
                        work=None,
                        dest=str(staging_root) if staging_root != COLAB_STAGING_ROOT else None,
                    )
                    if args.json:
                        with contextlib.redirect_stdout(sys.stderr):
                            build(build_args)
                    else:
                        build(build_args)
                finally:
                    try:
                        tmp_cands_path.unlink()
                    except OSError:
                        pass
                # Verify built pack manifest matches the exact planned (id, sha256) page identities if staged on disk.
                built_manifest = packs_root / pack_name / 'ext_manifest.jsonl'
                if built_manifest.is_file():
                    built_ids: dict[str, set[tuple[str, str]]] = collections.defaultdict(set)
                    for ln in built_manifest.read_text(encoding='utf-8').splitlines():
                        if ln.strip():
                            row = json.loads(ln)
                            built_ids[str(row['stratum'])].add((str(row['id']), str(row['sha256'])))
                    expected = {s: set(map(tuple, v)) for s, v in pl['expected_identities'].items()}
                    if built_ids != expected:
                        raise ValueError('built pack page identities drifted from planned sources')
            except (SystemExit, subprocess.CalledProcessError, ValueError, OSError) as exc:
                print(f"Skipping consolidation {pack_name}: pack build failed ({exc})", file=sys.stderr)
                continue

            # Re-verify every source job is STILL queued AND has no newly arrived local results.
            live_status = json.loads(subprocess.check_output([str(colab_bin), 'status', '--json'], text=True, timeout=15))
            live_queued_ids = {j.get('id') for j in (live_status.get('queued') or [])}
            missing_ids = [sid for sid in pl['source_ids'] if sid not in live_queued_ids]
            if missing_ids:
                print(
                    f"Skipping submit for {pack_name}: source job(s) left queue mid-build ({missing_ids})",
                    file=sys.stderr,
                )
                continue
            if any(_has_local_results(results_root / sp) for sp in pl['source_packs']):
                print(
                    f"Skipping submit for {pack_name}: partial local results appeared mid-build",
                    file=sys.stderr,
                )
                continue

            reader_desc = '+'.join(pl['reader_keys'])
            strata_desc = ','.join(pl['strata'])
            note = (
                f"Auto-consolidated r{pl['rank']} ({len(pl['strata'])} strata, {pl['pages']}p, "
                f"{pl['size_mb']:.0f}M: {strata_desc}): {reader_desc} on {pl['slot']}"
            )
            run_argv = list(pl['prefix']) + [pack_name] + list(pl['gpu_flags'])
            if staging_root != COLAB_STAGING_ROOT:
                run_argv.extend(['--dest', str(staging_root)])
            for fk, fv in pl['extra_flags']:
                run_argv.append(fk)
                if fv is not None:
                    run_argv.append(fv)
            run_argv.extend(['--no-release', '--max-wall-s', str(pl['runner_max_wall_s'])])

            base_opts = [
                '--project', pl['project'],
                '--item', pl['item'],
                '--cwd', pl['cwd'],
                '--max-wall-s', str(pl['job_max_wall_s']),
                '--priority', str(pl['priority']),
                '--rank', str(pl['rank']),
                '--note', note,
            ]
            if pl.get('fallback_gpu'):
                base_opts.extend(['--fallback-gpu', str(pl['fallback_gpu'])])

            # Require atomic `colab-job replace` (under colab/tick.lock) so submit+cancel can never race or duplicate.
            replace_cmd = [str(colab_bin), 'replace', '--replaces', ','.join(pl['source_ids'])] + base_opts + ['--'] + run_argv
            rep = subprocess.run(replace_cmd, text=True, capture_output=True, timeout=30)
            if rep.returncode != 0:
                print(
                    f"Skipping consolidation {pack_name}: atomic colab-job replace failed ({(rep.stderr or rep.stdout).strip()})",
                    file=sys.stderr,
                )
                continue
            new_id = rep.stdout.strip()
            applied.append({
                'pack_name': pack_name,
                'new_id': new_id,
                'slot': pl['slot'],
                'rank': pl['rank'],
                'pages': pl['pages'],
                'strata': pl['strata'],
                'cancelled_ids': list(pl['source_ids']),
            })

    if args.json:
        out_plans = [
            {k: v for k, v in pl.items() if k not in ('candidates', 'expected_identities', 'prefix', 'gpu_flags', 'extra_flags')}
            for pl in plans
        ]
        print(json.dumps({'plans': out_plans, 'applied': applied}, indent=2))
        return 0

    for pl in plans:
        fb = f" (fallback {pl['fallback_gpu']})" if pl.get('fallback_gpu') else ''
        print(
            f"[p{pl['priority']} r{pl['rank']} {pl['slot']}{fb}] "
            f"{len(pl['source_ids'])} packs -> 1 pack ({pl['pages']}p, {pl['size_mb']:.1f} MB, "
            f"{'+'.join(pl['reader_keys'])}): {','.join(pl['strata'])}"
        )
    if args.apply:
        print(f"Applied {len(applied)} consolidation(s), replacing {sum(len(a['cancelled_ids']) for a in applied)} queued jobs.")
    else:
        print('Dry run only; pass --apply to build, submit, and replace queued jobs.')
    return 0


# --- autoqueue: standard-reader first reads without an agent session (2026-12-23) ---------------------------

AUTOQUEUE_STATE = Path.home() / '.local/state/archive-autonomous/colab-autoqueue'
AUTOQUEUE_READY_PAGES = 160     # the charter's smallest model-grouped batch (~160-320 pages)
AUTOQUEUE_MAX_STRATA = 8
AUTOQUEUE_MAX_AGE_H = 12.0      # a smaller remainder goes anyway after this long
# A staged pack with no score blocks its pairs this long: it may be on Sherlock (a bundle cancels the Colab job
# before any result exists) or between a session's build and its submit.
AUTOQUEUE_STAGED_DAYS = 7
# Owner, 2026-12-22 walkthrough: these readers stay off Colab so their packs accumulate for the Sherlock bundle.
AUTOQUEUE_SHERLOCK_READERS = frozenset({'ovisocr3', 'lightonocr3-4b'})
CORE_FAMILY_NAMES = {'paddle-vl16': 'paddleocr', 'ovisocr3': 'ovis', 'lightonocr3-4b': 'lighton'}
CORE_CANDIDATES = {
    'paddle-vl16': HERE / 'ext-batches/core-paddle-vl16.candidates.json',
    'ovisocr3': HERE / 'ext-batches/b1s-ov.candidates.json',
    'lightonocr3-4b': HERE / 'ext-batches/b1s-lo.candidates.json',
}
CORE_GPU_FLAGS = {'T4-std': ['--gpu', 'T4', '--no-high-mem'], 'T4-hm': ['--gpu', 'T4', '--high-mem'],
                  'L4': ['--gpu', 'L4']}


def _pack_pairs(pack: Path, result: Path | None = None) -> set[tuple[str, str]]:
    """(stratum, model key) pairs of a staged pack, or of a results folder (its own manifest and ext/<key>/)."""
    try:
        if result is None:
            keys = [c['key'] for c in json.loads((pack / 'candidates.json').read_text(encoding='utf-8'))]
            manifest = pack / 'ext_manifest.jsonl'
        else:
            keys = [d.name for d in (result / 'ext').iterdir() if d.is_dir()]
            manifest = result / 'ext/ext_manifest.jsonl'
            if not manifest.is_file():
                manifest = pack / 'ext_manifest.jsonl'
        strata = {json.loads(line)['stratum'] for line in manifest.read_text(encoding='utf-8').splitlines()
                  if line.strip()}
    except (OSError, ValueError, KeyError, TypeError):
        return set()
    return {(s, _canonical_candidate_key(k)) for s in strata for k in keys}


def _taken_pairs(status: dict, packs_root: Path, results_root: Path, submitted_log: Path,
                 now: float) -> set[tuple[str, str]]:
    """Pairs autoqueue must not queue: queued or running, with results, recently staged, or already auto-queued."""
    taken: set[tuple[str, str]] = set()
    for job in (status.get('running') or []) + (status.get('queued') or []):
        argv = job.get('argv') or []
        if 'run' in argv and argv.index('run') + 1 < len(argv):
            taken |= _pack_pairs(packs_root / argv[argv.index('run') + 1])
    if results_root.is_dir():
        for result in results_root.iterdir():
            taken |= _pack_pairs(packs_root / result.name, result)
    if packs_root.is_dir():
        for pack in packs_root.iterdir():
            if now - pack.stat().st_mtime < AUTOQUEUE_STAGED_DAYS * 86400:
                taken |= _pack_pairs(pack)
    if submitted_log.is_file():
        for line in submitted_log.read_text(encoding='utf-8').splitlines():
            if line.strip():
                rec = json.loads(line)
                taken.update((s, rec['reader']) for s in rec['strata'])
    return taken


def _core_hold(stratum: str, reader: str, contamination: str) -> str | None:
    """Every hold `plan` knows, applied to a standard reader."""
    if stratum in COLAB_SOURCE_HOLDS:
        return COLAB_SOURCE_HOLDS[stratum]
    hold = SPECIALIST_PILOT_HOLDS.get((stratum, reader)) or COLAB_EXPOSURE_HOLDS.get((stratum, reader))
    if hold:
        return hold
    excluded = contamination.lower().partition('exclu')[2]
    if _is_specialist_excluded(reader, contamination) or CORE_FAMILY_NAMES[reader] in excluded:
        return 'the frozen contamination note excludes this reader'
    return None


def _ready_bytes(strata: list[str], rows: list[dict]) -> dict[str, int]:
    """Image bytes of each stratum whose every page `build` will find hash-verified on disk."""
    chosen = [r for r in rows if r['stratum'] in set(strata)]
    names = index_names(default_search(), {r['page_id'] for r in chosen} | {slug(r) for r in chosen})
    sizes: dict[str, int] = collections.defaultdict(int)
    missing = set()
    for r in chosen:
        image, text = find(r, list(dict.fromkeys(names.get(slug(r), []) + names.get(r['page_id'], []))))
        if image is None or text is None:
            missing.add(r['stratum'])
        else:
            sizes[r['stratum']] += image.stat().st_size
    return {s: n for s, n in sizes.items() if s not in missing}


def plan_autoqueue(rows: list[dict], scores: list[dict], taken: set[tuple[str, str]], first_seen: dict[str, float],
                   now: float, *, max_packs: int = 2, max_age_h: float = AUTOQUEUE_MAX_AGE_H,
                   ready_bytes=_ready_bytes, tier_map: dict[str, str] | None = None) -> dict:
    """Choose up to max_packs single-reader packs from `plan`'s standard-reader reads."""
    contamination = {r['stratum']: str(r.get('contamination') or '') for r in rows}
    offered = tuple((k, g) for k, g in CORE_COLAB_READERS if k not in AUTOQUEUE_SHERLOCK_READERS)
    core = dict(offered)
    _, items = compute_plan(rows, scores, taken, tier_map=tier_map, readers=offered)
    held: dict[str, str] = {}
    wanted = []
    for it in items:
        if it['reader'] not in core or (it['stratum'], it['reader']) in taken:
            continue
        hold = _core_hold(it['stratum'], it['reader'], contamination[it['stratum']])
        if hold:
            held[f"{it['stratum']}:{it['reader']}"] = hold
        else:
            wanted.append(it)
    # Age is per stratum and rank: plan's reader rotation can change between runs.
    pending = {f"{it['stratum']}:{it['rank']}": first_seen.get(f"{it['stratum']}:{it['rank']}", now) for it in wanted}
    packs: list[dict] = []
    waiting: list[dict] = []
    not_ready: list[str] = []
    groups = group_planned_batches(wanted, max_pages=CONSOLIDATE_MAX_PAGES)
    for group in sorted(groups, key=lambda g: g['rank']):
        if len(packs) >= max_packs:
            break
        sizes = ready_bytes(group['strata'], rows)
        not_ready += [s for s in group['strata'] if s not in sizes]
        strata, pages, total, full = [], 0, 0, False
        for s in group['strata']:
            if s not in sizes:
                continue
            if strata and (len(strata) == AUTOQUEUE_MAX_STRATA
                           or total + sizes[s] > CONSOLIDATE_MAX_MB * 1024 * 1024):
                full = True
                break
            strata.append(s)
            total += sizes[s]
            pages += sum(r['stratum'] == s for r in rows)
        if not strata:
            continue
        # A later group with the same reader and rank means this one could take no more.
        full = full or len(strata) == AUTOQUEUE_MAX_STRATA or any(
            g is not group and (g['rank'], g['reader'], g['gpu']) == (group['rank'], group['reader'], group['gpu'])
            and groups.index(g) > groups.index(group) for g in groups)
        age_h = (now - min(pending[f"{s}:{group['rank']}"] for s in strata)) / 3600
        entry = {'reader': group['reader'], 'rank': group['rank'], 'gpu': group['gpu'],
                 'fallback_gpu': group['fallback_gpu'], 'strata': strata, 'pages': pages,
                 'mb': round(total / 1024 / 1024, 1), 'oldest_h': round(age_h, 1)}
        if full or pages >= AUTOQUEUE_READY_PAGES or age_h >= max_age_h:
            packs.append(entry)
        else:
            waiting.append(entry)
    return {'packs': packs, 'waiting': waiting, 'held': held, 'not_ready': not_ready, 'pending': pending}


def _primary_checkout() -> Path:
    """Queued jobs outlive a worktree, so they run the primary checkout's runner."""
    try:
        common = subprocess.check_output(['git', '-C', str(REPO), 'rev-parse', '--path-format=absolute',
                                          '--git-common-dir'], text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        return REPO
    return Path(common).parent


def _colab_status(colab_bin: Path) -> dict:
    """The live queue. Any failure raises: an unread queue must never look empty."""
    doc = json.loads(subprocess.check_output([str(colab_bin), 'status', '--json'], text=True, timeout=15))
    if not isinstance(doc.get('queued'), list) or not isinstance(doc.get('running'), list):
        raise ValueError('colab-job status has no queued/running lists')
    return doc


def _submit_autoqueue(entry: dict, rows: list[dict], colab_bin: Path, staging_root: Path) -> tuple[str, str]:
    """Build the images-only pack and queue it; return (pack name, job id). A failed submit leaves no pack."""
    packs_root = staging_root / 'packs'
    today = datetime.date.today().strftime('%Y%m%d')
    number = _next_mc_number(packs_root, CACHE)
    candidates = json.loads(CORE_CANDIDATES[entry['reader']].read_text(encoding='utf-8'))
    name = f"mc{number}-{_reader_slug(candidates)}-r{entry['rank']}-auto-{today}"
    work = CACHE / f'W52.bench-lang-script-expand-{name}'
    try:
        with contextlib.redirect_stdout(sys.stderr):
            build(argparse.Namespace(
                name=name, strata=','.join(entry['strata']), candidates=str(CORE_CANDIDATES[entry['reader']]),
                pack_type='vllm-ocr-ext', pilot=_pick_consolidated_pilots(entry['strata'], rows), search=None,
                work=str(work), dest=str(staging_root) if staging_root != COLAB_STAGING_ROOT else None))
        repo = _primary_checkout()
        python = '/opt/homebrew/bin/python3' if Path('/opt/homebrew/bin/python3').exists() else sys.executable
        run_argv = [python, str(repo / 'ArchiveProcessor/scripts/segbench/colab/colab_cli_run.py'), 'run', name,
                    *CORE_GPU_FLAGS[entry['gpu']], '--upload-results', '--snapshot-interval-s', '600',
                    '--max-wall-s', '7200', '--no-release', '--tag', CONSOLIDATE_ITEM]
        if staging_root != COLAB_STAGING_ROOT:
            run_argv += ['--dest', str(staging_root)]
        options = ['--project', 'Archive Suite', '--item', CONSOLIDATE_ITEM, '--cwd', str(repo),
                   '--max-wall-s', '21600', '--priority', '3', '--rank', str(entry['rank']), '--note',
                   f"autoqueue r{entry['rank']} ({entry['pages']}p: {','.join(entry['strata'])}): {entry['reader']}"]
        if entry['fallback_gpu']:
            options += ['--fallback-gpu', entry['fallback_gpu']]
        # A session may have queued one of these while the pack was building.
        live = _colab_status(colab_bin)
        queued = _taken_pairs(live, packs_root, Path('/nonexistent'), Path('/nonexistent'), float('inf'))
        if queued & {(s, entry['reader']) for s in entry['strata']}:
            raise ValueError('a pair was queued while the pack was building')
        job = subprocess.run([str(colab_bin), 'submit', *options, '--', *run_argv], text=True,
                             capture_output=True, timeout=30)
        if job.returncode != 0:
            raise ValueError(f'colab-job submit failed: {(job.stderr or job.stdout).strip()}')
    except BaseException:
        shutil.rmtree(packs_root / name, ignore_errors=True)
        shutil.rmtree(work, ignore_errors=True)
        raise
    return name, job.stdout.strip()


def autoqueue(args: argparse.Namespace) -> int:
    colab_bin = Path(os.environ.get('COLAB_JOB_BIN') or COLAB_JOB_BIN)
    if not colab_bin.exists():
        print(f'colab-job not found at {colab_bin}; nothing queued')
        return 0
    staging_root = Path(os.environ.get('ARCHIVE_COLAB_STAGING_ROOT') or COLAB_STAGING_ROOT)
    state = Path(os.environ.get('ARCHIVE_AUTOQUEUE_STATE') or AUTOQUEUE_STATE)
    log, ages = state / 'submitted.jsonl', state / 'pending.json'
    with contextlib.ExitStack() as held_open:
        if args.apply:
            state.mkdir(parents=True, exist_ok=True)
            lock = held_open.enter_context((state / 'lock').open('a+'))
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                print('another autoqueue run holds the lock; nothing queued')
                return 0
        status = _colab_status(colab_bin)
        if (status.get('status') or {}).get('held'):
            print('the Colab lane is held; nothing queued')
            return 0
        rows = [json.loads(line) for line in MANIFEST.read_bytes().splitlines() if line.strip()]
        scores = extension_manifest.read_scores(MANIFEST.parent, rows)
        now = time.time()
        taken = _taken_pairs(status, staging_root / 'packs', staging_root / 'results', log, now)
        taken |= _load_inflight_pairs(colab_bin=colab_bin)
        first_seen = json.loads(ages.read_text(encoding='utf-8')) if ages.is_file() else {}
        result = plan_autoqueue(rows, scores, taken, first_seen, now,
                                max_packs=args.max_packs, max_age_h=args.max_age_h)
        result['submitted'] = []
        if args.apply:
            ages.write_text(json.dumps(result['pending'], sort_keys=True) + '\n', encoding='utf-8')
            for entry in result['packs']:
                try:
                    name, job = _submit_autoqueue(entry, rows, colab_bin, staging_root)
                except (SystemExit, OSError, ValueError, subprocess.SubprocessError) as exc:
                    print(f"autoqueue: {entry['reader']} {','.join(entry['strata'])} not queued: {exc}",
                          file=sys.stderr)
                    continue
                record = {'at': datetime.datetime.now().isoformat(timespec='seconds'), 'pack': name, 'job': job,
                          **entry}
                with log.open('a', encoding='utf-8') as fh:
                    fh.write(json.dumps(record) + '\n')
                result['submitted'].append(record)
    result.pop('pending')
    if args.json:
        print(json.dumps(result, indent=2))
        return 0
    for label, entries in (('submitted' if args.apply else 'would submit',
                            result['submitted'] if args.apply else result['packs']),
                           ('waiting for more pages or age', result['waiting'])):
        for e in entries:
            print(f"{label}: r{e['rank']} {e['gpu']} {e['reader']} {e['pages']}p {e['mb']} MB "
                  f"({','.join(e['strata'])})")
    for pair, why in sorted(result['held'].items()):
        print(f'held: {pair}: {why}')
    if result['not_ready']:
        print(f"pages not on disk, skipped: {','.join(sorted(set(result['not_ready'])))}")
    print(f"left for the Sherlock bundle, never queued here: {', '.join(sorted(AUTOQUEUE_SHERLOCK_READERS))}")
    if not args.apply:
        print('Dry run only; pass --apply to build and submit.')
    return 0


def plan(args: argparse.Namespace) -> int:
    rows = [json.loads(line) for line in MANIFEST.read_bytes().splitlines() if line.strip()]
    scores = extension_manifest.read_scores(MANIFEST.parent, rows)
    inflight = set() if args.no_queue else _load_inflight_pairs()
    summary, items = compute_plan(rows, scores, inflight)
    if args.gpu:
        items = [it for it in items if it['gpu'] == args.gpu]
    batches = group_planned_batches(items) if getattr(args, 'batches', False) else None
    shown = items[: args.limit] if args.limit > 0 else items
    if args.json:
        payload = {'summary': summary, 'items': shown}
        if batches is not None:
            payload['batches'] = batches[: args.limit] if args.limit > 0 else batches
        print(json.dumps(payload, indent=2))
        return 0
    print(
        f"Active extension strata: {summary['active_strata']}  "
        f"(0-local: {summary['zero_local']}, 1-local: {summary['one_local']}, "
        f"2-local: {summary['two_local']}, 3+: {summary['three_plus_local']}, "
        f"specialists: {summary['with_specialist']})"
    )
    for stratum in summary['source_hold_strata']:
        print(f'Colab source hold for {stratum}: {COLAB_SOURCE_HOLDS[stratum]}')
    for pair in summary['exposure_hold_pairs']:
        stratum, key = pair.split(':', 1)
        print(f'Colab exposure hold for {pair}: {COLAB_EXPOSURE_HOLDS[stratum, key]}')
    if summary.get('pilot_holds'):
        print(f"Pilot holds (excluded from plan): {', '.join(summary.get('pilot_hold_pairs') or [])}")
    if batches is not None:
        shown_b = batches[: args.limit] if args.limit > 0 else batches
        print(f"{'RANK':>4}  {'GPU':<6}  {'FALLBACK':<12}  {'PGS':>3}  {'READER':<28}  {'STRATA'}")
        for b in shown_b:
            fb = b.get('fallback_gpu') or '-'
            print(
                f"{b['rank']:>4}  {b['gpu']:<6}  {fb:<12}  {b['pages']:>3}  "
                f"{b['reader']:<28}  {','.join(b['strata'])}"
            )
        return 0
    print(f"{'RANK':>4}  {'TIER':<19}  {'STRATUM':<7}  {'PGS':>3}  {'GPU':<6}  {'READER':<28}  {'SCRIPT/LANG'}")
    for it in shown:
        fb = f" [fb:{it['fallback_gpu']}]" if it.get('fallback_gpu') else ''
        print(
            f"{it['rank']:>4}  {it['tier']:<19}  {it['stratum']:<7}  {it['pages']:>3}  "
            f"{it['gpu']:<6}  {it['reader']:<28}  {it['script']} · {it['language']}{fb}"
        )
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    b = sub.add_parser('build')
    b.add_argument('name')
    b.add_argument('--strata', required=True)
    b.add_argument('--candidates', required=True)
    b.add_argument('--pack-type', default='vllm-ocr-ext', choices=['vllm-ocr-ext', 'surya-ocr-ext', 'peft-vlm-ocr-ext', 'honkoku-ocr-ext', 'calamari-ocr-ext'])
    b.add_argument('--pilot', action='append')
    b.add_argument('--search', action='append')
    b.add_argument('--work')
    sc = sub.add_parser('scan')
    sc.add_argument('--strata')
    sc.add_argument('--search', action='append')
    pl = sub.add_parser('plan')
    pl.add_argument('--gpu', choices=['L4', 'T4-hm', 'T4-std'])
    pl.add_argument('--limit', type=int, default=25)
    pl.add_argument('--json', action='store_true')
    pl.add_argument('--no-queue', action='store_true')
    pl.add_argument('--batches', action='store_true', help='Group ready strata into consolidated ~160-220p batches')
    co = sub.add_parser('consolidate')
    co.add_argument('--apply', action='store_true', help='Build consolidated packs, submit them, and cancel replaced queued jobs')
    co.add_argument('--min-packs', type=int, default=CONSOLIDATE_MIN_PACKS)
    co.add_argument('--small-below-pages', type=int, default=CONSOLIDATE_SMALL_BELOW_PAGES)
    co.add_argument('--max-pages', type=int, default=CONSOLIDATE_MAX_PAGES)
    co.add_argument('--max-mb', type=float, default=CONSOLIDATE_MAX_MB)
    co.add_argument('--max-batches', type=int, default=0, help='Maximum consolidated batches to apply per run (0=unlimited)')
    co.add_argument('--item', default=CONSOLIDATE_ITEM)
    co.add_argument('--json', action='store_true')
    aq = sub.add_parser('autoqueue')
    aq.add_argument('--apply', action='store_true', help='Build and submit (default: dry run, writes nothing)')
    aq.add_argument('--max-packs', type=int, default=2, choices=[1, 2])
    aq.add_argument('--max-age-h', type=float, default=AUTOQUEUE_MAX_AGE_H)
    aq.add_argument('--json', action='store_true')
    args = ap.parse_args(argv)
    if args.cmd == 'autoqueue':
        return autoqueue(args)
    if args.cmd == 'build':
        return build(args)
    if args.cmd == 'scan':
        return scan(args)
    if args.cmd == 'consolidate':
        return consolidate(args)
    return plan(args)


if __name__ == '__main__':
    raise SystemExit(main())
