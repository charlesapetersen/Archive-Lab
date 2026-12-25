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
MIN_PAGES = 10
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
        origin = reviewed.get(sid, {})
        floor = 1 if origin.get('scarce_fallback') is True else MIN_PAGES
        if len(group) < floor:
            raise ValueError(f'{sid}: expected at least {floor} pages, found {len(group)}')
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


EMBEDDED_TRUTH_KEYS = frozenset({
    'text', 'truth', 'transcription', 'transcriptions', 'lines',
    'diplomatic', 'reading', 'gt', 'ground_truth', 'page_text', 'body',
})

ALLOWED_LITERAL_NAMES = frozenset({
    'convention', 'contamination', 'licence', 'license',
    'prompt', 'prompts', 'user_prompt', 'system_prompt',
    'note', 'notes', 'description', 'collection', 'kind', 'era',
    'query', 'graphql_query', 'sql', 'header', 'footer',
    'html', 'css', 'template', 'help', 'epilog', 'usage',
    'message', 'msg', 'reason', 'summary', 'title', 'subtitle',
})

MANUAL_TRANSCRIPTION_RE = re.compile(
    r'\b(?:keyed|typed|transcribed|copied|entered|digitized)\s+manually\b'
    r'|\b(?:keyed|typed|transcribed|copied|entered|digitized)\s+(?:directly\s+)?from\s+'
    r'(?:the\s+)?(?:\d+\s*dpi\s+)?(?:printed\s+)?'
    r'(?:scans?|images?|plates?|pages?|photos?|photographs?|facsimiles?)\b'
    r'|\bhand\s*(?:keyed|typed|transcribed)\s+from\s+'
    r'(?:the\s+)?(?:\d+\s*dpi\s+)?(?:printed\s+)?'
    r'(?:scans?|images?|plates?|pages?|photos?|photographs?|facsimiles?)\b'
    r'|\b(?:agent|llm|codex|gpt|claude|gemini|model)\s+'
    r'(?:authored|checked|corrected|edited|transcribed|keyed|typed|generated)\b'
    r'|\bself\s*pinned\b',
    re.I,
)

EXTERNAL_TEXT_ATTRS = frozenset({
    'read_text', 'read_bytes', 'read', 'readline', 'readlines',
    'load', 'loads', 'parse', 'fromstring', 'fromstringlist',
    'extractfile', 'extractall', 'urlopen', 'post',
    'execute', 'fetchall', 'fetchone', 'get_text', 'text_content',
    'decompress', 'fetch', 'fetch_json', 'fetch_text',
    'fetch_wikitext', 'fetch_page', 'download', 'get_page_text',
    'parse_xml', 'parse_tei', 'parse_pagexml',
    'read_jsonl', 'read_json', 'read_csv', 'read_xml', 'read_table',
    'get_object', 'select', 'find_all',
})

EXTERNAL_TEXT_MODULES = frozenset({
    'zipfile', 'tarfile', 'gzip', 'bz2', 'lzma', 'sqlite3', 'csv',
    'urllib', 'requests', 'httpx', 'bs4', 'lxml', 'mwclient',
    'fitz', 'pypdf', 'pdfplumber', 'pypdfium2', 'pyarrow', 'xml',
    'extract_wikisource', 'extract_tei', 'extract_pagexml', 'extract_htr_united',
    'archive_org', 'wikisource', 'subprocess', 'datasets', 'huggingface_hub',
    'clean_print', 'clean_print_b3', 'clean_print_wiki',
    'l99_rarotonga_jps_iro',
})

EXTERNAL_TEXT_NAMES = frozenset({
    'open', 'urlopen', 'read_jsonl', 'fetch', 'fetch_json', 'fetch_text',
    'fetch_wikitext', 'download', 'parse_xml', 'parse_tei', 'parse_pagexml',
})


def _collect_docstrings(tree):
    docs = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if (node.body and isinstance(node.body[0], ast.Expr)
                    and isinstance(node.body[0].value, ast.Constant)
                    and isinstance(node.body[0].value.value, str)):
                docs.add(id(node.body[0].value))
    return docs


def _build_parent_map(tree):
    parents = {}
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            parents[id(child)] = parent
    return parents


def _enclosing_label(node, parents):
    """Return lowercase target/key name if node is assigned to or stored under a literal key."""
    cur = node
    for _ in range(4):
        parent = parents.get(id(cur))
        if parent is None:
            return None
        if isinstance(parent, ast.Assign):
            for tgt in parent.targets:
                if isinstance(tgt, ast.Name):
                    return tgt.id.lower()
                if isinstance(tgt, ast.Attribute):
                    return tgt.attr.lower()
        elif isinstance(parent, ast.AnnAssign) and isinstance(parent.target, ast.Name):
            return parent.target.id.lower()
        elif isinstance(parent, ast.keyword) and parent.arg:
            return parent.arg.lower()
        elif isinstance(parent, ast.Dict):
            for k, v in zip(parent.keys, parent.values):
                if v is cur and isinstance(k, ast.Constant) and isinstance(k.value, str):
                    return k.value.lower()
        cur = parent
    return None


def _is_allowed_literal_context(node, parents):
    cur = node
    for _ in range(5):
        lbl = _enclosing_label(cur, parents)
        if lbl is not None and (lbl in ALLOWED_LITERAL_NAMES or lbl.endswith(('_prompt', '_prompts', '_note', '_notes', '_query', '_sql', '_template', '_html'))):
            return True
        parent = parents.get(id(cur))
        if parent is None:
            break
        cur = parent
    return False


def _is_image_open(call):
    if isinstance(call.func, ast.Attribute) and call.func.attr == 'open':
        owner = call.func.value
        if isinstance(owner, ast.Name) and owner.id in {'Image', 'PIL'}:
            return True
    return False


def _is_stratum_builder(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if node.value in {'truth_sha256', 'source-pairs.jsonl'}:
                return True
    return False


def _has_external_text_source(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split('.')[0]
                if top in EXTERNAL_TEXT_MODULES or alias.name in EXTERNAL_TEXT_MODULES:
                    return True
        elif isinstance(node, ast.ImportFrom):
            mod = (node.module or '').split('.')[0]
            if mod in EXTERNAL_TEXT_MODULES or (node.module or '') in EXTERNAL_TEXT_MODULES:
                return True
        elif isinstance(node, ast.Call):
            if _is_image_open(node):
                continue
            if isinstance(node.func, ast.Name) and node.func.id in EXTERNAL_TEXT_NAMES:
                return True
            if isinstance(node.func, ast.Attribute):
                if node.func.attr in EXTERNAL_TEXT_ATTRS:
                    return True
                if node.func.attr == 'open':
                    return True
    return False


def _check_manual_disclosure(source, name):
    text = source.decode('utf-8', errors='replace') if isinstance(source, (bytes, bytearray)) else source
    norm = re.sub(r'[\s\-]+', ' ', unicodedata.normalize('NFKC', text))
    match = MANUAL_TRANSCRIPTION_RE.search(norm)
    if match:
        raise ValueError(f'{name}: manual-transcription disclosure rejected ({match.group(0)!r})')


def _check_embedded_truth(tree, name):
    docs = _collect_docstrings(tree)
    parents = _build_parent_map(tree)
    for node in ast.walk(tree):
        # 1. Dict entries keyed by truth-like names holding literal page text or line sequences.
        if isinstance(node, ast.Dict):
            for k, v in zip(node.keys, node.values):
                if isinstance(k, ast.Constant) and isinstance(k.value, str) and k.value.lower() in EMBEDDED_TRUTH_KEYS:
                    if isinstance(v, ast.Constant) and isinstance(v.value, str):
                        if len(v.value) >= 40 or ('\n' in v.value and len(v.value) >= 25):
                            raise ValueError(f'{name}: embedded ground-truth literal under key {k.value!r} (line {node.lineno})')
                    elif isinstance(v, (ast.List, ast.Tuple)):
                        str_elts = [e.value for e in v.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
                        if len(str_elts) >= 2 and sum(len(s) for s in str_elts) >= 80:
                            raise ValueError(f'{name}: embedded ground-truth sequence under key {k.value!r} (line {node.lineno})')
                    elif (isinstance(v, ast.Call) and isinstance(v.func, ast.Attribute) and v.func.attr == 'join'
                          and len(v.args) == 1 and isinstance(v.args[0], (ast.List, ast.Tuple))):
                        str_elts = [e.value for e in v.args[0].elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
                        if len(str_elts) >= 2 and sum(len(s) for s in str_elts) >= 80:
                            raise ValueError(f'{name}: embedded ground-truth join under key {k.value!r} (line {node.lineno})')

        # 2. Direct assignments to truth-like variable names holding long/multiline literals.
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            val = node.value
            if isinstance(val, ast.Constant) and isinstance(val.value, str):
                for tgt in targets:
                    if isinstance(tgt, ast.Name) and tgt.id.lower() in EMBEDDED_TRUTH_KEYS:
                        if len(val.value) >= 200 or ('\n' in val.value and len(val.value) >= 80):
                            raise ValueError(f'{name}: embedded ground-truth literal assigned to {tgt.id!r} (line {node.lineno})')

        # 3. Joined line-block literals ("\n".join([...]) / " ".join([...])) outside allowed metadata/prompt fields.
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == 'join'
                and isinstance(node.func.value, ast.Constant) and node.func.value.value in ('\n', '\r\n', ' ')
                and len(node.args) == 1 and isinstance(node.args[0], (ast.List, ast.Tuple))):
            if not _is_allowed_literal_context(node, parents):
                str_elts = [e.value for e in node.args[0].elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
                if len(str_elts) >= 3 and sum(len(s) for s in str_elts) >= 150:
                    raise ValueError(f'{name}: embedded multiline text literal via join() (line {node.lineno})')

        # 4. Large non-docstring multiline string literals outside allowed metadata/prompt/query/template fields.
        if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                and id(node) not in docs and '\n' in node.value and len(node.value) >= 250):
            if not _is_allowed_literal_context(node, parents):
                # Allow boilerplate newspaper masthead format templates (e.g., "{issue}") and SQL/GraphQL queries.
                s = node.value.lstrip()
                if not (s.startswith(('SELECT ', 'query(', '<!doctype html', '<html')) or ('{' in s and '}' in s)):
                    raise ValueError(f'{name}: embedded multiline page-text literal ({len(node.value)} chars, line {node.lineno})')


def check_builder(source, name):
    """Refuse local reference dirs, embedded ground truth, and manual disclosures."""
    basename = Path(name).name
    is_test_file = basename.startswith('test_') and basename.endswith('.py')
    if not is_test_file:
        _check_manual_disclosure(source, name)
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
    if not is_test_file:
        _check_embedded_truth(tree, name)
        if _is_stratum_builder(tree) and not _has_external_text_source(tree):
            raise ValueError(f'{name}: stratum builder must read truth deterministically from an external file/archive/API payload')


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
