#!/usr/bin/env python3
"""Stage 12 complete parchment pages (1r–6v) of Dietsche Catoen,
Munich, Bayerische Staatsbibliothek, Cod. germ. 102 (Cgm 102; MDZ bsb00088340),
East Flanders, 1375–1400, Middle Dutch Gothic bookhand (littera textualis).

Images: BSB Munich MDZ IIIF API (Public Domain Mark 1.0), canvases 00003–00014.
Transcription: Sofie Moors, controlcorpus-v1 (Zenodo 15064631, CC BY 4.0 / CC BY-SA),
dietschecatoen/data/xml/xml_M.xml, based on F. van Buuren (ed., 1998),
De duytschen Cathoen (Hilversum: Verloren).
"""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import unicodedata
import xml.etree.ElementTree as ET
import zipfile

import extension_manifest as E

STRATUM = 'L166'
SOURCE = 'bsb-cgm102-dietsche-catoen'
ZIP_SHA256 = '86ff89c761456b89a0c34e3ca6c07d31c3e6936ea608310d37e61bb938281e20'
XML_MEMBER = 'SofieMoors-controlcorpus-19898df/dietschecatoen/data/xml/xml_M.xml'
XML_SHA256 = 'c372448c53f7112929db44eb8751108952e58f84b20a63819a50085eeaf2e1d6'
EDITION_URL = 'https://zenodo.org/records/15064631'
MANIFEST_URL = 'https://api.digitale-sammlungen.de/iiif/presentation/v2/bsb00088340/manifest'

FOLIOS = [
    ('1r', 3), ('1v', 4),
    ('2r', 5), ('2v', 6),
    ('3r', 7), ('3v', 8),
    ('4r', 9), ('4v', 10),
    ('5r', 11), ('5v', 12),
    ('6r', 13), ('6v', 14),
]

FIELDS = {
    'stratum': STRATUM,
    'source': SOURCE,
    'collection': (
        'Dietsche Catoen (Middle Dutch translation of the Disticha Catonis, 232 verses), '
        'Munich, Bayerische Staatsbibliothek, Cod. germ. 102 (MDZ bsb00088340), '
        'East Flanders, 1375–1400, parchment single-quire codex (ff. 1r–6v)'
    ),
    'language': 'Middle Dutch',
    'script': 'Latn',
    'era': '1375–1400 (14th-century medieval Dutch manuscript)',
    'kind': 'Single-column 14c Middle Dutch parchment manuscript, Gothic littera textualis bookhand with red lombards and show-through',
    'licence': (
        'Images: Bayerische Staatsbibliothek (MDZ bsb00088340), Public Domain Mark 1.0. '
        'Transcription: Sofie Moors, controlcorpus-v1 (Zenodo 15064631), CC BY 4.0 / CC BY-SA 4.0; '
        'publish_image=true.'
    ),
    'edition_url': EDITION_URL,
    'publication_city': 'East Flanders',
    'publication_country': 'Belgium',
    'publish_image': True,
    'convention': (
        'All 12 complete parchment pages (ff. 1r–6v, 233 verse lines, 6,558 chars) of '
        'Munich BSB Cod. germ. 102 (MDZ IIIF 1600px wide JPEGs, canvases 00003–00014) paired '
        'with Sofie Moors\'s TEI XML (dietschecatoen/data/xml/xml_M.xml in Zenodo 15064631). '
        'Deterministic XML-to-text extraction: (1) split by <pb n="..."/>; (2) for each <l> line '
        'in reading order, choose <expan> inside <choice> so standard medieval nasal-bar '
        'abbreviations (en̄ -> ende, mīnen -> minnen, etc.) are expanded consistently; '
        '(3) drop editorial <note> markers ("Line_number XXXX is missing"); '
        '(4) preserve all original 14c Middle Dutch orthography, capitalization, punctuation, '
        'and Roman numeral notation (.j.) verbatim; (5) collapse horizontal whitespace and '
        'NFC-normalize. Zero <gap>, <unclear>, <supplied>, <del>, <add>, <sic>, or <corr> tags; '
        'zero PUA/control/non-ASCII characters.'
    ),
    'contamination': (
        'Non-scriptural secular didactic verse (Middle Dutch Disticha Catonis). '
        'CHURRO-DS audit clean (0/267 anchors, 0 identifier hits, 0 Middle Dutch records); '
        'public scholarly transcription on Zenodo 15064631 (2025) and printed in van Buuren 1998, '
        'so general LLM text knowledge of Dietsche Catoen is possible, though manuscript-specific '
        'spelling and line breaks are witness-unique.'
    ),
    'gt_origin': 'external-human-verified',
    'track': 'depth',
}


def extract_text(elem):
    tag = elem.tag.split('}')[-1]
    if tag == 'note':
        return ''
    if tag == 'choice':
        for ch in elem:
            if ch.tag.split('}')[-1] == 'expan':
                return extract_text(ch)
        return ''
    if tag == 'g':
        return ''
    parts = []
    if elem.text:
        parts.append(elem.text)
    for ch in elem:
        parts.append(extract_text(ch))
        if ch.tail:
            parts.append(ch.tail)
    return ''.join(parts)


def parse_xml(xml_bytes):
    xml_s = xml_bytes.decode('utf-8')
    start = xml_s.find('<text xml:id="DietscheCatoen">')
    end = xml_s.rfind('</MVN>')
    if start < 0 or end <= start:
        raise ValueError('Could not locate DietscheCatoen <text> body in xml_M.xml')
    root = ET.fromstring('<root>' + xml_s[start:end] + '</root>')
    pages = {}
    cur = None
    lines = []

    def flush():
        nonlocal cur, lines
        if cur is not None:
            pages[cur] = '\n'.join(lines)
            lines = []

    def walk(elem):
        nonlocal cur
        tag = elem.tag.split('}')[-1]
        if tag == 'pb':
            flush()
            cur = elem.attrib['n']
            return
        if tag == 'l':
            t = unicodedata.normalize('NFC', re.sub(r'[ \t]+', ' ', extract_text(elem)).strip())
            if t:
                lines.append(t)
            return
        for ch in elem:
            walk(ch)

    walk(root)
    flush()
    return pages


def stage(zip_path: Path, raw_dir: Path, output: Path, verify: bool = True):
    zbytes = zip_path.read_bytes()
    if sha256(zbytes).hexdigest() != ZIP_SHA256:
        raise ValueError(f'ZIP SHA-256 mismatch for {zip_path}')
    with zipfile.ZipFile(zip_path) as z:
        xbytes = z.read(XML_MEMBER)
    if sha256(xbytes).hexdigest() != XML_SHA256:
        raise ValueError('xml_M.xml SHA-256 mismatch')
    pages = parse_xml(xbytes)
    staged = []
    for fol, canvas_num in FOLIOS:
        if fol not in pages:
            raise ValueError(f'Missing folio {fol} in parsed xml_M.xml')
        img_path = raw_dir / f'{fol}.jpg'
        if not img_path.is_file():
            raise FileNotFoundError(f'Missing image {img_path}')
        img_bytes = img_path.read_bytes()
        image_url = f'https://api.digitale-sammlungen.de/iiif/image/v2/bsb00088340_{canvas_num:05d}/full/1600,/0/default.jpg'
        staged.append(E.StagedPage(f'cgm102-f{fol}', img_bytes, pages[fol], {
            'item_url': f'https://www.digitale-sammlungen.de/en/view/bsb00088340?page={canvas_num}',
            'image_url': image_url,
            'manifest_url': MANIFEST_URL,
            'reference_url': EDITION_URL,
            'reference_source_sha256': XML_SHA256,
            'folio': fol,
        }, suffix='.jpg'))
    if len(staged) != len(FOLIOS):
        raise ValueError(f'Expected {len(FOLIOS)} pages, got {len(staged)}')
    return E.stage_stratum(output, staged, fields=FIELDS, image_checks={'fmt': 'JPEG', 'min_side': 1000},
                           verify=verify)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('zip_path', type=Path)
    parser.add_argument('raw_dir', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--draft', action='store_true', help='Stage before registering the draw pin')
    args = parser.parse_args()
    stage(args.zip_path, args.raw_dir, args.output, verify=not args.draft)


if __name__ == '__main__':
    main()
