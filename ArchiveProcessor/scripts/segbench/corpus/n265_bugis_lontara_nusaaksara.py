#!/usr/bin/env python3
"""Stage pages of a printed Bugis book in Lontara script from the NusaAksara dataset (ACL 2025).

Run with pyarrow and pillow (`uv run --with pyarrow --with pillow python3 ...`).

Images: the page JPEGs named by the "Image Segmentation" config, used unchanged.
Transcription: the line transcriptions typed by the dataset's annotators ("data" config), joined in the
page order given by the segmentation polygons. That config numbers these pages 40 lower than the
segmentation config does (15-28 against 55-68); the offset was confirmed by each of the 300 line crops
matching its polygon to within one pixel.
"""

import argparse
from hashlib import sha256
from pathlib import Path
import statistics

import extension_manifest as E

STRATUM = 'N265'
SOURCE = 'nusaaksara-bug-lontara'
DATASET = 'https://huggingface.co/datasets/NusaAksara/NusaAksara'
REVISION = 'f3a7dd7607032593537cf7b8f0af819ade20f40b'
PAPER = 'https://aclanthology.org/2025.acl-long.1377/'
IMAGE_URL = 'https://indo-aksara-image-data.s3.amazonaws.com/image-to-segmentation/image_Lontara_{}.jpg'
SEGMENTATION_SHA256 = '10bf144dba05ade83a6a546c0e5206470535c73f37fc1cd505658eb82531da79'
TRANSCRIPTION_SHA256 = '9f272bc7f631226c7bfacf237feba7fb581700284d3dc06172c682ad1529bba5'
PAGE_OFFSET = 40
# Page 60 is excluded: its calligraphic basmala heading has no line box or transcription.
IMAGES = {
    55: 'b5d74dd70fcc586e7bfcdc17a58d21536202c956f4034c27845d6d0f15ce531e',
    56: 'ea658e932503bb86937596af1020f84f9554d6316d2d515e082d7240aea704cd',
    57: 'b5ce0842322c1b8014cc620113095a67d9856d08225b667b3c243b54b0327ce0',
    58: '9c8703436b921315d5b8c4313f2e12f1f98ac89015e8f7f1521226f7000c1412',
    59: 'e2597868b11d0927d0e3f9a8190bc431db5adaba750bcaa7eca254f078b88a37',
    61: '709630fdcd4fafb5aecb4bbfe7309c456204d7a67351cc85d9a36146267bf29d',
    62: '349a9bf4cfc04d3a67e3d581a3c8cb762786b8f48cd47196ac5fc752b6108d1e',
    63: '70996a99f6914215a660efdac8e3aab48be127c13bb2405db9938a873d295b1e',
    64: 'd288d0093db369157a6287051c1f22cf39d1da6fa30565c4ddcf7af35d369cc1',
    65: 'c575c743b6a9fb0f0b97da0dfe5ba984da4e87d484d9ccb33457a003396bfd2e',
    66: '208f015f0c7c4bd050ebabd845e071f1d395d74760d20a301a8a5b95143f5de9',
    67: 'b843c7785c8fa136989feebcb3a655f116e126eca1f8b91d6d258bc81dbbd8fa',
    68: 'efd5c74f1804bf001e0cea3afe8edfed360fb28c1ec647eddab4884be8df5288',
}

FIELDS = {
    'stratum': STRATUM,
    'source': SOURCE,
    'collection': 'NusaAksara (Adilazuarda et al., ACL 2025), printed Bugis book in Lontara script',
    'language': 'Buginese',
    'script': 'Bugi',
    'era': 'modern printing, date not recorded by the dataset',
    'kind': 'Printed Bugis religious narrative in Lontara script with inline Arabic',
    'licence': (
        'The paper states a non-commercial licence; the dataset card names none. The book was bought and '
        'scanned by the dataset authors (up to 10% of it) and may be in copyright. Private benchmark '
        'storage, publish_image=false.'
    ),
    'edition_url': PAPER,
    'publication_country': 'Indonesia',
    'publish_image': False,
    'convention': (
        'Line transcriptions as typed by the annotators, including inline Arabic and digits, ordered top to '
        'bottom and left to right by line box; runs of spaces are collapsed. Printed page numbers are not in '
        'the truth.'
    ),
    'contamination': (
        'Public on Hugging Face since February 2025 as an evaluation benchmark, so a web-trained model may '
        'have seen it. No CHURRO-DS overlap (N265-churro-audit.json).'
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
        data = (image_dir / f'image_Lontara_{number}.jpg').read_bytes()
        if sha256(data).hexdigest() != digest:
            raise ValueError(f'page image {number} digest differs')
        boxes = [r['segmentation_information'][0] for r in regions if r['image_id'] == f'Lontara_{number}']
        prefix = f'Lontara_{number - PAGE_OFFSET}_'
        lines = {int(name[len(prefix):-4]): text for name, text in typed.items() if name.startswith(prefix)}
        staged.append(E.StagedPage(f'p{number}', data, page_truth(boxes, lines), {
            'source_page': number,
            'item_url': DATASET,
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
