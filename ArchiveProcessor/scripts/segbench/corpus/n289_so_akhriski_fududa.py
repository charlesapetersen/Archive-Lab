#!/usr/bin/env python3
"""Stage proofread Somali pages of P. Olsson's "Akhriski Fududa" (1909) from Wikisource.

Scarce-material fallback specimen stratum (tier2:so exhausted 3/3 tries, page_floor=1).
Images: pages 2 and 6 of File:Akhriski_Fududa.djvu on Wikimedia Commons (public domain, 1909,
Evangeliska Fosterlandsstiftelsen, Stockholm; source scan gupea.ub.gu.se/handle/2077/30598),
rendered from DjVu via ddjvu and saved as grayscale JPEG (quality=92).
Transcription: the two Proofread (level 3) Page: revisions from multilingual Wikisource
(pages 1, 3, 4, 5 are level 1 unproofread and excluded).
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

STRATUM = 'N289'
SOURCE = 'wikisource-so-akhriski-fududa'
DJVU_SHA256 = 'ab44c888fe9cde3e01c139f63c7696cec0dc5054801c74fe142c2aefc988324f'
DUMP_SHA256 = 'c1a8681b07666bed6076a61903c21d387f313d50ca2f138dff3afc0938f49a76'
INDEX_URL = 'https://wikisource.org/wiki/Index:Akhriski_Fududa.djvu'
# Only pages 2 and 6 are Proofread (level 3). Pages 1, 3, 4, 5 are level 1 (unproofread) and excluded.
DRAW = (2, 6)
DIV_RE = re.compile(r'</?div[^>]*>', re.I)
BR_RE = re.compile(r'<br\s*/?>', re.I)
HEADING_RE = re.compile(r'==\s*(.*?)\s*==', re.S)
CAT_RE = re.compile(r'\[\[Category:[^\]]+\]\]', re.I)
CENTER_TMPL_RE = re.compile(r'\{\{c\|\|([^}]*)\}\}')

FIELDS = {
    'stratum': STRATUM,
    'source': SOURCE,
    'collection': 'P. Olsson, Akhriski Fududa: Läsebok på somali (Stockholm: Evangeliska Fosterlandsstiftelsen, 1909)',
    'language': 'Somali',
    'script': 'Latn',
    'era': '1909 printed Somali primer (pre-1972 Latin orthography)',
    'kind': 'Printed Somali reading primer in early missionary Latin orthography',
    'licence': 'Public domain (published 1909, Sweden); Wikimedia Commons File:Akhriski_Fududa.djvu.',
    'edition_url': INDEX_URL,
    'publication_city': 'Stockholm',
    'publication_country': 'Sweden',
    'publish_image': False,
    'convention': (
        'Scarce-material fallback specimen stratum (tier2:so exhausted 3/3 tries, page_floor=1; '
        'upgradeable if a >=10-page Somali source appears). Includes only the 2 Proofread (level 3) '
        'Page: entries on multilingual Wikisource (p002, p006); level 1 entries (p001, p003-p005) are '
        'excluded. Wiki markup, running header ({{rh|||5}}) and category tags are stripped; centered '
        'section numbers ({{c||10.}}) are kept; paragraphs are preserved verbatim as transcribed. '
        'Known transcription limitation: Olsson\'s 1909 underbar diacritics are omitted on p002 '
        '(which also retains one OCR glyph artifact "walıun" for "wahun") and only partially '
        'preserved on p006 (as ẖ/ṵ/Ḫ). No LLM edits applied to human text.'
    ),
    'contamination': (
        'The 1909 primer is public on wikisource.org and GUPEA (gupea.ub.gu.se/handle/2077/30598), '
        'so a web-trained model may have seen it. No CHURRO-DS overlap (n289-so-akhriski-fududa-churro-audit.json).'
    ),
    'gt_origin': 'external-human-unreviewed',
    'track': 'breadth',
}


def extract_reference(wikitext):
    s = NOINCLUDE_RE.sub('', wikitext)
    s = CAT_RE.sub('', s)
    s = CENTER_TMPL_RE.sub(r'\1', s)
    s = HEADING_RE.sub(r'\1', s)
    s = DIV_RE.sub('', s)
    s = BR_RE.sub('\n', s)
    s = re.sub(r"''+", '', s)
    if re.search(r'\{\{|\}\}|\{\||\[\[|<|&[a-z#0-9]+;', s):
        raise ValueError(f'leftover wiki markup in: {s!r}')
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
    subprocess.run(['ddjvu', '-format=tiff', f'-page={page_number}', str(djvu_path), str(tif_path)],
                   check=True)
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
    with tempfile.TemporaryDirectory(prefix='n289-somali-') as td:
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
                    'item_url': INDEX_URL,
                    'reference_url': f'https://wikisource.org/wiki/Special:PermanentLink/{revid}',
                    'wikisource_title': title,
                    'wikisource_revid': revid,
                    'wikisource_quality_level': 3,
                    'source_image_sha256': DJVU_SHA256,
                },
                suffix='.jpg',
            ))
    return E.stage_stratum(
        output,
        staged,
        fields=FIELDS,
        image_checks={'fmt': 'JPEG', 'min_side': 600},
        min_pages=1,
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
