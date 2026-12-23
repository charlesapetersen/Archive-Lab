#!/usr/bin/env python3
"""Freeze N139 from a pencil Jawi sermon notebook and pinned, validated Indonesian Wikisource pages."""
from argparse import ArgumentParser
from hashlib import file_digest, sha256
from html import unescape
import json
from pathlib import Path
import re
import subprocess
import tempfile
import time
import unicodedata
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from PIL import Image

import gt_integrity as gt

SOURCE = 'commons-wm-id-010-0031-khutbah'
FILE = "WM ID 010 0031 Majmū'ah Khutbah - مجموعة خطبة.pdf"
PDF_SHA = '96daf2ffcbbcc15eb65e1f51e6d2607a3f2729ae9cd51836e1b7881adceedd06'
PDF_URL = ('https://upload.wikimedia.org/wikipedia/commons/f/fe/WM_ID_010_0031_Majm%C5%AB%27ah_Khutbah_-_'
           '%D9%85%D8%AC%D9%85%D9%88%D8%B9%D8%A9_%D8%AE%D8%B7%D8%A8%D8%A9.pdf')
ITEM = 'https://commons.wikimedia.org/wiki/File:' + quote(FILE.replace(' ', '_'))
API = 'https://id.wikisource.org/w/api.php'
TITLE = 'Halaman:' + FILE
REVISION = 'https://id.wikisource.org/wiki/Istimewa:PermanentLink/'
LEAVES = range(1, 65)
# Revisions after the draw date are ignored, so a later fetch reproduces the frozen draw.
CUTOFF = '2026-12-23T11:00:00Z'
DRAW = (3, 9, 23, 26, 27, 29, 30, 32, 33, 34, 36, 50)
ARABIC = re.compile(r'[\u0600-\u06ff\u0750-\u077f]')
CENTRED = re.compile(r'\{\{(?:center|c|right|color\|blue)\|([^{}|]*)\}\}')
CONVENTION = (
    'Read the handwritten page in Arabic script (Jawi Malay and Arabic) from right to left, top to bottom, '
    'as one continuous text, including the date header and any heading. Omit the sliver of the facing page '
    'above and the ruler and colour card below.'
)


def fetch(output):
    """Save each leaf's full revision history from the MediaWiki API (pages are pinned at freeze)."""
    pages = []
    for leaf in LEAVES:
        page, more = None, {}
        while True:  # Follow rvcontinue: some leaves carry more than one batch of revisions.
            query = urlencode(dict(action='query', format='json', prop='revisions', titles=f'{TITLE}/{leaf}',
                                   rvprop='ids|user|timestamp|content', rvslots='main', rvlimit='50',
                                   rvdir='newer', rvend=CUTOFF, **more))
            for attempt in range(6):
                time.sleep(2)  # Stay well inside the API's anonymous rate limit.
                try:
                    with urlopen(Request(f'{API}?{query}', headers={'User-Agent': 'ArchiveSuite-bench/1.0 (research)'}),
                                 timeout=60) as reply:
                        reply = json.load(reply)
                    break
                except OSError:
                    if attempt == 5:
                        raise
                    time.sleep(30 * 2 ** attempt)
            batch, = reply['query']['pages'].values()
            if page is None:
                page = batch
            else:
                page['revisions'] += batch.get('revisions', [])
            if 'continue' not in reply:
                break
            more = dict(rvcontinue=reply['continue']['rvcontinue'])
        pages.append(page)
    output.write_text(json.dumps(pages, ensure_ascii=False, indent=1), encoding='utf-8')


def proofread_level(wikitext):
    mark = re.search(r'<pagequality level="(\d)" user="([^"]*)"', wikitext)
    return int(mark[1]) if mark else None


def render(wikitext):
    """Mechanical rendering of the published markup; returns None for markup outside the reviewed set."""
    body = re.sub(r'<noinclude\b[^>]*>.*?</noinclude>', '', wikitext, flags=re.S)
    body = re.sub(r'</?(?:page|div)\b[^>]*>', '', body)
    count = 1
    while count:
        body, count = CENTRED.subn(r'\1', body)
    # Illegible-word placeholders (---), editorial brackets and any other markup exclude the page.
    if any(mark in body for mark in ('---', '[', ']', '{', '}', '<', '>', '|', '?')) or re.search(r'[A-Za-z]', body):
        return None
    text = unicodedata.normalize('NFC', unescape(body))
    lines = [' '.join(raw.split()) for raw in text.splitlines()]
    return '\n'.join(line for line in lines if line)


def freeze(pdf, revision_file, stage):
    with pdf.open('rb') as stream:
        if file_digest(stream, 'sha256').hexdigest() != PDF_SHA:
            raise ValueError('PDF differs from the pinned Commons file.')
    selected = []
    for page in json.loads(revision_file.read_text(encoding='utf-8')):
        leaf = int(page['title'].rsplit('/', 1)[1])
        revisions = page.get('revisions')
        if not revisions:
            continue
        if max(r['timestamp'] for r in revisions) > CUTOFF:
            raise ValueError(f'Leaf {leaf}: history later than the cutoff.')
        wikitext = revisions[-1]['slots']['main']['*']
        level = proofread_level(wikitext)
        # Validated pages only, with a proofreader and a different validator in the page history.
        reached = {n: next((r['user'] for r in revisions
                            if proofread_level(r['slots']['main']['*']) == n), None) for n in (3, 4)}
        body = render(wikitext) if level == 4 and None not in reached.values() and reached[3] != reached[4] else None
        if body is not None and len(ARABIC.findall(body)) >= 200:
            selected.append((leaf, revisions[-1]['revid'], level, body))
    selected.sort()
    if tuple(row[0] for row in selected) != DRAW:
        raise ValueError(f'Eligible leaves differ from the pinned draw: {[row[0] for row in selected]}')

    pages = stage / 'pages'
    pages.mkdir(parents=True, exist_ok=True)
    rows = []
    for leaf, revision, level, body in selected:
        page_id = f'leaf{leaf:03d}'
        stem = pages / f'{SOURCE}__{page_id}'
        # Each PDF page embeds one camera JPEG; extract it and turn it upright without re-encoding.
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(['pdfimages', '-j', '-f', str(leaf), '-l', str(leaf), str(pdf), f'{tmp}/scan'], check=True)
            embedded, = Path(tmp).glob('scan-*.jpg')
            subprocess.run(['jpegtran', '-rotate', '270', '-perfect', '-copy', 'none',
                            '-outfile', str(stem.with_suffix('.jpg')), str(embedded)], check=True)
        raw = stem.with_suffix('.jpg').read_bytes()
        with Image.open(stem.with_suffix('.jpg')) as scan:
            width, height = scan.size
        if not width < height:
            raise ValueError(f'Unexpected scan orientation on leaf {leaf}.')
        truth = (body + '\n').encode('utf-8')
        stem.with_suffix('.txt').write_bytes(truth)
        rows.append(dict(
            stratum='N139', source=SOURCE, page_id=page_id, source_page=leaf, source_pdf_sha256=PDF_SHA,
            reference_revision=revision, reference_quality=level,
            collection='WM ID 010 0031, Majmū\'ah Khutbah (West Sumatra sermon notebook)',
            language='Malay (Jawi)', script='Arab', era='20th century (c. 1947)',
            kind='pencil handwritten sermon notebook in Jawi',
            publication_city='', publication_country='Indonesia',
            item_url=ITEM, image_url=f'{PDF_URL}#page={leaf}', reference_url=f'{REVISION}{revision}',
            licence='Scan CC0 (Wikisource Loves Manuscripts, West Sumatra). Indonesian Wikisource contributors, '
                    'pinned validated revision under CC BY-SA 4.0.',
            convention=CONVENTION, contamination='Manuscript sermons quoting the Quran and hadith. '
                                                 'See the N139 pre-freeze audit.',
            publish_image=False, licence_permits_images=False, width=width, height=height,
            image_sha256=sha256(raw).hexdigest(), truth_sha256=sha256(truth).hexdigest(), truth_chars=len(body)))
    (stage / 'source-pairs.jsonl').write_text(''.join(
        json.dumps(row, ensure_ascii=False, sort_keys=True) + '\n' for row in rows), encoding='utf-8')
    print(f'Staged {len(rows)} leaves, {sum(r["truth_chars"] for r in rows)} chars. '
          f'Draw digest {gt.draw_digest(rows)}.', flush=True)
    gt.verify_draws(rows)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    get = commands.add_parser('fetch', help='Save the leaves’ MediaWiki revision histories.')
    get.add_argument('output', type=Path)
    build = commands.add_parser('freeze')
    build.add_argument('pdf', type=Path)
    build.add_argument('revision_file', type=Path, help='Output of the fetch command.')
    build.add_argument('stage', type=Path)
    args = parser.parse_args()
    if args.command == 'fetch':
        fetch(args.output)
    else:
        freeze(args.pdf, args.revision_file, args.stage)
