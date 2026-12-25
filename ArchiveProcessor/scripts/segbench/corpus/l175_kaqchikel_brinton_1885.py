#!/usr/bin/env python3
"""Stage 16 proofread Kaqchikel Maya pages of Brinton's "The Annals of the Cakchiquels" (1885).

Source:
  Daniel G. Brinton, ed., *The Annals of the Cakchiquels: The Original Text, with a
  Translation, Notes and Introduction*, Library of Aboriginal American Literature No. VI
  (Philadelphia, 1885). Public domain via Wikimedia Commons
  `File:The Annals of the Cakchiquels.djvu` (Internet Archive `annalsofcakchiqu00darich`).

Language:
  Kaqchikel Maya (Mayan family, ISO 639-3 `cak`, Highland Guatemala; Memorial de Sololá,
  16th-century secular historical chronicle). Preserves Brinton's reproduction of the
  colonial Parra Mayan orthography in canonical Unicode Latin Extended-D:
  tresillo `ꜫ` (U+A72B, *q'*), cuatrillo `Ꜭ`/`ꜭ` (U+A72C/U+A72D, *K'*/*k'*),
  and cuatrillo with comma `ꜯ` (U+A72F, *tz'*).

Selection (16 clean, zero-template, even-numbered Kaqchikel-only pages across the
chronicle, all ProofreadPage quality level 3 on English Wikisource):
  DjVu pp. 74, 78, 80, 86, 90, 92, 94, 96, 102, 108, 110, 112, 116, 120, 130, 150
  (printed pp. 68, 72, 74, 80, 84, 86, 88, 90, 96, 102, 104, 106, 110, 114, 124, 144).
  Odd pages carry the English translation and are excluded.

Mechanical transforms:
  - Strip `<noinclude>` pagequality/running-header chrome (`{{rh|...}}`).
  - Verify zero remaining wiki templates, tags, brackets, or HTML entities.
  - Collapse intra-line whitespace runs and excessive blank lines; preserve paragraph
    breaks verbatim.
  - NFC-normalize. Zero LLM edits to human transcription.
"""

import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata

from PIL import Image

import extension_manifest as E
from extract_wikisource import NOINCLUDE_RE, PAGEQUALITY_RE

STRATUM = 'L175'
SOURCE = 'en-wikisource-kaqchikel-brinton-1885'
DJVU_SHA256 = '155852ababceb86409f040c0b57052ca0f1eb2bd4ea116a0327189393cf640d2'
DUMP_SHA256 = 'bacac0f6d540f387e9f4a5758819c778c8f65edbd4fab91e8150dfa7d15473ce'
COMMONS_URL = 'https://commons.wikimedia.org/wiki/File:The_Annals_of_the_Cakchiquels.djvu'
INDEX_URL = 'https://en.wikisource.org/wiki/Index:The_Annals_of_the_Cakchiquels.djvu'
# 16 even-numbered Kaqchikel-only Proofread (level 3) pages with zero templates/refs/English.
DRAW = (74, 78, 80, 86, 90, 92, 94, 96, 102, 108, 110, 112, 116, 120, 130, 150)

FIELDS = {
    'stratum': STRATUM,
    'source': SOURCE,
    'collection': (
        'Daniel G. Brinton (ed.), The Annals of the Cakchiquels: The Original Text, '
        'with a Translation, Notes and Introduction (Philadelphia, 1885; Library of '
        'Aboriginal American Literature No. VI)'
    ),
    'language': 'Kaqchikel Maya',
    'script': 'Latn',
    'era': '1885 printed edition of 16th-century Highland Maya chronicle',
    'kind': 'Printed indigenous historical chronicle in colonial Parra Latin orthography',
    'licence': (
        'Scan: public domain (published 1885, USA; Internet Archive '
        'annalsofcakchiqu00darich via Wikimedia Commons '
        'File:The_Annals_of_the_Cakchiquels.djvu). Transcription: English Wikisource '
        'contributors (CC BY-SA 4.0).'
    ),
    'licence_permits_images': True,
    'edition_url': INDEX_URL,
    'publication_city': 'Philadelphia',
    'publication_country': 'United States',
    'publish_image': False,
    'convention': (
        'Single-page scan of the even-numbered Kaqchikel Maya text pages from '
        'Brinton (1885); facing odd-numbered English translation pages are excluded. '
        'English Wikisource ProofreadPage quality level 3 diplomatic transcription; '
        'running headers (<noinclude>{{rh|...}}</noinclude>) excluded, paragraph '
        'numbers and breaks preserved verbatim, colonial Parra letters preserved in '
        'canonical Unicode Latin Extended-D (tresillo ꜫ U+A72B, cuatrillo Ꜭ/ꜭ '
        'U+A72C/U+A72D, cuatrillo with comma ꜯ U+A72F), NFC-normalized. Zero LLM '
        'edits applied to human text.'
    ),
    'contamination': (
        'Public 1885 Internet Archive / Wikimedia Commons scan and English Wikisource '
        'ProofreadPage transcription; CHURRO-DS 107-shard audit clean '
        '(L175-churro-audit.json).'
    ),
    'gt_origin': 'external-human-unreviewed',
    'track': 'breadth',
}


def extract_reference(wikitext):
    s = NOINCLUDE_RE.sub('', wikitext)
    if re.search(r'\{\{|\}\}|\{\||\[\[|<|&[a-z#0-9]+;|\^', s):
        raise ValueError(f'leftover wiki markup in: {s[:200]!r}')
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


def render_djvu_page_jpeg(djvu_path, page_number, work_dir):
    tif_path = work_dir / f'p{page_number:03d}.tif'
    subprocess.run(
        ['ddjvu', '-format=tiff', f'-page={page_number}', '-size=1400x2300', str(djvu_path), str(tif_path)],
        check=True,
    )
    with Image.open(tif_path) as im:
        gray = im.convert('L')
        buf = io.BytesIO()
        gray.save(buf, format='JPEG', quality=92, optimize=True)
    return buf.getvalue()


def stage(djvu_path, dump, output, *, verify=True):
    if sha256(djvu_path.read_bytes()).hexdigest() != DJVU_SHA256:
        raise ValueError('source DjVu digest differs')
    pages = load_pages(dump)
    staged = []
    with tempfile.TemporaryDirectory(prefix='l175-kaqchikel-') as td:
        work_dir = Path(td)
        for number in DRAW:
            title, revid, wikitext = pages[number]
            qmatch = PAGEQUALITY_RE.search(wikitext)
            if not qmatch or qmatch.group(1) != '3':
                raise ValueError(f'page {number} is not Proofread (level 3)')
            img_bytes = render_djvu_page_jpeg(djvu_path, number, work_dir)
            text = extract_reference(wikitext)
            staged.append(E.StagedPage(
                f'p{number:03d}',
                img_bytes,
                text,
                {
                    'source_page': number,
                    'printed_page': number - 6,
                    'item_url': f'{COMMONS_URL}?page={number}',
                    'reference_url': f'https://en.wikisource.org/wiki/Special:PermanentLink/{revid}',
                    'wikisource_title': title,
                    'wikisource_revid': revid,
                    'wikisource_quality_level': 3,
                    'source_djvu_sha256': DJVU_SHA256,
                },
                suffix='.jpg',
            ))
    return E.stage_stratum(
        output,
        staged,
        fields=FIELDS,
        image_checks={'fmt': 'JPEG', 'min_side': 600},
        min_pages=10,
        verify=verify,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('djvu_path', type=Path)
    parser.add_argument('dump', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--draft', action='store_true', help='Stage before registering the draw pin')
    args = parser.parse_args()
    stage(args.djvu_path, args.dump, args.output, verify=not args.draft)


if __name__ == '__main__':
    main()
