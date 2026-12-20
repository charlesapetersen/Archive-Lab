"""Offline admission checks shared by the extension freezer, score readers and both sites.

A checksum supplied by a draw only proves consistency with itself. The separate
review record binds the published sources and exact permitted image/text pairs.
Never regenerate the record from an unaudited candidate.
"""
import ast
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlsplit


HERE = Path(__file__).resolve().parent
RESULTS = HERE.parents[2] / 'segbench-results' / 'bench-corpus'
MIN_PAGES = 20
GT_ORIGIN = 'external-human-verified'
GT_ORIGINS = frozenset({GT_ORIGIN, 'external-human-unreviewed'})


def review_record():
    return json.loads((HERE / 'gt_review.json').read_text(encoding='utf-8'))


def draw_digest(rows):
    """Bind every field, including raw source pins, page identity, image and final truth."""
    encoded = sorted(json.dumps(row, sort_keys=True, separators=(',', ':')) for row in rows)
    return sha256('\n'.join(encoded).encode()).hexdigest()


def verify_draws(rows, *, complete=False):
    # Route snapshots may contain a subset of strata, never a subset of a draw.
    groups = defaultdict(list)
    for row in rows:
        groups[row['stratum']].append(row)
    reviewed = review_record()['strata']
    if not groups:
        raise ValueError('empty extension')
    for sid, group in groups.items():
        if len(group) < MIN_PAGES:
            raise ValueError(f'{sid}: expected at least {MIN_PAGES} pages, found {len(group)}')
        origin = reviewed.get(sid, {})
        if origin.get('gt_origin') not in GT_ORIGINS or not origin.get('publisher', '').strip():
            raise ValueError(f'{sid}: missing reviewed external human gt_origin')
        for row in group:
            link = urlsplit(row.get(origin['url_field'], ''))
            # Mixed editions can have a different publisher host for each source.
            host = origin.get('host') or origin['hosts_by_source'].get(row['source'])
            if (link.scheme != 'https' or link.netloc != host or not link.path.strip('/')
                    or '.' not in link.netloc or '@' in link.netloc):
                raise ValueError(f"{sid}:{row['page_id']}: missing published reference URL")
        if draw_digest(group) != origin['sha256']:
            raise ValueError(f'{sid}: source or frozen page differs from reviewed ground truth')
    if complete and groups.keys() != reviewed.keys():
        raise ValueError(f'missing reviewed strata: {sorted(reviewed.keys() - groups.keys())}')


def verify_readme(text):
    # Normalize Markdown, Unicode dashes and wrapped prose before checking the whole file.
    words = re.sub(r'[\W_]+', ' ', unicodedata.normalize('NFKC', text).casefold())
    suspect = re.search(
        r'\b(?:image|scan)s? (?:checked|corrected|verified)\b|'
        r'\b(?:checked|corrected) against (?:the )?(?:images?|scans?)\b|'
        r'\bcorrected differences\b|\b(?:agent|llm|codex|gpt|claude|gemini) '
        r'(?:authored|checked|corrected|edited|transcribed|generated)\b|'
        r'\b(?:local|private|cache|cached) (?:cache )?references?\b|'
        r'\breferences? (?:directory|folder|in the (?:private|local) cache)\b', words)
    if suspect or re.search(r'[/\\]references(?:[/\\]|\b)', text, re.I):
        raise ValueError('README cites local or scan-edited ground truth')
    if sha256(text.encode()).hexdigest() != review_record()['readme_sha256']:
        raise ValueError('review changed corpus README for external ground truth provenance')


def check_builder(source, name):
    """Refuse the original directory interface even if someone updates a module pin."""
    tree = ast.parse(source, filename=name)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, 'attr', '') == 'add_argument':
            for arg in node.args:
                if isinstance(arg, ast.Constant) and re.fullmatch(
                        r'-*(?:references|refs|(?:references?|refs|gt|truth)[_-](?:dir|folder|root|cache))',
                        str(arg.value), re.I):
                    raise ValueError(f'{name}: local reference directory argument')
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            left = getattr(node.left, 'id', None) or getattr(node.left, 'attr', '')
            if left in {'references', 'refs', 'reference_dir', 'gt_dir'}:
                raise ValueError(f'{name}: local reference directory read')
        if isinstance(node, ast.Name) and node.id in {'CORRECTIONS', 'SCAN_CORRECTIONS', 'SCAN_READINGS'}:
            raise ValueError(f'{name}: local transcription corrections')


# Operational eval, planning, reporting, and cluster helpers that never build or mutate GT/manifests.
# Fail-closed by default: any file not listed here (and not matching test_*.py) MUST be SHA-256 pinned
# in gt_review.json['modules']. Every corpus *.py file — pinned or not — still runs check_builder().
NON_GT_MODULES = frozenset({
    'clean_print_scores.py',
    'clean_print_scores_b3.py',
    'dewarp_cluster.py',
    'enh_ocr_cluster.py',
    'ext_cloud_hydrogen.py',
    'ext_colab_batch.py',
    'ext_paddle_cached.py',
    'ext_vision_sweep.py',
    'farmshare_expanded_report.py',
    'farmshare_incremental.py',
    'farmshare_results.py',
    'helium_vs_hydrogen_bench.py',
    'layout_photo_cluster.py',
    'logprob_cluster.py',
    'logprob_setup.py',
    'loop_kraken.py',
    'loop_rerun.py',
    'loop_rerun_cluster.py',
    'open_sweep_collect.py',
    'open_sweep_run.py',
    'open_sweep_setup.py',
    'ppocrv6_run.py',
    'regions.py',
    'regions_cells_bank.py',
    'regions_cluster.py',
    'regions_gateway.py',
    'regions_orderfree.py',
    'routes.py',
    'specialists.py',
    'trocr_lines.py',
})


def is_pinned_script(name: str) -> bool:
    """Return True if a corpus Python module must be SHA-256 pinned in gt_review.json['modules']."""
    basename = Path(name).name
    if basename.startswith('test_') and basename.endswith('.py'):
        return False
    return name not in NON_GT_MODULES


def verify_scripts(root=HERE):
    # A name/regex blacklist misses aliased reads, imports and literal edits.
    # Pin every GT-building, manifest, and unrecognized helper script (fail-closed by default).
    # Operational eval/planning helpers (NON_GT_MODULES) and test_*.py still pass check_builder().
    expected = review_record()['modules']
    actual = {}
    for path in root.rglob('*.py'):
        name = path.relative_to(root).as_posix()
        source = path.read_bytes()
        check_builder(source, name)
        if is_pinned_script(name):
            actual[name] = sha256(source).hexdigest()
    changed = sorted(k for k in actual.keys() | expected.keys() if actual.get(k) != expected.get(k))
    if changed:
        raise ValueError(f'corpus code needs external ground truth review: {changed}')


def verify_sources():
    verify_readme((RESULTS / 'README.md').read_text(encoding='utf-8'))
    verify_scripts()
