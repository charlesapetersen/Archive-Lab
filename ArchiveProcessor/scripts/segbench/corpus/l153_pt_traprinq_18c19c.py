#!/usr/bin/env python3
"""Stage 40 18c–19c Portuguese Inquisition manuscript pages from Zenodo 13986218 (TraPrInq Model8)."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import unicodedata
import xml.etree.ElementTree as ET
import zipfile

import common as C
import extension_manifest as E


STRATUM = 'L153'
ZENODO_ID = '13986218'
ZENODO_DOI = '10.5281/zenodo.13986218'
ZIP_FILENAME = 'Training_Set_Model8.zip'
ZIP_MD5 = '747fbc7f76fd5305a558209d49700584'
ZIP_SHA256 = '85258fb63d6f3889f58632c2952b3c81fff660c784aeb4558ef5f15e4e72c0db'
CRITERIA_SHA256 = '7cb6f042ab0b1ea51bae402e76f46e92478657f6a7bacbd620954c976f7a1305'
CACHE_ROOT = C.CACHE.parent / 'W52.bench-expand-depth-pt-18c19c'
ZIP_PATH = CACHE_ROOT / 'zip' / 'content'
SELECTION_PATH = CACHE_ROOT / 'selected-40.json'
STAGE = CACHE_ROOT / 'staged'

FIELDS = {
    'stratum': STRATUM,
    'source': 'traprinq-pt-inquisition-13986218-m8',
    'collection': 'Portuguese Handwriting 16th–19th c. (TraPrInq Inquisition trial manuscripts, Training_Set_Model8, Zenodo 13986218)',
    'language': 'Portuguese',
    'script': 'Latn',
    'era': '1712–1814 (18th–early 19th century Lisbon Inquisition)',
    'kind': 'Handwritten 18c–19c Lisbon Inquisition trial process records (Torre do Tombo, PT-TT-TSO-IL-28)',
    'licence': 'CC BY 4.0 (TraPrInq / NOVA FCSH; private storage, publish_image=false)',
    'edition_url': f'https://zenodo.org/records/{ZENODO_ID}',
    'convention': 'Original full-page RGB JPEG scans of 18th–early 19th century Lisbon Inquisition trial '
                  'manuscripts (Torre do Tombo, PT-TT-TSO-IL-28) drawn from Training_Set_Model8.zip '
                  '(disjoint from L64 Validation_Set_FINAL.zip 1587–1683, 0/40 SHA-256 overlap). '
                  'Line-level PAGE-XML TextLine/TextEquiv/Unicode extracted in ReadingOrder, '
                  'NFC-normalized. Conservative diplomatic transcription per TraPrInq Transcription '
                  'Criteria.pdf: modernized word separation, U+0304 combining macron (and occasional '
                  'U+0305 combining overline) preserved verbatim for abbreviation marks, tironian et '
                  'as e, long s unified to s, c/ç, u/v, and i/j/y preserved as written. Selected 40 '
                  'clean pages across 28 distinct trial documents (10 early 18c 1712–1743, 15 late '
                  '18c 1756–1786, 15 early 19c 1811–1814) with 0 PUA, 0 Latin Extended-D '
                  'abbreviation codepoints, 0 struck/illegible (_), 0 unclear/gap/supplied tags, '
                  'and 0 tables.',
    'contamination': 'Exclude TraPrInq-trained Transkribus HTR models and any model trained on '
                     'Zenodo 13986218. General-model training exposure is unknown.',
    'gt_origin': 'external-human-verified',
    'track': 'depth',
}


def _local(tag: str) -> str:
    return tag.rsplit('}', 1)[-1]


def read_pair(zf: zipfile.ZipFile, entry: dict) -> E.StagedPage:
    img_bytes = zf.read(entry['img_zip'])
    xml_bytes = zf.read(entry['xml_zip'])
    root = ET.fromstring(xml_bytes)
    page_el = [e for e in root.iter() if _local(e.tag) == 'Page']
    if len(page_el) != 1:
        raise ValueError(f"Expected 1 Page element in {entry['xml_zip']}, got {len(page_el)}")
    if any(_local(e.tag) == 'TableRegion' for e in root.iter()):
        raise ValueError(f"Unexpected TableRegion in {entry['xml_zip']}")
    xml_str = xml_bytes.decode('utf-8', errors='replace')
    if any(tok in xml_str for tok in ('unclear', 'gap', 'supplied')):
        raise ValueError(f"Unexpected unclear/gap/supplied tag in {entry['xml_zip']}")
    xml_size = (int(page_el[0].attrib['imageWidth']), int(page_el[0].attrib['imageHeight']))
    actual_size = C.verify_image(img_bytes, fmt='JPEG', min_side=1000, portrait=True)
    if actual_size != xml_size:
        raise ValueError(f"Image size {actual_size} != XML size {xml_size} on {entry['key']}")
    text = C.page_xml_text(xml_bytes)
    if '_' in text:
        raise ValueError(f"Unexpected struck/illegible marker '_' on {entry['key']}")
    if any(unicodedata.category(c).startswith('C') and c not in '\r\n\t' for c in text):
        raise ValueError(f"Unexpected control or private-use character on {entry['key']}")
    if any(0xA720 <= ord(c) <= 0xA7FF for c in text):
        raise ValueError(f"Unexpected Latin Extended-D abbreviation codepoint on {entry['key']}")
    if sum(unicodedata.name(c, '').startswith('LATIN') for c in text) < 200:
        raise ValueError(f"Insufficient Portuguese Latin text on {entry['key']}")
    return E.StagedPage(
        entry['key'],
        img_bytes,
        text,
        {
            'item_url': f'https://zenodo.org/records/{ZENODO_ID}/files/{ZIP_FILENAME}#{entry["img_zip"]}',
            'reference_url': f'https://zenodo.org/records/{ZENODO_ID}/files/{ZIP_FILENAME}#{entry["xml_zip"]}',
            'reference_source_sha256': sha256(xml_bytes).hexdigest(),
            'source_image_sha256': sha256(img_bytes).hexdigest(),
            'doc_key': entry['doc_key'],
            'source_years': entry.get('years', []),
            'archive_zip_md5': ZIP_MD5,
            'archive_zip_sha256': ZIP_SHA256,
            'criteria_pdf_sha256': CRITERIA_SHA256,
        },
        suffix='.jpg',
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', type=Path, default=STAGE)
    parser.add_argument('--zip', type=Path, default=ZIP_PATH)
    parser.add_argument('--selection', type=Path, default=SELECTION_PATH)
    args = parser.parse_args()
    meta = json.loads(args.selection.read_text(encoding='utf-8'))
    with zipfile.ZipFile(args.zip) as zf:
        pages = [read_pair(zf, entry) for entry in meta]
    E.stage_stratum(
        args.stage,
        pages,
        fields=FIELDS,
        image_checks={'fmt': 'JPEG', 'min_side': 1000, 'portrait': True},
        min_pages=40,
    )


if __name__ == '__main__':
    main()
