#!/usr/bin/env python3
"""Stage 33 17c–18c German Fraktur printed book pages from OCR-D/gt_structure_text (1603–1784)."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import unicodedata
import xml.etree.ElementTree as ET

from PIL import Image

import common as C
import extension_manifest as E


STRATUM = 'L68'
REPO = 'OCR-D/gt_structure_text'
REPO_SHA = '379f597a8dada882e6c2e4f509dbf9fdf2ebffa1'
CACHE_ROOT = C.CACHE.parent / 'W52.bench-expand-depth-l68-de-ocrd'
STAGE = CACHE_ROOT / 'staged'
DROP_STEMS = {
    'hohberg_georgica01_1682_0601',  # editorial supplied-text bracket Baͤu[me]n
    'glauber_opera01_1658_0072',     # line-end underscore Ve_
}
EXCLUDED_REGIONS = {
    'TableRegion', 'MathRegion', 'MusicRegion', 'GraphicRegion', 'ChartRegion', 'ChemRegion',
}
FIELDS = {
    'stratum': STRATUM,
    'source': 'ocrd-gt-structure-text-379f597a',
    'collection': 'OCR-D/gt_structure_text — 17c–18c German Fraktur books (DTA / SUB Göttingen / HAB / SBB)',
    'language': 'German',
    'script': 'Latn',
    'era': '1603–1784 (17th–18th-century Baroque & Enlightenment German Fraktur print)',
    'kind': 'Typeset 17c–18c Early Modern German Fraktur printed book pages (15 non-canonical works)',
    'licence': 'CC BY-SA 4.0 (OCR-D / DTA; private storage, publish_image=false)',
    'edition_url': f'https://github.com/{REPO}/tree/{REPO_SHA}',
    'convention': 'Archival RGB TIFF scans converted losslessly to PNG (matching PAGE-XML '
                  'imageWidth/imageHeight pixel-for-pixel) from OCR-D/gt_structure_text at '
                  f'pinned commit {REPO_SHA}. Strictly TextRegion/TextLine/TextEquiv/Unicode '
                  'extracted in ReadingOrder, NFC-normalized (excluding word-level and region-level '
                  'duplicates). Preserves authentic Early Modern German Fraktur orthography and '
                  'literal long-s ſ on every page (8–206 occurrences/page), umlauts/diacritics, and '
                  'combining superscript e (e.g. aͤ, oͤ, uͤ). Selected 33 pure-prose pages across '
                  '15 non-canonical, non-scriptural books (1603–1784) with 0 non-prose regions, '
                  '0 PUA, 0 Latin Extended-D, 0 control chars, 0 brackets, and 0 underscores.',
    'contamination': 'CHURRO-DS cbeaba69 train-00024-of-00101 contains 32/33 exact ocrd/* page '
                     'stems (53 normalized 48-char passage hits; 0/99,491 exact image SHA-256 hits; '
                     '0/77,220 held-out dev/test perceptual matches). Sourced strictly from original '
                     'upstream OCR-D/gt_structure_text deposit, never CHURRO-DS bundle. Exclude '
                     'CHURRO-3B, any CHURRO-DS-trained model, and DTA-trained '
                     'foliokestrel/folio-fraktur-line from scoring on L68. General-model training '
                     'exposure is unknown.',
    'gt_origin': 'external-human-verified',
    'track': 'depth',
}


def _local(tag: str) -> str:
    return tag.rsplit('}', 1)[-1]


def tif_to_png_bytes(tif_path: Path) -> tuple[bytes, tuple[int, int]]:
    with Image.open(tif_path) as im:
        rgb = im.convert('RGB')
        size = rgb.size
        buf = BytesIO()
        rgb.save(buf, format='PNG', optimize=False)
        return buf.getvalue(), size


def read_pair(cache_root: Path, entry: dict) -> E.StagedPage:
    stem = entry['stem']
    tif_path = cache_root / 'tifs' / f'{stem}.tif'
    xml_path = cache_root / 'xml' / f'{stem}.xml'
    tif_bytes = tif_path.read_bytes()
    xml_bytes = xml_path.read_bytes()
    root = ET.fromstring(xml_bytes)
    page_el = [e for e in root.iter() if _local(e.tag) == 'Page']
    if len(page_el) != 1:
        raise ValueError(f'Expected 1 Page element in {stem}.xml, got {len(page_el)}')
    bad_regions = sorted({_local(e.tag) for e in root.iter() if _local(e.tag) in EXCLUDED_REGIONS})
    if bad_regions:
        raise ValueError(f'Unexpected non-prose regions {bad_regions} in {stem}.xml')
    xml_size = (int(page_el[0].attrib['imageWidth']), int(page_el[0].attrib['imageHeight']))
    png_bytes, actual_size = tif_to_png_bytes(tif_path)
    if actual_size != xml_size:
        raise ValueError(f'Image size {actual_size} != XML size {xml_size} on {stem}')
    C.verify_image(png_bytes, fmt='PNG', min_side=1000, portrait=True)
    text = C.page_xml_text(xml_bytes)
    if len(text) < 300:
        raise ValueError(f'Text too short ({len(text)}) on {stem}')
    if 'ſ' not in text:
        raise ValueError(f'Missing literal long-s on {stem}')
    if '_' in text or '[' in text or ']' in text:
        raise ValueError(f'Unexpected editorial marker on {stem}')
    if any(unicodedata.category(c).startswith('C') and c not in '\r\n\t' for c in text):
        raise ValueError(f'Unexpected control or private-use character on {stem}')
    if any(0xA720 <= ord(c) <= 0xA7FF for c in text):
        raise ValueError(f'Unexpected Latin Extended-D codepoint on {stem}')
    year = entry.get('mets', {}).get('date', '')
    return E.StagedPage(
        stem,
        png_bytes,
        text,
        {
            'item_url': f'https://raw.githubusercontent.com/{REPO}/{REPO_SHA}/{entry["tif_relpath"]}',
            'reference_url': f'https://raw.githubusercontent.com/{REPO}/{REPO_SHA}/{entry["xml_relpath"]}',
            'source_tif_sha256': sha256(tif_bytes).hexdigest(),
            'reference_source_sha256': sha256(xml_bytes).hexdigest(),
            'source_image_sha256': sha256(png_bytes).hexdigest(),
            'source_book': entry['book'],
            'source_years': [year] if year else [],
            'source_place': entry.get('mets', {}).get('place', ''),
            'source_title': entry.get('mets', {}).get('title', ''),
        },
        suffix='.png',
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', type=Path, default=STAGE)
    parser.add_argument('--cache', type=Path, default=CACHE_ROOT)
    parser.add_argument('--selection', type=Path, default=CACHE_ROOT / 'selected-pages.json')
    args = parser.parse_args()
    sel = json.loads(args.selection.read_text())
    entries = [p for p in sel['pages'] if p['stem'] not in DROP_STEMS]
    pages = [read_pair(args.cache, entry) for entry in entries]
    E.stage_stratum(
        args.stage,
        pages,
        fields=FIELDS,
        image_checks={'fmt': 'PNG', 'min_side': 1000, 'portrait': True},
        min_pages=33,
    )


if __name__ == '__main__':
    main()
