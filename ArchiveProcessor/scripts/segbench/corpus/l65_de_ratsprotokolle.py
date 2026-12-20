#!/usr/bin/env python3
"""Stage 40 17c Early Modern German Kanzleikurrent pages from Zenodo 1297399 (READ ICFHR 2016 Ratsprotokolle)."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import unicodedata
import xml.etree.ElementTree as ET

import common as C
import extension_manifest as E


STRATUM = 'L65'
ZENODO_ID = '1297399'
ZENODO_DOI = '10.5281/zenodo.1297399'
ARCHIVE_FILENAME = 'Test-ICFHR-2016.tgz'
ARCHIVE_MD5 = '894063b8abbe2f671dbb07a144738300'
ARCHIVE_SHA256 = '824da1bad46befa8c5cb4ffbc459bdbb5a6ee0ac1638e62f932af1b284e225b1'
RAW_ROOT = C.CACHE.parent / 'W52.bench-expand-depth-icfhr2016-test' / 'raw' / 'Test-ICFHR-2016'
STAGE = C.CACHE.parent / 'W52.bench-expand-depth-icfhr2016-test' / 'staged'
FIELDS = {
    'stratum': STRATUM,
    'source': 'read-icfhr2016-ratsprotokolle-1297399',
    'collection': 'HTR Dataset ICFHR 2016 — Ratsprotokolle Bozen/Bolzano (READ Project, Zenodo 1297399)',
    'language': 'German',
    'script': 'Latn',
    'era': '1620–1621 (17th-century Early Modern German council minutes)',
    'kind': 'Handwritten 17c Early Modern German Kanzleischrift / early Kurrent council minutes (Stadtarchiv Bozen / Bolzano)',
    'licence': 'CC BY 4.0 (EU H2020 READ Project; private storage, publish_image=false)',
    'edition_url': f'https://zenodo.org/records/{ZENODO_ID}',
    'convention': 'Original full-page portrait RGB JPEG scans (min side 2,274–2,488 px) of '
                  '17th-century Bozen/Bolzano Ratsprotokolle council minutes from the official '
                  'ICFHR 2016 READ Project test split (Test-ICFHR-2016.tgz). Line-level PAGE-XML '
                  'TextLine/TextEquiv/Unicode extracted in ReadingOrder, NFC-normalized. '
                  'Diplomatic Early Modern German transcription preserving original orthography, '
                  'u-bogen/macron (ū, ō, ȳ, ā, ē, U+0304), trema (ÿ, ä, ö, ü), and line-end '
                  'continuation sign (¬, U+00AC). Selected 40 clean pages with 0 PUA, 0 Latin '
                  'Extended-D, 0 unclear/gap/supplied tags, 0 brackets, 0 underscores, and 0 tables.',
    'contamination': 'Exclude READ/Transkribus models trained on ICFHR 2016 Ratsprotokolle and '
                     'any model trained on Zenodo 1297399. General-model training exposure is unknown.',
    'gt_origin': 'external-human-verified',
    'track': 'depth',
}


def _local(tag: str) -> str:
    return tag.rsplit('}', 1)[-1]


def read_pair(raw_dir: Path, entry: dict) -> E.StagedPage:
    img_path = raw_dir / entry['img_name']
    xml_path = raw_dir / 'page' / entry['xml_name']
    img_bytes = img_path.read_bytes()
    xml_bytes = xml_path.read_bytes()
    root = ET.fromstring(xml_bytes)
    page_el = [e for e in root.iter() if _local(e.tag) == 'Page']
    if len(page_el) != 1:
        raise ValueError(f"Expected 1 Page element in {entry['xml_name']}, got {len(page_el)}")
    if any(_local(e.tag) == 'TableRegion' for e in root.iter()):
        raise ValueError(f"Unexpected TableRegion in {entry['xml_name']}")
    xml_size = (int(page_el[0].attrib['imageWidth']), int(page_el[0].attrib['imageHeight']))
    actual_size = C.verify_image(img_bytes, fmt='JPEG', min_side=1000, portrait=True)
    if actual_size != xml_size:
        raise ValueError(f"Image size {actual_size} != XML size {xml_size} on {entry['key']}")
    text = C.page_xml_text(xml_bytes)
    if '_' in text or '[' in text or ']' in text:
        raise ValueError(f"Unexpected marker on {entry['key']}")
    if any(unicodedata.category(c).startswith('C') and c not in '\r\n\t' for c in text):
        raise ValueError(f"Unexpected control or private-use character on {entry['key']}")
    if any(0xA720 <= ord(c) <= 0xA7FF for c in text):
        raise ValueError(f"Unexpected Latin Extended-D abbreviation codepoint on {entry['key']}")
    if sum(unicodedata.name(c, '').startswith('LATIN') for c in text) < 200:
        raise ValueError(f"Insufficient German Latin text on {entry['key']}")
    return E.StagedPage(
        entry['key'],
        img_bytes,
        text,
        {
            'item_url': f'https://zenodo.org/records/{ZENODO_ID}/files/{ARCHIVE_FILENAME}#{entry["img_name"]}',
            'reference_url': f'https://zenodo.org/records/{ZENODO_ID}/files/{ARCHIVE_FILENAME}#page/{entry["xml_name"]}',
            'reference_source_sha256': sha256(xml_bytes).hexdigest(),
            'source_image_sha256': sha256(img_bytes).hexdigest(),
            'source_years': entry.get('years', []),
            'archive_md5': ARCHIVE_MD5,
            'archive_sha256': ARCHIVE_SHA256,
        },
        suffix='.jpg',
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', type=Path, default=STAGE)
    parser.add_argument('--raw', type=Path, default=RAW_ROOT)
    parser.add_argument('--selection', type=Path, default=STAGE.parent / 'selected-40.json')
    args = parser.parse_args()
    meta = json.loads(args.selection.read_text())
    pages = [read_pair(args.raw, entry) for entry in meta]
    E.stage_stratum(
        args.stage,
        pages,
        fields=FIELDS,
        image_checks={'fmt': 'JPEG', 'min_side': 1000, 'portrait': True},
        min_pages=40,
    )


if __name__ == '__main__':
    main()
