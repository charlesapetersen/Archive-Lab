#!/usr/bin/env python3
"""Stage validated Santali (Ol Chiki) pages of Hajam Baskey's "Ganang ar chithi Sakam" from Wikisource.

Images: the embedded JPEGs of the CC BY-SA 4.0 PDF behind the Index page on wikisource.org.
Transcription: the Validated (level 4) Page: revisions, saved from the MediaWiki API in two batches.
"""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata

import extension_manifest as E
from extract_wikisource import NOINCLUDE_RE, PAGEQUALITY_RE

STRATUM = 'N260'
SOURCE = 'wikisource-sat-ganang-ar-chithi'
PDF_SHA256 = '928816147b18c589d72c74d941b691397824641b1d7112c16f8af58970391119'
DUMP_SHA256 = (
    'f37ea0b0d5384a0f2d0be1b54296c98c0eae9eda636e3be8d414f5d5ceea7df6',
    'e29c46767dcb0664e25e3aaaa27ff3903d056a363623f87432b502d1dbaef6a1',
)
INDEX_URL = 'https://wikisource.org/wiki/Index:ᱜᱟᱱᱟᱝ_ᱟᱨ_ᱪᱤᱴᱷᱤ_ᱥᱟᱠᱟᱢ.pdf'
# PDF pages after the covers, title, colophon, preface and contents, before the back cover.
BODY = range(8, 74)
MIN_CHARS = 500
COUNT = 30
# Templates whose last argument is the printed text.
WRAPPERS = {'center', 'c', 'left', 'right', 'larger', 'xx-larger', 'xxx-larger', 'smaller', 'small'}
SILENT = {'dhr', 'nop'}
TEMPLATE_RE = re.compile(r'\{\{([^{}]*)\}\}')

FIELDS = {
    'stratum': STRATUM,
    'source': SOURCE,
    'collection': 'Hajam Baskey, Ganang ar chithi Sakam (Baripada: Hans Hansli Publication, third edition)',
    'language': 'Santali',
    'script': 'Olck',
    'era': '2019 (third edition; first edition 2008)',
    'kind': 'Printed Santali school essays and letters in Ol Chiki script',
    'licence': (
        'CC BY-SA 4.0 (permission ticket recorded on the Wikisource file page); private benchmark storage, '
        'publish_image=false.'
    ),
    'edition_url': INDEX_URL,
    'publication_city': 'Baripada',
    'publication_country': 'India',
    'publish_image': False,
    'convention': (
        '30 pages evenly sampled from the body pages of at least 500 characters that use only layout '
        'templates (no tables or other templates). ProofreadPage noinclude headers and footers, so running '
        'footers and page numbers, are not in the truth. SIC keeps the printed form. Markup is stripped; '
        'spelling and punctuation are as transcribed.'
    ),
    'contamination': (
        'The transcription is public on wikisource.org, so a model trained on Wikisource text may have seen '
        'it. No CHURRO-DS overlap (N260-churro-audit.json).'
    ),
    'gt_origin': 'external-human-verified',
    'track': 'breadth',
}


def expand(match):
    parts = match.group(1).split('|')
    name = parts[0].strip().lower()
    if name in SILENT:
        return ''
    if name == 'sic' and len(parts) >= 2:
        return parts[1]
    if name in WRAPPERS and len(parts) >= 2:
        return parts[-1]
    raise ValueError(f'unhandled template {name!r}')


def extract_reference(wikitext):
    s = NOINCLUDE_RE.sub('', wikitext)
    s = re.sub(r'<section\b[^>]*/>', '', s)
    s = re.sub(r'\[\[Category:[^\]]*\]\]', '', s)
    previous = None
    while previous != s:
        previous, s = s, TEMPLATE_RE.sub(expand, s)
    s = re.sub(r'<br\s*/?>[ \t]*\n?', '\n', s)
    s = re.sub(r'</?nowiki>', '', s)
    s = re.sub(r"''+", '', s)
    if re.search(r'\{\{|\}\}|\{\||\[\[|<|&[a-z#0-9]+;|^[:;=*#](?!\s)', s.replace('\n*', '\n* '), re.M):
        raise ValueError('leftover wiki markup')
    lines = [' '.join(line.split()) for line in s.splitlines()]
    return unicodedata.normalize('NFC', re.sub(r'\n{3,}', '\n\n', '\n'.join(lines)).strip())


def load_pages(dumps):
    pages = {}
    for path, digest in zip(dumps, DUMP_SHA256, strict=True):
        data = path.read_bytes()
        if sha256(data).hexdigest() != digest:
            raise ValueError(f'API dump digest differs: {path.name}')
        found = json.loads(data)['query']['pages']
        for page in found.values() if isinstance(found, dict) else found:
            rev = page['revisions'][0]
            body = rev.get('slots', {}).get('main', rev)
            number = int(page['title'].rsplit('/', 1)[1])
            pages[number] = (page['title'], int(rev['revid']), body.get('content', body.get('*')))
    return pages


def select(pages):
    eligible = []
    for number in sorted(pages):
        title, revid, wikitext = pages[number]
        if number not in BODY or PAGEQUALITY_RE.search(wikitext).group(1) != '4':
            continue
        try:
            text = extract_reference(wikitext)
        except ValueError:
            continue
        if len(text) >= MIN_CHARS:
            eligible.append((number, title, revid, text))
    return E.even_sample(eligible, COUNT)


def stage(dumps, pdf_path, output, *, verify=True):
    if sha256(pdf_path.read_bytes()).hexdigest() != PDF_SHA256:
        raise ValueError('source PDF digest differs')
    staged = []
    with tempfile.TemporaryDirectory(prefix='n260-santali-') as td:
        for number, title, revid, text in select(load_pages(dumps)):
            prefix = Path(td) / f'p{number:03d}'
            subprocess.run(['pdfimages', '-j', '-f', str(number), '-l', str(number), str(pdf_path), str(prefix)],
                           check=True)
            [image] = sorted(Path(td).glob(f'p{number:03d}-*.jpg'))
            staged.append(E.StagedPage(f'p{number:03d}', image.read_bytes(), text, {
                'source_page': number,
                'item_url': INDEX_URL,
                'reference_url': f'https://wikisource.org/wiki/Special:PermanentLink/{revid}',
                'wikisource_title': title,
                'wikisource_revid': revid,
                'wikisource_quality_level': 4,
                'source_image_sha256': PDF_SHA256,
            }, suffix='.jpg'))
    return E.stage_stratum(output, staged, fields=FIELDS, image_checks={'fmt': 'JPEG', 'min_side': 600},
                           verify=verify)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pdf_path', type=Path)
    parser.add_argument('dump_1', type=Path)
    parser.add_argument('dump_2', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--draft', action='store_true', help='Stage before registering the draw pin')
    args = parser.parse_args()
    stage((args.dump_1, args.dump_2), args.pdf_path, args.output, verify=not args.draft)


if __name__ == '__main__':
    main()
