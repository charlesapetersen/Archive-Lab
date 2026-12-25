#!/usr/bin/env python3
"""Stage 12 pages of printed Javanese Pegon kitab kuning (interlinear Arabic + makna gandul + prose)
from NusaAksara (ACL 2025).

Run with pyarrow and pillow (`uv run --with pyarrow --with pillow python3 ...`).

Upstream alignment note:
In NusaAksara revision f3a7dd7607032593537cf7b8f0af819ade20f40b, the `data` config uses
`Pegon_v2_<m>_<line>.png` line crops matching `image_Pegon_<m>.jpg` and `Image Segmentation` rows
`image_id == "Pegon_<m>"` (ordered by `segmentation_id` ascending) with NO page-ID offset.
12/12 selected pages have exact box-count matches (61-75 boxes each) and visually verified
page numbers matching the top-center digit line (`105`, `136`, `5`, `98`, `151`, `224`, `236`,
`13`, `20`, `22`, `24`, `257`).

Excluded pages:
- `Pegon_2` and `Pegon_14`: missing from the `data` config.
- `Pegon_8` and `Pegon_9`: prayer intention formulas (*niat shalat*).
- `Pegon_16..18`: syllabary/primer sheets.

Transcription: line transcriptions typed by the dataset's annotators ("data" config) in Unicode
Arabic/Pegon, excluding the single standalone top-center page-number digit line, ordered top to
bottom by segmentation box top y-coordinate (with right-to-left tie-break within a band).
"""

import argparse
from hashlib import sha256
from pathlib import Path
import re

import extension_manifest as E

STRATUM = 'N280'
SOURCE = 'nusaaksara-jav-pegon-kitab'
DATASET = 'https://huggingface.co/datasets/NusaAksara/NusaAksara'
REVISION = 'f3a7dd7607032593537cf7b8f0af819ade20f40b'
PAPER = 'https://aclanthology.org/2025.acl-long.1377/'
IMAGE_URL = 'https://indo-aksara-image-data.s3.amazonaws.com/image-to-segmentation/image_Pegon_{}.jpg'
SEGMENTATION_SHA256 = '10bf144dba05ade83a6a546c0e5206470535c73f37fc1cd505658eb82531da79'
TRANSCRIPTION_SHA256 = '9f272bc7f631226c7bfacf237feba7fb581700284d3dc06172c682ad1529bba5'

PAGE_NUM_RE = re.compile(r'^[0-9٠-٩۰-۹]+$')

# Maps source page id `m` -> sha256 of image_Pegon_{m}.jpg.
# Covers 12 printed Javanese Pegon kitab kuning pages (fiqh, adab, and moral/Sufi prose).
PAGES = {
    0: '3e377b06d08e2e207642b171b321f87e23c8099d971fa213c5f362c4817646f0',
    1: 'b4067fd2284614c58a503f32e7a9cdac9ff5821780cadbb133b5dc6b4271ed1b',
    3: '13a8261807cc16884a48c3e7222715c214d4328c1c194f4156eb477ce0dae2d2',
    4: '91a4ab305e6698b20cc54595586ba092af089a43247f38cf3a4e58f04184373d',
    5: '8efe4aac04f7331bcdd53249aa0f2f3d20d26224d9393e4c89e306ed99139c69',
    6: '415c82995f1ab5c0f87d8920e061ece3d12162dad616a019257f7395fa29a2ad',
    7: '7dd5e253dcd5ac9d52aeae386dcffa0f41f3f93cf11b3d25818d64853c4a733a',
    10: '7e75bc43251008cdb820ccdb313c78d1bc6f68eaefae42f6a6dc26cb90719b8f',
    11: 'acdef4736c3e44fe2547199fe8cc42e09b30725f4f44653d0a0a2efbd980186b',
    12: '8d4c1916c9ad89c299fda4a6caf217a4f55c39ad9cde4a877f94d9d3d6d2a213',
    13: '0c33e80f16ad1fbe4735f619aba675db5bb6e9ed71526f17bea8a9c529580c11',
    15: '3f82b3b4b7293ebbbec74945fb3c0279c41635ca6a8318758dc9e20764ed7ff4',
}

FIELDS = {
    'stratum': STRATUM,
    'source': SOURCE,
    'collection': 'NusaAksara (Adilazuarda et al., ACL 2025), printed Javanese Pegon kitab kuning (Arabic base + diagonal makna gandul glosses + Pegon prose commentary)',
    'language': 'Javanese',
    'script': 'Arab',
    'era': 'modern printing (20th century pesantren kitab kuning editions)',
    'kind': 'Printed Javanese Pegon kitab kuning with interlinear diagonal makna gandul glosses and bottom-block Pegon prose commentary',
    'licence': (
        'The paper states a non-commercial licence; the dataset card names none. The books were bought and '
        'scanned by the dataset authors (up to 10%) and may be in copyright. Private benchmark storage, '
        'publish_image=false.'
    ),
    'edition_url': f'{PAPER}?subset=Pegon',
    'publication_country': 'Indonesia',
    'publish_image': False,
    'convention': (
        'Line transcriptions as typed by the annotators in Unicode Arabic/Pegon, ordered top to bottom '
        'by segmentation box top y-coordinate (right-to-left tie-break within a horizontal band); runs of '
        'spaces are collapsed. Standalone top-center page-number lines are excluded from truth. Diagonal '
        'makna gandul glosses and Arabic base text are both included verbatim.'
    ),
    'contamination': (
        'Public on Hugging Face since February 2025 as an evaluation benchmark, so a web-trained model may '
        'have seen it. No CHURRO-DS overlap (N280-churro-audit.json).'
    ),
    'gt_origin': 'external-human-verified',
    'track': 'breadth',
}


def read_table(path, digest):
    import pyarrow.parquet as pq

    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f'parquet digest differs: {path.name}')
    return pq.read_table(path).to_pylist()


def page_truth(boxes_with_ids, lines_with_ids):
    if len(boxes_with_ids) != len(lines_with_ids):
        raise ValueError(f'box/line count mismatch: {len(boxes_with_ids)} != {len(lines_with_ids)}')
    boxes = [b for _, b in sorted(boxes_with_ids, key=lambda x: x[0])]
    lines = [t for _, t in sorted(lines_with_ids, key=lambda x: x[0])]
    # Sort top to bottom by box y-top (with 25px band quantisation so diagonal glosses sort RTL).
    ordered = sorted(
        zip(boxes, lines),
        key=lambda bl: (round(min(bl[0][1::2]) / 25.0), -max(bl[0][0::2])),
    )
    body = []
    pnum_count = 0
    for box, raw in ordered:
        text = ' '.join(raw.split())
        if PAGE_NUM_RE.match(text) and min(box[1::2]) < 160:
            pnum_count += 1
            continue
        body.append(text)
    if pnum_count != 1:
        raise ValueError(f'expected exactly 1 top standalone page-number line, found {pnum_count}')
    return '\n'.join(body)


def stage(segmentation, transcription, image_dir, output, *, verify=True):
    regions = read_table(segmentation, SEGMENTATION_SHA256)
    typed = {
        r['image'].rsplit('/', 1)[1]: r['transcription']
        for r in read_table(transcription, TRANSCRIPTION_SHA256)
        if r['script'] == 'pegon'
    }
    staged = []
    for page_id, digest in PAGES.items():
        data = (image_dir / f'image_Pegon_{page_id}.jpg').read_bytes()
        if sha256(data).hexdigest() != digest:
            raise ValueError(f'page image Pegon_{page_id} digest differs')
        boxes = [
            (r['segmentation_id'], r['segmentation_information'][0])
            for r in regions
            if r['image_id'] == f'Pegon_{page_id}'
        ]
        prefix = f'Pegon_v2_{page_id}_'
        lines = [
            (int(name[len(prefix):-4]), text)
            for name, text in typed.items()
            if name.startswith(prefix)
        ]
        staged.append(E.StagedPage(f'p{page_id:02d}', data, page_truth(boxes, lines), {
            'source_page': page_id,
            'item_url': f'{DATASET}?subset=Pegon&page={page_id}',
            'reference_url': f'{DATASET}/tree/{REVISION}',
            'image_url': IMAGE_URL.format(page_id),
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
