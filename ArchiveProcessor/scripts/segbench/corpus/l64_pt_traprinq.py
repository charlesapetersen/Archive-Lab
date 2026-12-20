#!/usr/bin/env python3
"""Stage 40 16c–17c Portuguese Inquisition manuscript pages from Zenodo 13986218 (TraPrInq)."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import unicodedata
import xml.etree.ElementTree as ET

import common as C
import extension_manifest as E


STRATUM = 'L64'
ZENODO_ID = '13986218'
ZENODO_DOI = '10.5281/zenodo.13986218'
ZIP_FILENAME = 'Validation_Set_FINAL.zip'
ZIP_MD5 = 'e220fef22d0923b0e1d97b109ca6d7f7'
ZIP_SHA256 = '20819a194c974e619f97bdb6397da46bf4bc1d24fb1fbb657bfdfd2da5248e79'
CRITERIA_SHA256 = '7cb6f042ab0b1ea51bae402e76f46e92478657f6a7bacbd620954c976f7a1305'
RAW_ROOT = C.CACHE.parent / 'W52.bench-expand-depth-pt-traprinq' / '1499414' / 'TRAINING_VALIDATION_SET_TraPrInq_Portuguese_Handwriting_16th-19th_c_'
STAGE = C.CACHE.parent / 'W52.bench-expand-depth-pt-traprinq' / 'staged'
FIELDS = {
    'stratum': STRATUM,
    'source': 'traprinq-pt-inquisition-13986218',
    'collection': 'Portuguese Handwriting 16th–19th c. (TraPrInq Inquisition trial manuscripts, Zenodo 13986218)',
    'language': 'Portuguese',
    'script': 'Latn',
    'era': '1587–1683 (16th–17th century Lisbon Inquisition)',
    'kind': 'Handwritten 16c–17c Lisbon Inquisition trial process records (Torre do Tombo, PT-TT-TSO-IL-28)',
    'licence': 'CC BY 4.0 (TraPrInq / NOVA FCSH; private storage, publish_image=false)',
    'edition_url': f'https://zenodo.org/records/{ZENODO_ID}',
    'convention': 'Original full-page RGB JPEG scans of 16th–17th century Lisbon Inquisition trial '
                  'manuscripts (Torre do Tombo, PT-TT-TSO-IL-28). Line-level PAGE-XML '
                  'TextLine/TextEquiv/Unicode extracted in ReadingOrder, NFC-normalized. '
                  'Conservative diplomatic transcription per TraPrInq Transcription Criteria.pdf: '
                  'modernized word separation, U+0304 combining macron (and occasional intrusive '
                  'U+0305 combining overline) preserved verbatim for abbreviation marks, tironian '
                  'et as e, long s unified to s, c/ç, u/v, and i/j/y preserved as written. '
                  'Selected 40 clean 16c–17c pages with 0 PUA, 0 Latin Extended-D abbreviation '
                  'codepoints, 0 struck/illegible (_), 0 unclear/gap/supplied tags, and 0 tables.',
    'contamination': 'Exclude TraPrInq-trained Transkribus HTR models and any model trained on '
                     'Zenodo 13986218. General-model training exposure is unknown.',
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
            'item_url': f'https://zenodo.org/records/{ZENODO_ID}/files/{ZIP_FILENAME}#{entry["img_name"]}',
            'reference_url': f'https://zenodo.org/records/{ZENODO_ID}/files/{ZIP_FILENAME}#page/{entry["xml_name"]}',
            'reference_source_sha256': sha256(xml_bytes).hexdigest(),
            'source_image_sha256': sha256(img_bytes).hexdigest(),
            'doc_key': entry['doc_key'],
            'explicit_16_17': bool(entry.get('explicit_16_17', False)),
            'source_years': entry.get('years', []),
            'source_port_years': entry.get('port_years', []),
            'archive_zip_md5': ZIP_MD5,
            'archive_zip_sha256': ZIP_SHA256,
            'criteria_pdf_sha256': CRITERIA_SHA256,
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
