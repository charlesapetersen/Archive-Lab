#!/usr/bin/env python3
"""Stage the proofed HRELP/SOAS unedited edition of Dawes Notebook B, MS 41645(b)."""

import argparse
from hashlib import sha256
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from bs4 import BeautifulSoup

from extension_manifest import StagedPage, stage_stratum

SITE = 'https://www.williamdawes.org'
INDEX = f'{SITE}/ms/contents.php'
SOURCE = 'soas-dawes-notebook-b'
SELECTED = (2, 3, 4, 7, 8, 9, 10, 11, 12, 13, 16, 17, 19, 21, 24, 25, 26, 27,
            29, 32, 33, 36, 40, 42, 43)
FIELDS = {
    'stratum': 'L88',
    'source': SOURCE,
    'collection': 'William Dawes, Notebook B, SOAS MS 41645(b), 1790–1791',
    'language': 'Dharug (Sydney language) with English',
    'script': 'Latn',
    'era': '1790–1791',
    'kind': 'Handwritten language field notebook',
    'doc_type': 'handwriting',
    'work_url': f'{SITE}/nbabout.html',
    'edition_url': INDEX,
    'licence': 'HRELP/SOAS web edition and photograph rights reserved or unspecified. '
               'SOAS claims copyright in the 2009 companion facsimile. Private evaluation only.',
    'licence_permits_images': False,
    'gt_origin': 'external-human-verified',
    'convention': 'HRELP/SOAS unedited manuscript panel in publisher HTML order. Read cells '
                  'left to right within rows. Include headings, glosses, and '
                  'scribal edits and out-of-flow text in their published sequence. Do not recreate '
                  'position, type style, or crossed-out styling. NFC plain text with whitespace '
                  'regularized and block, row, and explicit line breaks retained. Ignore browser '
                  'navigation and pop-up link metadata. The edition documents limitations in its '
                  'representation of unusual characters and exact layout.',
    'contamination': 'Public unedited HTML; separate regularised facsimile and scholarly '
                     'excerpts. Prominently excerpted pages excluded; see the L88 slice audit.',
}


def read_page(raw, number):
    page_id = f'book-b-page-{number}'
    page = BeautifulSoup(raw, 'html.parser', from_encoding='utf-8')
    edit_links = [parse_qs(urlsplit(link['href']).query) for link in page.select('a[href]')]
    if {'image-id': [page_id], 'edited': ['true']} not in edit_links:
        raise ValueError(f'{page_id}: missing link from unedited to edited view')
    if not page.select_one('link[href$="/styles-unregularized.css"]'):
        raise ValueError(f'{page_id}: missing unregularized stylesheet')

    panel = page.select('#theTranscription > .mssrecto, #theTranscription > .mssverso')
    if len(panel) != 1 or not panel[0].select_one('.foreigntext'):
        raise ValueError(f'{page_id}: missing Sydney-language manuscript panel')
    body = panel[0]
    if body.select_one('.uncleartext, .editorial-note'):
        raise ValueError(f'{page_id}: ambiguous or editorial text in the manuscript panel')
    for element in body.select('tr, div, br'):
        element.insert_after('\n')
    for cell in body.select('td, th'):
        cell.insert_after(' ')
    text = '\n'.join(line for raw_line in body.get_text().splitlines()
                     if (line := ' '.join(raw_line.split())))
    if not text or '\ufffd' in text:
        raise ValueError(f'{page_id}: empty or misdecoded transcription')

    image = page.select_one('#thePageImage[src]')
    if image is None:
        raise ValueError(f'{page_id}: publisher image missing')
    return text, Path(image['src']).name


def draw(intake):
    for number in SELECTED:
        page_id = f'book-b-page-{number}'
        raw = (intake / 'html' / f'{page_id}.html').read_bytes()
        text, basename = read_page(raw, number)
        candidates = [
            path for name in (f'{page_id}_{basename}', basename)
            if (path := intake / 'images-hires' / name).is_file()
        ]
        if len(candidates) != 1:
            raise ValueError(f'{page_id}: expected one matching high-resolution JPEG')
        url = f'{SITE}/ms/msview.php?image-id={page_id}'
        yield StagedPage(page_id, candidates[0].read_bytes(), text, fields={
            'source_page': str(number),
            'item_url': url,
            'reference_url': url,
            'reference_sha256': sha256(raw).hexdigest(),
            'image_url': f'{SITE}/images-hires/{basename}',
        })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--intake', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--verify', action='store_true', help='verify against the reviewed draw pin')
    args = parser.parse_args()
    if args.out.exists():
        parser.error('--out must be a new directory')
    stage_stratum(args.out, draw(args.intake), fields=FIELDS, verify=args.verify)


if __name__ == '__main__':
    main()
