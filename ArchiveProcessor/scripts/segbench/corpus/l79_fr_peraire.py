#!/usr/bin/env python3
"""Stage 20 French notebook pages by Lucien Péraire from the Peraire Ground Truth 2.1.0 release."""

import argparse
from hashlib import sha256
from pathlib import Path
import re
import unicodedata
import urllib.parse
import xml.etree.ElementTree as ET
import zipfile

from PIL import Image
import io

import extension_manifest as E

STRATUM = 'L79'
SOURCE = 'peraire-ground-truth'
REPO = 'https://github.com/alix-tz/peraire-ground-truth'
COMMIT = '96834d16d71733f09c624d6f8f5d48d9a1804d10'
ZIP_SHA256 = 'cc37ee8b05d242dc6240b00c30ee0f81cdc8d3751ac0c99b643729e0c79c836e'
KEEP_ZONES = {'MainZone', 'MarginTextZone'}

FIELDS = {
    'stratum': STRATUM,
    'source': SOURCE,
    'collection': 'Peraire Ground Truth: Lucien Péraire travel notebooks (Bibliothèque Sébert, Espéranto-France)',
    'language': 'French',
    'script': 'Latn',
    'era': '20th century (travel notebooks, one hand)',
    'kind': 'Handwritten French travel notebooks',
    'licence': 'CC BY 4.0 (Chagué and Pérez; images courtesy Bibliothèque Sébert, Espéranto-France). '
               'Private research pack.',
    'edition_url': f'{REPO}/tree/{COMMIT}',
    'convention': 'Published ALTO lines in MainZone and MarginTextZone in document order, page numbers '
                  'excluded, NFC. Pages containing the crossed-out-word placeholder # are excluded. The '
                  'insertion sign U+22CE and the superscript marker ^ are removed by code.',
    'contamination': 'CHURRO-DS carries Peraire text identifiers and passages: exclude CHURRO-3B and '
                     'CHURRO-DS-trained models. Also exclude the Peraire Kraken models and models trained '
                     'on CATMuS Modern or this release (including Manicule). General-model training '
                     'exposure is unknown; the dataset has been public on GitHub since 2023.',
    'gt_origin': 'external-human-verified',
    'track': 'depth',
}


def _local(tag):
    return tag.rsplit('}', 1)[-1]


def read_reference(xml_bytes):
    """Return (text or None when a placeholder page, XML page size)."""
    root = ET.fromstring(xml_bytes)
    page = next(e for e in root.iter() if _local(e.tag) == 'Page')
    tags = {e.get('ID'): e.get('LABEL') for e in root.iter() if _local(e.tag) == 'OtherTag'}
    lines = []
    for block in (e for e in root.iter() if _local(e.tag) == 'TextBlock'):
        if tags.get(block.get('TAGREFS')) not in KEEP_ZONES:
            continue
        for line in (e for e in block if _local(e.tag) == 'TextLine'):
            text = ' '.join(s.get('CONTENT', '') for s in line if _local(s.tag) == 'String').strip()
            if not text:
                raise ValueError('Empty (uncertain) line')
            lines.append(text)
    text = unicodedata.normalize('NFC', '\n'.join(lines))
    size = (int(page.get('WIDTH')), int(page.get('HEIGHT')))
    if '#' in text:
        return None, size
    text = re.sub(r' *⋎ *', ' ', text).replace('^', '')
    return '\n'.join(line.strip() for line in text.split('\n')), size


def stage(zip_path, output, *, verify=True):
    if sha256(zip_path.read_bytes()).hexdigest() != ZIP_SHA256:
        raise ValueError('Release ZIP digest differs')
    pages = []
    with zipfile.ZipFile(zip_path) as release:
        names = sorted(
            (n for n in release.namelist()
             if '/data/' in n and n.endswith('.xml') and n.rsplit('/', 1)[1].removeprefix('test_').startswith('D.')),
            key=lambda n: n.rsplit('/', 1)[1].removeprefix('test_'),
        )
        for name in names:
            xml = release.read(name)
            text, size = read_reference(xml)
            if text is None:
                continue
            image_name = name[:-4] + '.jpg'
            image = release.read(image_name)
            with Image.open(io.BytesIO(image)) as picture:
                if picture.size != size or picture.getexif().get(274, 1) != 1:
                    raise ValueError(f'Image size or orientation differs: {image_name}')
            stem = name.rsplit('/', 1)[1][:-4]
            relative = name.split('/', 1)[1]
            url = f'{REPO}/blob/{COMMIT}/' + urllib.parse.quote(relative)
            pages.append(E.StagedPage(stem.removeprefix('test_').replace('.', '-'), image, text, {
                'item_url': url[:-4] + '.jpg',
                'reference_url': url,
                'reference_source_sha256': sha256(xml).hexdigest(),
                'source_image_sha256': sha256(image).hexdigest(),
                'upstream_split': relative.split('/')[1],
            }))
    if len(pages) != 20:
        raise ValueError(f'Expected the 20-page draw, got {len(pages)}')
    return E.stage_stratum(output, pages, fields=FIELDS, image_checks={'fmt': 'JPEG', 'min_side': 960},
                           verify=verify)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('release_zip', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--draft', action='store_true', help='Stage before registering the draw pin')
    args = parser.parse_args()
    stage(args.release_zip, args.output, verify=not args.draft)


if __name__ == '__main__':
    main()
