#!/usr/bin/env python3
"""Stage the frozen 1977 Philip George fieldnotes draw from the LoC campaign export."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import unicodedata

import extension_manifest as E
import src_btp

ITEM = 'afc1981004.08_115'
# This leaf is a two-column list of names and venues.
TABULAR_ASSET = f'{ITEM}-96'
RECORD = 'https://www.loc.gov/item/2023514954/'
ARCHIVE_SHA256 = 'dbb21ddf03ebfc3034427b651e784f1c320e3a7da52fcfb19b0df81df408fb54'
MARKERS = re.compile(r'\[|\]|\b(?:illegible|unreadable)\b|(?<!\S)\?(?!\S)', re.I)
FIELDS = {
    'stratum': 'L67',
    'source': 'loc-chicago1977',
    'collection': 'Philip George fieldnotes, Chicago Ethnic Arts Project, AFC 1981/004, Box 8 Folder 115',
    'language': 'English',
    'script': 'Latn',
    'era': '1977',
    'kind': 'Handwritten ethnographic fieldnotes',
    'item_url': f'https://www.loc.gov/item/{ITEM}/',
    'reference_url': RECORD,
    'source_archive_sha256': ARCHIVE_SHA256,
    'licence': 'Fieldwork public domain in the US per the Library of Congress. By the People releases '
               'volunteer contributions into the public domain.',
    'convention': 'Library of Congress By the People completed page text, preserving line order with '
                  'NFC and line endings normalized. Pages with explicit uncertain/inline markup excluded.',
    'contamination': 'The Library of Congress hosts the images and text together. The text is also in its '
                     'comprehensive By the People release. Exclude any model trained on either release or '
                     'this collection. Other model exposure is unknown.',
    'gt_origin': 'external-human-verified',
    'track': 'depth',
}


def eligible(row):
    text = row['Transcription']
    return (
        row['ItemId'] == ITEM and row['Asset'] != TABULAR_ASSET and src_btp.scored(row)
        and len(text.strip()) >= 600 and not MARKERS.search(text)
        and all(c in '\r\n\t' or not unicodedata.category(c).startswith('C') for c in text)
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--images', type=Path, required=True)
    parser.add_argument('--stage', type=Path, required=True)
    args = parser.parse_args()
    archive = args.archive.read_bytes()
    if sha256(archive).hexdigest() != ARCHIVE_SHA256:
        raise ValueError('Unexpected Chicago 1977 campaign archive SHA-256')

    rows = sorted(
        (row for row in src_btp.rows_of(archive) if eligible(row)),
        key=lambda row: int(row['Asset'].rsplit('-', 1)[1]),
    )
    pages = []
    for row in E.even_sample(rows, 40, ends=True):
        asset = row['Asset']
        number = int(asset.rsplit('-', 1)[1])
        image = (args.images / f'{asset}.jpg').read_bytes()
        pages.append(E.StagedPage(
            f'afc1981004-08_115-{number:04d}',
            image,
            row['Transcription'].replace('\r\n', '\n').replace('\r', '\n').strip(),
            {'source_asset': asset, 'source_asset_id': row['AssetId'], 'source_page': number,
             'source_image_url': src_btp.image_url(row['DownloadUrl'])},
        ))
    E.stage_stratum(args.stage, pages, fields=FIELDS,
                    image_checks={'fmt': 'JPEG', 'min_side': 1000, 'portrait': True}, min_pages=40)


if __name__ == '__main__':
    main()
