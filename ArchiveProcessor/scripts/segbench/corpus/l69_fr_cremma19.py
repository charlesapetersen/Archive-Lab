#!/usr/bin/env python3
"""Stage 24 19c French cursive manuscript pages from HTR-United/CREMMA-MSS-19."""
import argparse
from hashlib import sha256
from pathlib import Path
import unicodedata
import urllib.parse
import xml.etree.ElementTree as ET

from PIL import Image

import common as C
import extension_manifest as E


STRATUM = 'L69'
REPO = 'HTR-United/CREMMA-MSS-19'
REPO_SHA = 'd8f466de72561cd989f957d75a6743c5d8f0a262'
CACHE_ROOT = C.CACHE.parent / 'W52.bench-expand-depth-l69-fr-cremma19'
RAW_DIR = CACHE_ROOT / 'raw'
STAGE = CACHE_ROOT / 'staged'

KEEP_STEMS = [
    ('administratif-procès-louise-michel', 'img142', 'jpg'),
    ('lettre-boudreau-tessier', '01R_P1S3SS1P019_006', 'jpg'),
    ('lettre-soeur-marie', '01R_P1S3SS2P118_001', 'jpg'),
    ('lettres-veuillot', 'f14', 'jpeg'),
    ('lettres-veuillot', 'f34', 'jpeg'),
    ('lettres-veuillot', 'f37', 'jpeg'),
    ('lettres-veuillot', 'f204', 'jpeg'),
    ('lettres-veuillot', 'f368', 'jpeg'),
    ('lettres-veuillot', 'f420', 'jpeg'),
    ('manuscrits-rviven', 'f28', 'jpeg'),
    ('manuscrits-rviven', 'f30', 'jpeg'),
    ('manuscrits-rviven', 'f36', 'jpeg'),
    ('poemes-louise-trudelle', '01R_P1S8P1_003', 'jpg'),
    ('poemes-louise-trudelle', '01R_P1S8P1_004', 'jpg'),
    ('poemes-louise-trudelle', '01R_P1S8P1_008', 'jpg'),
    ('poemes-louise-trudelle', '01R_P1S8P1_009', 'jpg'),
    ('poemes-louise-trudelle', '01R_P1S8P1_012', 'jpg'),
    ('poemes-louise-trudelle', '01R_P1S8P1_013', 'jpg'),
    ('poemes-louise-trudelle', '01R_P1S8P1_014', 'jpg'),
    ('poemes-louise-trudelle', '01R_P1S8P1_025', 'jpg'),
    ('poemes-louise-trudelle', '01R_P1S8P1_046', 'jpg'),
    ('poemes-louise-trudelle', '01R_P1S8P1_047', 'jpg'),
    ('poemes-louise-trudelle', '01R_P1S8P1_048', 'jpg'),
    ('poemes-louise-trudelle', '01R_P1S8P1_049', 'jpg'),
]

SLUG_MAP = {
    'administratif-procès-louise-michel': 'louise-michel',
    'lettre-boudreau-tessier': 'boudreau-tessier',
    'lettre-soeur-marie': 'soeur-marie',
    'lettres-veuillot': 'veuillot',
    'manuscrits-rviven': 'rviven',
    'poemes-louise-trudelle': 'trudelle',
}

KEEP_ZONES = {'MainZone', 'MarginTextZone'}

FIELDS = {
    'stratum': STRATUM,
    'source': 'htr-united-cremma-mss-19-d8f466de',
    'collection': 'HTR-United/CREMMA-MSS-19 — 19c French cursive manuscripts (6 non-canonical hands)',
    'language': 'French',
    'script': 'Latn',
    'era': '1800–1899 (19th-century French cursive correspondence, trial archives & literary manuscripts)',
    'kind': 'Handwritten 19c French cursive manuscripts across 6 distinct non-canonical collections',
    'licence': 'CC BY 4.0 (CREMMA / HTR-United; private storage, publish_image=false)',
    'edition_url': f'https://github.com/{REPO}/tree/{REPO_SHA}',
    'convention': 'Original archival JPEG bytes preserved untouched from HTR-United/CREMMA-MSS-19 '
                  f'at pinned commit {REPO_SHA}. Strictly MainZone and MarginTextZone (MainZone '
                  'ordered before MarginTextZone) TextLine/String/@CONTENT extracted from SegmOnto '
                  'ALTO-XML (excluding NumberingZone, StampZone, StampZone:curatorial, '
                  'QuireMarksZone, GraphicZone), NFC-normalized. Selected 24 clean pages across '
                  '6 non-canonical collections (excluding canonical Sand, Verne, Zola folders and '
                  'all pages containing editorial brackets/angle brackets/underscores/superscript '
                  'carets ^). 0 PUA, 0 Latin Extended-D, 0 control chars.',
    'contamination': 'CHURRO-DS cbeaba69 train-00054-of-00101 contains 67 cremma-mss-19/* metadata '
                     'identifier hits and 23/24 exact image_byte_sha256 hits (0 passage hits, '
                     '0/276 intra-draw matches with 0 borderline, 0 manifest duplicates, 0/56,160 '
                     'held-out dev/test perceptual matches with 1 borderline). Sourced strictly '
                     'from original upstream HTR-United/CREMMA-MSS-19 deposit, never CHURRO-DS '
                     'bundle. Exclude CHURRO-3B and any CHURRO-DS-trained or CREMMA-MSS-19-trained '
                     'models from scoring on L69. General-model training exposure is unknown.',
    'gt_origin': 'external-human-verified',
    'track': 'depth',
}


def _local(tag: str) -> str:
    return tag.rsplit('}', 1)[-1]


def extract_alto_text(xml_bytes: bytes) -> tuple[str, tuple[int, int], int]:
    root = ET.fromstring(xml_bytes)
    pages = [e for e in root.iter() if _local(e.tag) == 'Page']
    if len(pages) != 1:
        raise ValueError(f'Expected 1 Page element, got {len(pages)}')
    xml_size = (int(pages[0].attrib['WIDTH']), int(pages[0].attrib['HEIGHT']))
    tag_map = {
        e.attrib['ID']: e.attrib.get('LABEL', '')
        for e in root.iter()
        if _local(e.tag) == 'OtherTag'
    }
    main_lines: list[str] = []
    margin_lines: list[str] = []
    for tb in [e for e in root.iter() if _local(e.tag) == 'TextBlock']:
        label = tag_map.get(tb.attrib.get('TAGREFS', ''), '')
        if label not in KEEP_ZONES:
            continue
        target = main_lines if label == 'MainZone' else margin_lines
        for tl in [e for e in tb if _local(e.tag) == 'TextLine']:
            parts = [
                s.attrib.get('CONTENT', '')
                for s in tl
                if _local(s.tag) == 'String'
            ]
            line = ' '.join(p for p in parts if p).strip()
            if line:
                target.append(line)
    all_lines = main_lines + margin_lines
    text = unicodedata.normalize('NFC', '\n'.join(all_lines))
    return text, xml_size, len(all_lines)


def read_pair(raw_dir: Path, folder: str, stem: str, ext: str) -> E.StagedPage:
    img_path = raw_dir / f'{folder}__{stem}.{ext}'
    xml_path = raw_dir / f'{folder}__{stem}.xml'
    img_bytes = img_path.read_bytes()
    xml_bytes = xml_path.read_bytes()
    text, xml_size, line_count = extract_alto_text(xml_bytes)
    with Image.open(img_path) as im:
        actual_size = im.size
        if im.getexif().get(274, 1) not in (1, None):
            raise ValueError(f'Unexpected EXIF orientation on {img_path.name}')
    if actual_size != xml_size:
        raise ValueError(f'Image size {actual_size} != XML size {xml_size} on {img_path.name}')
    C.verify_image(img_bytes, fmt='JPEG', min_side=960)
    if len(text) < 250:
        raise ValueError(f'Text too short ({len(text)}) on {img_path.name}')
    if any(ch in text for ch in '[]_<>^'):
        raise ValueError(f'Unexpected editorial marker on {img_path.name}')
    if any(unicodedata.category(c).startswith('C') and c not in '\r\n\t' for c in text):
        raise ValueError(f'Unexpected control or PUA character on {img_path.name}')
    if any(0xA720 <= ord(c) <= 0xA7FF for c in text):
        raise ValueError(f'Unexpected Latin Extended-D codepoint on {img_path.name}')
    slug = f'{SLUG_MAP[folder]}-{stem}'
    folder_enc = urllib.parse.quote(folder)
    return E.StagedPage(
        slug,
        img_bytes,
        text,
        {
            'item_url': f'https://raw.githubusercontent.com/{REPO}/{REPO_SHA}/data/{folder_enc}/{stem}.{ext}',
            'reference_url': f'https://raw.githubusercontent.com/{REPO}/{REPO_SHA}/data/{folder_enc}/{stem}.xml',
            'reference_source_sha256': sha256(xml_bytes).hexdigest(),
            'source_image_sha256': sha256(img_bytes).hexdigest(),
            'source_collection': folder,
            'line_count': line_count,
        },
        suffix='.jpg',
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw', type=Path, default=RAW_DIR)
    parser.add_argument('--stage', type=Path, default=STAGE)
    args = parser.parse_args()
    pages = [read_pair(args.raw, folder, stem, ext) for folder, stem, ext in KEEP_STEMS]
    E.stage_stratum(
        args.stage,
        pages,
        fields=FIELDS,
        image_checks={'fmt': 'JPEG', 'min_side': 960},
        min_pages=24,
    )


if __name__ == '__main__':
    main()
