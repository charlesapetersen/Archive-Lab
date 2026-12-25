#!/usr/bin/env python3
"""Stage proofread Mizo pages of Rev. Liangkhaia's "Mizo Chanchin" from Wikisource.

Images: pages of the PDF behind the Index page on wikisource.org, rendered with pdftoppm (the pages are
layered JPEG 2000 and JBIG2, so there is no single embedded image to extract).
Transcription: the Proofread (level 3) Page: revisions, saved from the MediaWiki API.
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

STRATUM = 'N262'
SOURCE = 'wikisource-lus-mizo-chanchin'
PDF_SHA256 = 'fcd34aa69509c57c110bc99d82a2744e25e35982b06657c201777cfb00bded35'
DUMP_SHA256 = '353faf9760695296505034ccc26dbbf0643866eea572f7a7151d7789b7b26863'
INDEX_URL = 'https://wikisource.org/wiki/Index:Mizo_Chanchin_-_Liangkhaia.pdf'
# 16: contents template; 21, 22: tables whose wikitext does not follow the printed columns; 27, 45 and
# 227-229: near-empty; 28: two-column name list carrying a transcriber's "(?)".
DRAW = (9, 10, 11, 12, 13, 14, 15, 17, 18, 19, 23, 43, 44)
DPI = 300

FIELDS = {
    'stratum': STRATUM,
    'source': SOURCE,
    'collection': 'Rev. Liangkhaia, Mizo Chanchin (Aizawl: L.T.L. Publications, 2002 printing)',
    'language': 'Mizo',
    'script': 'Latn',
    'era': '2002 printing of a history first printed 1938 and 1947',
    'kind': 'Printed Mizo history with prefaces, in Latin script',
    'licence': (
        'Wikisource Index lists CC BY-SA; the rights status of the 2002 printing is unconfirmed. Private '
        'benchmark storage, publish_image=false.'
    ),
    'edition_url': INDEX_URL,
    'publication_city': 'Aizawl',
    'publication_country': 'India',
    'publish_image': False,
    'convention': (
        'All transcribed prose pages among the Proofread pages; table, contents, two-column list and '
        'near-empty pages are excluded. Running heads are kept as transcribed; printed page numbers are not '
        'in the truth. Markup is stripped; paragraphs are not broken at the printed line ends; spelling and '
        'punctuation are as transcribed.'
    ),
    'contamination': (
        'The text is public on wikisource.org, and the book has OCR copies on archive.org and a Scribd '
        'upload, so a web-trained model may have seen it. No CHURRO-DS overlap (N262-churro-audit.json).'
    ),
    'gt_origin': 'external-human-unreviewed',
    'track': 'breadth',
}


def extract_reference(wikitext):
    s = NOINCLUDE_RE.sub('', wikitext)
    s = re.sub(r"''+", '', s)
    if re.search(r'\{\{|\}\}|\{\||\[\[|<|&[a-z#0-9]+;|\(\?\)', s):
        raise ValueError('leftover wiki markup or transcriber query')
    lines = [' '.join(line.split()) for line in s.splitlines()]
    return unicodedata.normalize('NFC', re.sub(r'\n{3,}', '\n\n', '\n'.join(lines)).strip())


def load_pages(dump):
    data = dump.read_bytes()
    if sha256(data).hexdigest() != DUMP_SHA256:
        raise ValueError(f'API dump digest differs: {dump.name}')
    found = json.loads(data)['query']['pages']
    pages = {}
    for page in found.values() if isinstance(found, dict) else found:
        rev = page['revisions'][0]
        body = rev.get('slots', {}).get('main', rev)
        number = int(page['title'].rsplit('/', 1)[1])
        pages[number] = (page['title'], int(rev['revid']), body.get('content', body.get('*')))
    return pages


def stage(dump, pdf_path, output, *, verify=True):
    if sha256(pdf_path.read_bytes()).hexdigest() != PDF_SHA256:
        raise ValueError('source PDF digest differs')
    pages = load_pages(dump)
    staged = []
    with tempfile.TemporaryDirectory(prefix='n262-mizo-') as td:
        for number in DRAW:
            title, revid, wikitext = pages[number]
            if PAGEQUALITY_RE.search(wikitext).group(1) != '3':
                raise ValueError(f'page {number} is not Proofread (level 3)')
            prefix = Path(td) / f'p{number:03d}'
            subprocess.run(['pdftoppm', '-f', str(number), '-l', str(number), '-r', str(DPI), '-gray', '-jpeg',
                            '-jpegopt', 'quality=92', '-singlefile', str(pdf_path), str(prefix)], check=True)
            staged.append(E.StagedPage(f'p{number:03d}', prefix.with_suffix('.jpg').read_bytes(),
                                       extract_reference(wikitext), {
                'source_page': number,
                'item_url': INDEX_URL,
                'reference_url': f'https://wikisource.org/wiki/Special:PermanentLink/{revid}',
                'wikisource_title': title,
                'wikisource_revid': revid,
                'wikisource_quality_level': 3,
                'source_image_sha256': PDF_SHA256,
            }, suffix='.jpg'))
    return E.stage_stratum(output, staged, fields=FIELDS, image_checks={'fmt': 'JPEG', 'min_side': 600},
                           verify=verify)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pdf_path', type=Path)
    parser.add_argument('dump', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--draft', action='store_true', help='Stage before registering the draw pin')
    args = parser.parse_args()
    stage(args.dump, args.pdf_path, args.output, verify=not args.draft)


if __name__ == '__main__':
    main()
