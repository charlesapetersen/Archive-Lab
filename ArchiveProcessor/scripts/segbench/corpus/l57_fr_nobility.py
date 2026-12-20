#!/usr/bin/env python3
"""Stage early modern French marriage records from the pinned HisMoDoc deposit."""
import argparse
from hashlib import sha256
from pathlib import Path
import unicodedata
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import common as C
import extension_manifest as E


STRATUM = 'L57'
COMMIT = '70b06f4e83501a8b33bfec3059254b29b42d5891'
ARCHIVE_SHA256 = '8d66552997edef7761cdeb32ee8506c03215af7f01f80518f114f85fb60ee6ec'
STAGE = C.CACHE.parent / 'W52.bench-expand-depth-l57-fr-nobility'
REPO = 'https://github.com/HisMoDoc-HTR/TitresNobiliaires_17_18'
DEPOSIT = 'nobility_htr_datasets/de_Larrard'
ALTO = {'a': 'http://www.loc.gov/standards/alto/ns-v4#'}
FIELDS = {
    'stratum': STRATUM,
    'source': 'hismodoc-m451-larrard',
    'collection': 'Archives nationales M//451, dossier XV, de Larrard family marriage records',
    'language': 'French',
    'script': 'Latn',
    'era': '1688–1741',
    'kind': 'Handwritten early modern archival marriage records',
    'licence': 'Licence Ouverte / Etalab 2.0 (publisher images and transcriptions)',
    'edition_url': f'{REPO}/tree/{COMMIT}/{DEPOSIT}',
    'convention': 'Original full-page JPEG. ALTO v4 blocks and lines in publisher order, NFC. '
                  'Publisher expands abbreviations and retains original spelling.',
    'contamination': 'Exclude CHURRO-3B, CHURRO-DS-trained models, and models trained on '
                     'HisMoDoc TitresNobiliaires_17_18 or the same archival images/transcriptions. '
                     'General-model training exposure is unknown.',
    'gt_origin': 'external-human-verified',
    'track': 'depth',
}


def read_pair(archive, number):
    prefix = f'TitresNobiliaires_17_18-{COMMIT}/{DEPOSIT}/page_{number}'
    image = archive.read(prefix + '.jpg')
    xml = archive.read(prefix + '.xml')
    root = ET.fromstring(xml)
    page, = root.findall('.//a:Page', ALTO)
    image_name = root.findtext('.//a:sourceImageInformation/a:fileName', namespaces=ALTO)
    if image_name != f'page_{number}.jpg':
        raise ValueError(f'ALTO image filename differs on page {number}')
    size = (int(page.attrib['WIDTH']), int(page.attrib['HEIGHT']))
    if C.verify_image(image, min_side=650, portrait=True) != size:
        raise ValueError(f'ALTO image dimensions differ on page {number}')
    if page.findall('.//a:TextBlock/a:TextBlock', ALTO):
        raise ValueError(f'Unexpected nested ALTO text blocks on page {number}')
    text = C.alto_text(xml)
    if any(unicodedata.category(char).startswith('C') and char not in '\r\n\t' for char in text):
        raise ValueError(f'Unexpected control or private-use character on page {number}')
    if sum(unicodedata.name(char, '').startswith('LATIN') for char in text) < 80:
        raise ValueError(f'Insufficient original-script text on page {number}')
    item_url = f'{REPO}/blob/{COMMIT}/{DEPOSIT}/page_{number}'
    return E.StagedPage(f'p{number:03d}', image, text, {
        'item_url': item_url + '.jpg',
        'reference_url': item_url + '.xml',
        'reference_source_sha256': sha256(xml).hexdigest(),
        'source_page': number,
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, default=STAGE / COMMIT)
    parser.add_argument('--stage', type=Path, default=STAGE)
    args = parser.parse_args()
    if C.sha256(args.archive) != ARCHIVE_SHA256:
        raise ValueError('Archive bytes differ from the pinned HisMoDoc snapshot')
    with ZipFile(args.archive) as archive:
        # The deposit identifies pages 1–2 and 43–44 as front/back matter.
        pages = [read_pair(archive, number) for number in range(3, 43)]
    E.stage_stratum(args.stage, pages, fields=FIELDS, min_pages=40)


if __name__ == '__main__':
    main()
