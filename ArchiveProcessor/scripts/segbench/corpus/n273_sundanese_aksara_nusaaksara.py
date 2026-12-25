#!/usr/bin/env python3
"""Stage 18 prose pages of printed Sundanese books in Aksara Sunda script from NusaAksara (ACL 2025).

Run with pyarrow and pillow (`uv run --with pyarrow --with pillow python3 ...`).

Images: the page JPEGs named by the "Image Segmentation" config, used unchanged.
Transcription: the line transcriptions typed by the dataset's annotators ("data" config), joined in the
page order given by the segmentation polygons (top to bottom, left to right).
"""

import argparse
from hashlib import sha256
from pathlib import Path
import statistics

import extension_manifest as E

STRATUM = 'N273'
SOURCE = 'nusaaksara-sun-sunda'
DATASET = 'https://huggingface.co/datasets/NusaAksara/NusaAksara'
REVISION = 'f3a7dd7607032593537cf7b8f0af819ade20f40b'
PAPER = 'https://aclanthology.org/2025.acl-long.1377/'
IMAGE_URL = 'https://indo-aksara-image-data.s3.amazonaws.com/image-to-segmentation/image_Sunda_{}.jpg'
SEGMENTATION_SHA256 = '10bf144dba05ade83a6a546c0e5206470535c73f37fc1cd505658eb82531da79'
TRANSCRIPTION_SHA256 = '9f272bc7f631226c7bfacf237feba7fb581700284d3dc06172c682ad1529bba5'

# 18 full prose pages across several printed Sundanese Aksara Sunda books
# (Béntang Hariring, Budak Teuneung, Catetan Poéan Réré, Kaparigelan, and
# Panduan Baca Tulis Aksara Sunda prose excerpt). Script charts, glossaries,
# and single-word drill pages (3-8, 12-28, 33, 43, 46) are excluded.
IMAGES = {
    0: 'a4c573369c379bc4bee39bf4d25289ad2358eff7743beb0f8a22bfa0a71871fe',
    1: '31a09a07f380dcc0b43b9bd329d2a7939097a7e459b8b1d5f4ed0e748c60707e',
    2: '9cf1241681da3541a55d61308198f25b2e7f314d946119919e2d4f41a9e42a13',
    11: '7cf56996f04df8ba31c3947f73c44bdca14360701ff5b371679b4cbb00083ba5',
    29: '5ab192ba1765c0b22f99de3fcae513b08dbf26d7259b9d24ea16e98eaf9113f5',
    30: 'b3962bba9a4dba5d933e8f532f47cdf4fddfb5999e7b2be59488dfb2d675cea4',
    31: '9ab8477b8c09691c2db3ffbbbf66df071b89b5bca796155aecbf7dfe020a1d21',
    32: 'ed75944c66bf4829e70d7a2c49f3ed7b2258930f8f8bd3a3381fef4ced693345',
    34: '0655a16398cccf130271b4547024368d27746ad3a3f0c80b7a0417ffd2ace47d',
    35: '2ed38b7fd4e7a54d09155ad9af94dad2954f430e3f66d00aac8c4eac51bee29c',
    36: '74d69553fac963d7b4a19cb88998583b07daf73aee1a7d5e69333ac09c557161',
    37: '430f9f711bf4af474d6b1b59e478deb76191103916da140bcb9e6f1a396ba48a',
    38: '8ea484e1261ca218ae58d0620a9d7e31c60615e0bf084074381b96bbae1520bf',
    39: '400e5d6913efad0a91a566972fd58ac0ef84c9d544432fdf97ddf88b6a004fb4',
    40: 'e852687ddde4b3ff09e8793e55d6d909984623da4715e70d2f8902715f69072e',
    41: 'c07d8dfa2c55974265cb1a872bf39d5af09655bf23818897801282d22768fe72',
    42: 'c85af476b4f8c9fd4a81f30615a1c53d6d21b9ae6f695bb1157bee8956c1357f',
    47: 'b092ce30a59e91d3758988645f8bf151a033948390c968c65d154253548d81bb',
}

FIELDS = {
    'stratum': STRATUM,
    'source': SOURCE,
    'collection': 'NusaAksara (Adilazuarda et al., ACL 2025), printed Sundanese literary prose in Aksara Sunda script',
    'language': 'Sundanese',
    'script': 'Sund',
    'era': 'modern printing (1990s-2010s Aksara Sunda Baku and one Old Sundanese excerpt)',
    'kind': 'Printed Sundanese literary prose in Aksara Sunda script',
    'licence': (
        'The paper states a non-commercial licence; the dataset card names none. The books were bought and '
        'scanned by the dataset authors (up to 10% of each) and may be in copyright. Private benchmark '
        'storage, publish_image=false.'
    ),
    'edition_url': f'{PAPER}?subset=Sunda',
    'publication_country': 'Indonesia',
    'publish_image': False,
    'convention': (
        'Line transcriptions as typed by the annotators in Unicode Sundanese (Aksara Sunda), ordered top to '
        'bottom and left to right by line box; runs of spaces are collapsed. Running headers, footers, and '
        'page numbers are not in the truth.'
    ),
    'contamination': (
        'Public on Hugging Face since February 2025 as an evaluation benchmark, so a web-trained model may '
        'have seen it. No CHURRO-DS overlap (N273-churro-audit.json).'
    ),
    'gt_origin': 'external-human-verified',
    'track': 'breadth',
}


def read_table(path, digest):
    import pyarrow.parquet as pq

    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f'parquet digest differs: {path.name}')
    return pq.read_table(path).to_pylist()


def reading_order(boxes):
    """Indices of flat [x1, y1, ...] polygons, grouped into rows top to bottom, each row left to right."""
    spans = [(min(b[1::2]), max(b[1::2]), min(b[0::2])) for b in boxes]
    half = statistics.median(bottom - top for top, bottom, _ in spans) / 2
    rows, last = [], None
    for centre, x, i in sorted(((top + bottom) / 2, x, i) for i, (top, bottom, x) in enumerate(spans)):
        if last is None or centre - last > half:
            rows.append([])
        rows[-1].append((x, i))
        last = centre
    return [[i for _, i in sorted(row)] for row in rows]


def page_truth(boxes, lines):
    if sorted(lines) != list(range(len(boxes))):
        raise ValueError('line transcriptions do not match the line boxes')
    return '\n'.join(' '.join(' '.join(lines[i] for i in row).split()) for row in reading_order(boxes))


def stage(segmentation, transcription, image_dir, output, *, verify=True):
    regions = read_table(segmentation, SEGMENTATION_SHA256)
    typed = {r['image'].rsplit('/', 1)[1]: r['transcription']
             for r in read_table(transcription, TRANSCRIPTION_SHA256)}
    staged = []
    for number, digest in IMAGES.items():
        data = (image_dir / f'image_Sunda_{number}.jpg').read_bytes()
        if sha256(data).hexdigest() != digest:
            raise ValueError(f'page image {number} digest differs')
        boxes = [r['segmentation_information'][0] for r in regions if r['image_id'] == f'Sunda_{number}']
        prefix = f'Sunda_{number}_'
        lines = {int(name[len(prefix):-4]): text for name, text in typed.items() if name.startswith(prefix)}
        staged.append(E.StagedPage(f'p{number}', data, page_truth(boxes, lines), {
            'source_page': number,
            'item_url': f'{DATASET}?subset=Sunda&page={number}',
            'reference_url': f'{DATASET}/tree/{REVISION}',
            'image_url': IMAGE_URL.format(number),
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
