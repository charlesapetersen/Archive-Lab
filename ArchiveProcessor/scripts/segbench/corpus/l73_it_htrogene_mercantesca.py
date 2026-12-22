#!/usr/bin/env python3
"""Stage 34 15c Italian vernacular manuscript pages from HTRogene/italian."""
import argparse
from hashlib import sha256
from pathlib import Path
import unicodedata
import urllib.parse
import xml.etree.ElementTree as ET

from PIL import Image

import common as C
import extension_manifest as E


STRATUM = 'L73'
REPO = 'HTRogene/italian'
REPO_SHA = '617dd9f2c653795545ac735a755aa63f151ce24d'
CACHE_ROOT = C.CACHE.parent / 'W52.bench-expand-depth-l73-it-htrogene'
DEFAULT_REPO = C.CACHE.parent / 'W52.bench-expand-depth-l72' / 'htrogene-italian'
STAGE = CACHE_ROOT / 'staged'

KEEP_STEMS = [
    ('cambridge-harvard-typ-316', 'seq-11', 'jpg'),
    ('cambridge-harvard-typ-316', 'seq-13', 'jpg'),
    ('cambridge-harvard-typ-316', 'seq-14', 'jpg'),
    ('cambridge-harvard-typ-316', 'seq-15', 'jpg'),
    ('cambridge-harvard-typ-316', 'seq-16', 'jpg'),
    ('cambridge-harvard-typ-316', 'seq-7', 'jpg'),
    ('cambridge-harvard-typ-316', 'seq-8', 'jpg'),
    ('cambridge-harvard-typ-316', 'seq-9', 'jpg'),
    ('oxford-bodleian-canon-ital-260', 'fol-1r', 'jpg'),
    ('oxford-bodleian-canon-ital-260', 'fol-1v', 'jpg'),
    ('oxford-bodleian-canon-ital-260', 'fol-2r', 'jpg'),
    ('oxford-bodleian-canon-ital-260', 'fol-2v', 'jpg'),
    ('oxford-bodleian-canon-ital-260', 'fol-3r', 'jpg'),
    ('oxford-bodleian-canon-ital-260', 'fol-3v', 'jpg'),
    ('oxford-bodleian-canon-ital-260', 'fol-4r', 'jpg'),
    ('oxford-bodleian-canon-ital-260', 'fol-4v', 'jpg'),
    ('oxford-bodleian-canon-ital-260', 'fol-5r', 'jpg'),
    ('oxford-bodleian-canon-ital-260', 'fol-5v', 'jpg'),
    ('oxford-bodleian-digby-94', '1r', 'jpg'),
    ('oxford-bodleian-digby-94', '1v', 'jpg'),
    ('oxford-bodleian-digby-94', '2r', 'jpg'),
    ('oxford-bodleian-digby-94', '2v', 'jpg'),
    ('oxford-bodleian-digby-94', '3r', 'jpg'),
    ('oxford-bodleian-digby-94', '4r', 'jpg'),
    ('oxford-bodleian-digby-94', '4v', 'jpg'),
    ('oxford-bodleian-digby-94', '5r', 'jpg'),
    ('oxford-bodleian-digby-94', '5v', 'jpg'),
    ('rouen-leber-1158', '27', 'jpg'),
    ('rouen-leber-1158', '30', 'jpg'),
    ('rouen-leber-1158', '32', 'jpg'),
    ('firenze-bncf-palatino-343', 'Palatino 343_0127', 'jpg'),
    ('firenze-bncf-palatino-343', 'Palatino 343_0128', 'jpg'),
    ('firenze-bncf-palatino-343', 'Palatino 343_0129', 'jpg'),
    ('firenze-bncf-palatino-343', 'Palatino 343_0130', 'jpg'),
]

SLUG_MAP = {
    'cambridge-harvard-typ-316': 'harvard-typ316',
    'oxford-bodleian-canon-ital-260': 'bodl-canon260',
    'oxford-bodleian-digby-94': 'bodl-digby94',
    'rouen-leber-1158': 'rouen-leber1158',
    'firenze-bncf-palatino-343': 'bncf-pal343',
}

FIELDS = {
    'stratum': STRATUM,
    'source': 'htrogene-italian-617dd9f2',
    'collection': 'HTRogene/italian — 15c Italian vernacular treatises, chronicle & narrative MSS (5 non-canonical codices)',
    'language': 'Italian',
    'script': 'Latn',
    'era': '1400–1499 (15th-century Italian vernacular mercantesca / semi-humanistic & narrative manuscripts)',
    'kind': 'Handwritten 15c Italian vernacular treatises (surveying, medicine, perspective), chronicle (Bruni, De bello punico), and narrative verse',
    'licence': 'CC BY 4.0 (Biblissima+ HTRogène; Alba & Rubin, Zenodo 10.5281/zenodo.8272728; private storage, publish_image=false)',
    'edition_url': f'https://github.com/{REPO}/tree/{REPO_SHA}',
    'convention': 'Original archival JPEG bytes preserved untouched from HTRogene/italian '
                  f'at pinned commit {REPO_SHA}. Strictly MainZone (sorted left-to-right by HPOS) '
                  'TextLine/String/@CONTENT extracted from SegmOnto ALTO-XML .chocomufin.xml '
                  '(excluding NumberingZone, MarginTextZone, RunningTitleZone, DropCapitalZone, '
                  'GraphicZone, StampZone, DigitizationArtefactZone), NFC-normalized. '
                  'Follows upstream chocomufin normalization (s-long -> s, v -> u, j -> i, '
                  'comma -> period, semicolon/question -> colon) while preserving diplomatic '
                  'medieval abbreviations (e.g. combining tildes, ꝑ, ⁊, superscripts). '
                  'Selected 34 clean pages across 5 non-canonical 15c codices (excluding canonical '
                  'Petrarch bnF it. 1019, 16c epistolary BnF it. 1729, and all 11 candidate pages '
                  'containing PUA U+F1AC). 0 PUA, 0 editorial markers, 0 control chars.',
    'contamination': 'CHURRO-DS cbeaba69 streaming audit (107 shards / 99,491 rows, 480 Italian '
                     'records, peak RSS 2,997.56 MB, --require-heldout-perceptual): 0 metadata '
                     'identifier hits, 83 generic text_identifier_hits, 0/1,871 passage anchor '
                     'hits, 0/99,491 exact image_byte_sha256 hits, 0/561 intra-draw matches (14 '
                     'borderline), 0 manifest duplicates, and 0/79,560 held-out dev/test perceptual '
                     'matches (1 borderline). Not in CHURRO-DS; all evaluated models (including '
                     'CHURRO-3B) are eligible. Exclude any HTRogene/italian-trained model if tested. '
                     'General-model training exposure is unknown.',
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
    xml_size = (int(float(pages[0].attrib['WIDTH'])), int(float(pages[0].attrib['HEIGHT'])))
    tag_map = {
        e.attrib['ID']: e.attrib.get('LABEL', '')
        for e in root.iter()
        if _local(e.tag) == 'OtherTag'
    }
    main_blocks = []
    for tb in [e for e in root.iter() if _local(e.tag) == 'TextBlock']:
        label = tag_map.get(tb.attrib.get('TAGREFS', ''), '')
        if label.startswith('MainZone'):
            main_blocks.append((float(tb.attrib.get('HPOS', 0)), tb))
    main_blocks.sort(key=lambda pair: pair[0])
    lines: list[str] = []
    for _, tb in main_blocks:
        for tl in [e for e in tb if _local(e.tag) == 'TextLine']:
            parts = [
                s.attrib.get('CONTENT', '')
                for s in tl
                if _local(s.tag) == 'String'
            ]
            line = ' '.join(p for p in parts if p).strip()
            if line:
                lines.append(line)
    text = unicodedata.normalize('NFC', '\n'.join(lines))
    return text, xml_size, len(lines)


def read_pair(repo_dir: Path, folder: str, stem: str, ext: str) -> E.StagedPage:
    img_path = repo_dir / 'data' / folder / f'{stem}.{ext}'
    xml_path = repo_dir / 'data' / folder / f'{stem}.chocomufin.xml'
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
    if line_count < 5 or len(text) < 150:
        raise ValueError(f'Too short (lines={line_count}, chars={len(text)}) on {img_path.name}')
    if any(ch in text for ch in '[]_<>^⟦⟧'):
        raise ValueError(f'Unexpected editorial marker on {img_path.name}')
    if any(unicodedata.category(c).startswith('C') and c not in '\r\n\t' for c in text):
        raise ValueError(f'Unexpected control or PUA character on {img_path.name}')
    if any(0xE000 <= ord(c) <= 0xF8FF or ord(c) >= 0xF0000 for c in text):
        raise ValueError(f'Unexpected PUA character on {img_path.name}')
    safe_stem = stem.replace(' ', '_')
    slug = f'{SLUG_MAP[folder]}-{safe_stem}'
    folder_enc = urllib.parse.quote(folder)
    stem_enc = urllib.parse.quote(stem)
    return E.StagedPage(
        slug,
        img_bytes,
        text,
        {
            'item_url': f'https://raw.githubusercontent.com/{REPO}/{REPO_SHA}/data/{folder_enc}/{stem_enc}.{ext}',
            'reference_url': f'https://raw.githubusercontent.com/{REPO}/{REPO_SHA}/data/{folder_enc}/{stem_enc}.chocomufin.xml',
            'reference_source_sha256': sha256(xml_bytes).hexdigest(),
            'source_image_sha256': sha256(img_bytes).hexdigest(),
            'source_collection': folder,
            'line_count': line_count,
        },
        suffix='.jpg',
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=DEFAULT_REPO)
    parser.add_argument('--stage', type=Path, default=STAGE)
    parser.add_argument('--contamination', type=str, default=None)
    args = parser.parse_args()
    fields = dict(FIELDS)
    if args.contamination:
        fields['contamination'] = args.contamination
    pages = [read_pair(args.repo, folder, stem, ext) for folder, stem, ext in KEEP_STEMS]
    E.stage_stratum(
        args.stage,
        pages,
        fields=fields,
        image_checks={'fmt': 'JPEG', 'min_side': 960},
        min_pages=34,
    )


if __name__ == '__main__':
    main()
