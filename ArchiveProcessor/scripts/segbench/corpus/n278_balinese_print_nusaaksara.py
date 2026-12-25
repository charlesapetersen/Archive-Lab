#!/usr/bin/env python3
"""Stage 15 prose pages of a printed Balinese literary book (Aksara Bali) from NusaAksara (ACL 2025).

Run with pyarrow and pillow (`uv run --with pyarrow --with pillow python3 ...`).

Upstream image-ID offset note:
In NusaAksara revision f3a7dd7607032593537cf7b8f0af819ade20f40b, the full-page JPEG URLs and
"Image Segmentation" rows for Bali prose are shifted by +5 relative to the "data" config's
`Bali_<m>_<line>.png` line crops (`Bali_<m>` text pairs with `image_Bali_<m+5>.jpg` and
`Bali_<m+5>` segmentation boxes for m=2..16). Verified pixel-for-pixel (0.9991-1.0000 normalized
cross-correlation on all 15 page-number crops and sampled top/bottom body lines) and 15/15 exact
box-count matches.

Transcription: line transcriptions typed by the dataset's annotators ("data" config), excluding the
single standalone top-center page-number line (`᭞<digits>᭞`), ordered top to bottom in the page's
reading order (descending line index, matching `Bali_<m+5>` segmentation y-order).
"""

import argparse
from hashlib import sha256
from pathlib import Path
import re

import extension_manifest as E

STRATUM = 'N278'
SOURCE = 'nusaaksara-ban-bali-print'
DATASET = 'https://huggingface.co/datasets/NusaAksara/NusaAksara'
REVISION = 'f3a7dd7607032593537cf7b8f0af819ade20f40b'
PAPER = 'https://aclanthology.org/2025.acl-long.1377/'
IMAGE_URL = 'https://indo-aksara-image-data.s3.amazonaws.com/image-to-segmentation/image_Bali_{}.jpg'
SEGMENTATION_SHA256 = '10bf144dba05ade83a6a546c0e5206470535c73f37fc1cd505658eb82531da79'
TRANSCRIPTION_SHA256 = '9f272bc7f631226c7bfacf237feba7fb581700284d3dc06172c682ad1529bba5'

PAGE_NUM_RE = re.compile(r'^᭞[᭐-᭙]+᭞$')

# Maps data-config text page id `m` -> (image/seg page id `m+5`, sha256 of image_Bali_{m+5}.jpg).
# Covers 15 consecutive printed Balinese prose pages (book pp. 7-139, stanzas up to 206).
# Excludes Bali_0/1 (Tables of Contents with Latin roman numerals) and Bali_17 (unverified image pair).
PAGES = {
    2: (7, 'df09b1bf93f86820cc0940a915bccdd5ba0a4e625c7e676376fd834d6fae7f62'),
    3: (8, 'c9f860cbe17024a73d29eeca2bb78a5265e81db13146b128183cd1223b1fc8d5'),
    4: (9, '33b188e17cb2406adc7bfaa977b53fdbb3d854a7fc4ee64a6fbbe7cd9d44cebc'),
    5: (10, '69c99758ac0778c3f300d120ca7ef518e5fe0cca8db918a21ea05509bd51b6f6'),
    6: (11, '0cc417fab7fd473ad2d6c8a99e8e4d8042d75675d2885927889efa118abfbec6'),
    7: (12, '037babce6dcc9926307768a257a3c7a9d7f915bfc19ee524ea7b622a45a1087e'),
    8: (13, '196b7960a53fde04813131b37ffaccb298d66db2feda4aa6821804c8783ddebe'),
    9: (14, 'dbacfdcca95c6784dc88a2afec472278d8bf633bc6a7a6cfd4f2f72757331604'),
    10: (15, '301177514af98f9d5a81423d8a7c45192ebf94dbda14ad4afc727b36da255d78'),
    11: (16, '681387185102efb11be8aff23bb6ebf09b264fa426b7b8735602703805365197'),
    12: (17, 'f36e0ce25abbca7728686aab4264671363a0639ee862e58afc86fb4ded40140a'),
    13: (18, '038acd9436f96071267d2589b32d1d45fb3eadee7f58502aa0d22ca986a11970'),
    14: (19, '8697e484179da437a030f0f2852aed7f32f3a0b1aea7f75c5210ec16f03aaba4'),
    15: (20, 'c49c68a6e63818f74d936270fe8845a5c783908ddaf2044933c90e8859039a54'),
    16: (21, 'd4c3f4e17b432336645f710a132d513620a94af69799860f88ea8fc22e3e973b'),
}

FIELDS = {
    'stratum': STRATUM,
    'source': SOURCE,
    'collection': 'NusaAksara (Adilazuarda et al., ACL 2025), printed Balinese literary prose in Aksara Bali script',
    'language': 'Balinese',
    'script': 'Bali',
    'era': 'modern printing (late 20th century printed edition)',
    'kind': 'Printed Balinese literary prose (numbered narrative paragraphs) in Aksara Bali script',
    'licence': (
        'The paper states a non-commercial licence; the dataset card names none. The book was bought and '
        'scanned by the dataset authors (up to 10%) and may be in copyright. Private benchmark storage, '
        'publish_image=false.'
    ),
    'edition_url': f'{PAPER}?subset=Bali',
    'publication_country': 'Indonesia',
    'publish_image': False,
    'convention': (
        'Line transcriptions as typed by the annotators in Unicode Balinese (Aksara Bali), ordered top to '
        'bottom in reading order (aligned to shifted +5 image/segmentation page IDs); runs of spaces are '
        'collapsed. Standalone top-center page numbers (carik-framed Balinese digits) are excluded from truth.'
    ),
    'contamination': (
        'Public on Hugging Face since February 2025 as an evaluation benchmark, so a web-trained model may '
        'have seen it. No CHURRO-DS overlap (N278-churro-audit.json).'
    ),
    'gt_origin': 'external-human-verified',
    'track': 'breadth',
}


def read_table(path, digest):
    import pyarrow.parquet as pq

    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f'parquet digest differs: {path.name}')
    return pq.read_table(path).to_pylist()


def page_truth(boxes, lines):
    if sorted(lines) != list(range(len(boxes))):
        raise ValueError('line transcriptions do not match the segmentation box count')
    # Order by top y-coordinate of matching polygon box, excluding the standalone page number.
    ordered_indices = sorted(range(len(boxes)), key=lambda i: (min(boxes[i][1::2]), min(boxes[i][0::2])))
    body = []
    pnum_count = 0
    for i in ordered_indices:
        text = ' '.join(lines[i].split())
        if PAGE_NUM_RE.match(text):
            pnum_count += 1
            continue
        body.append(text)
    if pnum_count != 1:
        raise ValueError(f'expected exactly 1 standalone page-number line, found {pnum_count}')
    return '\n'.join(body)


def stage(segmentation, transcription, image_dir, output, *, verify=True):
    regions = read_table(segmentation, SEGMENTATION_SHA256)
    typed = {
        r['image'].rsplit('/', 1)[1]: r['transcription']
        for r in read_table(transcription, TRANSCRIPTION_SHA256)
        if r['script'] == 'bali'
    }
    staged = []
    for text_id, (img_id, digest) in PAGES.items():
        data = (image_dir / f'image_Bali_{img_id}.jpg').read_bytes()
        if sha256(data).hexdigest() != digest:
            raise ValueError(f'page image Bali_{img_id} digest differs')
        boxes = [r['segmentation_information'][0] for r in regions if r['image_id'] == f'Bali_{img_id}']
        prefix = f'Bali_{text_id}_'
        lines = {int(name[len(prefix):-4]): text for name, text in typed.items() if name.startswith(prefix)}
        staged.append(E.StagedPage(f'p{text_id:02d}', data, page_truth(boxes, lines), {
            'source_page': text_id,
            'source_image_page': img_id,
            'item_url': f'{DATASET}?subset=Bali&page={text_id}&image_page={img_id}',
            'reference_url': f'{DATASET}/tree/{REVISION}',
            'image_url': IMAGE_URL.format(img_id),
            'source_image_sha256': digest,
        }, suffix='.jpg'))
    return E.stage_stratum(output, staged, fields=FIELDS, image_checks={'fmt': 'JPEG', 'min_side': 600},
                           verify=verify)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('segmentation', type=Path, help='"Image Segmentation" parquet')
    parser.add_argument('transcription', type=Path, help='"data" parquet')
    parser.add_argument('image_dir', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--draft', action='store_true', help='Stage before registering the draw pin')
    args = parser.parse_args()
    stage(args.segmentation, args.transcription, args.image_dir, args.output, verify=not args.draft)


if __name__ == '__main__':
    main()
