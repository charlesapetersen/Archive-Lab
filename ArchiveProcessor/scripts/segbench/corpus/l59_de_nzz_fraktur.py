#!/usr/bin/env python3
"""Stage 40 German Fraktur newspaper front pages (1870–1935) from the pinned NZZ ground-truth deposit."""
import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
import unicodedata
import xml.etree.ElementTree as ET

from PIL import Image

import common as C
import extension_manifest as E


STRATUM = 'L59'
COMMIT = 'ab3d1e696580a3fde620435c9ddc3f5ef3b11155'
REPO = 'https://github.com/impresso/NZZ-black-letter-ground-truth'
STAGE = C.CACHE.parent / 'W52.bench-expand-depth-nzz'
FIELDS = {
    'stratum': STRATUM,
    'source': 'nzz-black-letter-gt',
    'collection': 'Neue Zürcher Zeitung black-letter front pages (1870–1935, DH2019 ground truth)',
    'language': 'German',
    'script': 'Latn',
    'era': '1870–1935',
    'kind': 'Printed multi-column Fraktur newspaper front pages',
    'licence': 'CC BY-NC 4.0 (impresso / University of Zurich; private storage, publish_image=false)',
    'edition_url': f'{REPO}/tree/{COMMIT}',
    'convention': 'Original full-page grayscale TIFF converted losslessly to PNG. '
                  'Line-level PAGE-XML TextLine/TextEquiv/Unicode in ReadingOrder (never word-level, '
                  'per publisher README warning), NFC. Preserves publisher conventions: long s '
                  'transcribed as s, capital I/J modernized, line-break = transcribed as -, U+00AC (¬) '
                  'end-of-line hyphenation mark kept verbatim, ß preserved, N° transcribed as Nr.',
    'contamination': 'Exclude CHURRO-3B, CHURRO-DS-trained models, and models trained on '
                     'impresso/NZZ-black-letter-ground-truth or Transkribus NZZ black-letter HTR models. '
                     'General-model training exposure is unknown.',
    'gt_origin': 'external-human-verified',
    'track': 'depth',
}


def _local(tag: str) -> str:
    return tag.rsplit('}', 1)[-1]


def read_pair(raw_dir: Path, entry: dict) -> E.StagedPage:
    img_path = raw_dir / entry['img_name']
    xml_path = raw_dir / entry['xml_name']
    xml_bytes = xml_path.read_bytes()
    root = ET.fromstring(xml_bytes)
    page_el = [e for e in root.iter() if _local(e.tag) == 'Page']
    if len(page_el) != 1:
        raise ValueError(f"Expected 1 Page element in {entry['xml_name']}, got {len(page_el)}")
    if any(_local(e.tag) == 'TableRegion' for e in root.iter()):
        raise ValueError(f"Unexpected TableRegion in {entry['xml_name']}")
    xml_size = (int(page_el[0].attrib['imageWidth']), int(page_el[0].attrib['imageHeight']))
    with Image.open(img_path) as im:
        if im.size != xml_size:
            raise ValueError(f"Image size {im.size} != XML size {xml_size} on {entry['key']}")
        if im.mode != 'L':
            raise ValueError(f"Unexpected image mode {im.mode} on {entry['key']}")
        buf = io.BytesIO()
        im.save(buf, format='PNG', optimize=False)
        png_bytes = buf.getvalue()
    if C.verify_image(png_bytes, fmt='PNG', min_side=1000, portrait=True) != xml_size:
        raise ValueError(f"Converted PNG dimensions differ on {entry['key']}")
    text = C.page_xml_text(xml_bytes)
    if any(unicodedata.category(c).startswith('C') and c not in '\r\n\t' for c in text):
        raise ValueError(f"Unexpected control or private-use character on {entry['key']}")
    if sum(unicodedata.name(c, '').startswith('LATIN') for c in text) < 500:
        raise ValueError(f"Insufficient German Latin text on {entry['key']}")
    return E.StagedPage(
        entry['key'],
        png_bytes,
        text,
        {
            'item_url': f"{REPO}/blob/{COMMIT}/img/{entry['img_name']}",
            'reference_url': f"{REPO}/blob/{COMMIT}/xml/NZZ_groundtruth/{entry['xml_name']}",
            'reference_source_sha256': sha256(xml_bytes).hexdigest(),
            'source_image_sha256': sha256(img_path.read_bytes()).hexdigest(),
            'source_year': entry['year'],
            'in_dh2019_test': bool(entry.get('in_dh2019_test', False)),
        },
        suffix='.png',
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', type=Path, default=STAGE)
    parser.add_argument('--raw', type=Path, default=STAGE / 'raw')
    parser.add_argument('--selection', type=Path, default=STAGE / 'selected-40.json')
    args = parser.parse_args()
    meta = json.loads(args.selection.read_text())
    pages = [read_pair(args.raw, entry) for entry in meta]
    E.stage_stratum(args.stage, pages, fields=FIELDS, image_checks={'fmt': 'PNG', 'min_side': 1000, 'portrait': True}, min_pages=40)


if __name__ == '__main__':
    main()
