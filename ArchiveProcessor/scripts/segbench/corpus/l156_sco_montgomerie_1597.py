#!/usr/bin/env python3
"""Stage the clean body pages of Montgomerie's The Cherrie and the Slaye (Edinburgh, 1597).

Images: ProQuest EEBO PDF of the Huntington Library photostat (STC 18049, image set 10555), downloaded
privately via Stanford access. Transcription: EEBO-TCP Phase 1, A07656.xml (CC0).
"""

import argparse
from hashlib import sha256
import html
import io
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata

from PIL import Image

import extension_manifest as E

STRATUM = 'L156'
SOURCE = 'eebo-tcp-a07656-montgomerie-1597'
PDF_SHA256 = '5541e2214d4eb1af70ca0fecce5782882310ce68e6e43896daa86f90e8fc6b08'
TCP_SHA256 = 'c63b3cf5ae73f8901e1954a873e670178ab6b09be78cf10e0be6f30fe8aa4ffb'
TCP_URL = 'https://raw.githubusercontent.com/textcreationpartnership/A07656/master/A07656.xml'
ITEM_URL = 'http://name.umdl.umich.edu/A07656.0001.001'
EXPECTED_FRAMES = 17
EXPECTED_PAGES = 27
MIN_CHARS = 350
# Share of the frame height kept: cuts the ProQuest banner, keeps the catchword line.
KEEP_HEIGHT = 0.945

FIELDS = {
    'stratum': STRATUM,
    'source': SOURCE,
    'collection': (
        'Alexander Montgomerie, The cherrie and the slaye. Composed into Scottis meeter '
        '(Edinburgh: Robert Waldegrave, 1597; STC 18049 / ESTC S110021; Huntington Library photostat)'
    ),
    'language': 'Scots',
    'script': 'Latn',
    'era': '1597 (Scottish early modern printing)',
    'kind': 'Printed sixteenth-century Older Scots verse, roman type with long s',
    'licence': (
        'Transcription: EEBO-TCP Phase 1 (A07656), CC0 1.0. Images: Huntington Library via ProQuest EEBO, '
        'private benchmark storage only; publish_image=false.'
    ),
    'edition_url': 'https://github.com/textcreationpartnership/A07656',
    'publication_city': 'Edinburgh',
    'publication_country': 'United Kingdom',
    'publish_image': False,
    'convention': (
        'Every body page of at least 350 characters with no <gap> in EEBO-TCP A07656.xml, paired with its '
        'half of the two-page EEBO frame (ProQuest banner cropped, split at the gutter). '
        '<g ref="char:EOLhyphen"/> removed to join words; markup stripped; each <l> verse line is one line '
        '(the print breaks most verse lines in two). Long s is keyed as s; u/v, i/j, z for yogh and '
        'spelling are kept. Running heads, signatures, page numbers and catchwords are not in the truth.'
    ),
    'contamination': (
        'EEBO-TCP A07656 is public and CC0, and the poem has modern editions (Scottish Text Society), so '
        'general-model text exposure is likely. CHURRO-DS audit in L156-churro-audit.json.'
    ),
    'gt_origin': 'external-human-verified',
    'track': 'depth',
}


def parse_pages(xml_text):
    body = re.search(r'<body\b[^>]*>(.*)</body>', xml_text, flags=re.S).group(1)
    parts = re.split(r'(<pb\b[^>]*/>)', body)
    seen, pages = {}, []
    for tag, content in zip(parts[1::2], parts[2::2]):
        frame = int(re.search(r'facs="tcp:10555:(\d+)"', tag).group(1))
        side = ('left', 'right')[seen.get(frame, 0)]
        seen[frame] = seen.get(frame, 0) + 1
        pages.append((frame, side, content))
    return pages


def extract_reference(raw_xml):
    s = re.sub(r'<g\s+ref="char:EOLhyphen"\s*/>\s*', '', raw_xml)
    if re.search(r'<(?:g|gap|note|expan|am|ex)\b', s):
        raise ValueError('Unhandled glyph, gap, note or expansion markup')
    s = re.sub(r'</?(?:div|lg|l|p|head)\b[^>]*>', '\n', s)
    s = re.sub(r'</?hi\b[^>]*>', '', s)
    if '<' in s:
        raise ValueError(f'Leftover XML tag: {s[:200]!r}')
    lines = (' '.join(line.split()) for line in html.unescape(s).splitlines())
    return unicodedata.normalize('NFC', '\n'.join(line for line in lines if line))


def crop_half(frame_path, side):
    with Image.open(frame_path) as im:
        gray = im.convert('L')
    w, h = gray.size
    gray = gray.crop((0, 0, w, int(h * KEEP_HEIGHT)))
    # The gutter is the middle of the widest run of near-blank columns around the centre.
    lo, hi = int(w * 0.40), int(w * 0.60)
    ink = gray.point(lambda v: 255 if v < 128 else 0).resize((w, 1), Image.Resampling.BOX).tobytes()
    best, start = (0, w // 2), None
    for x in range(lo, hi + 1):
        blank = x < hi and ink[x] <= 1
        if blank and start is None:
            start = x
        elif not blank and start is not None:
            best = max(best, (x - start, (start + x) // 2))
            start = None
    width, gutter = best
    if width < 20:
        raise ValueError(f'No clear gutter in {frame_path.name}')
    cropped = gray.crop((0, 0, gutter, gray.height) if side == 'left' else (gutter, 0, w, gray.height))
    buf = io.BytesIO()
    cropped.save(buf, format='PNG', optimize=True)
    return buf.getvalue(), gutter


def stage(xml_path, pdf_path, output, *, verify=True):
    xml_bytes = xml_path.read_bytes()
    if sha256(xml_bytes).hexdigest() != TCP_SHA256:
        raise ValueError('TCP XML digest differs')
    if sha256(pdf_path.read_bytes()).hexdigest() != PDF_SHA256:
        raise ValueError('Source PDF digest differs')
    staged = []
    with tempfile.TemporaryDirectory(prefix='l156-montgomerie-') as td:
        subprocess.run(['pdfimages', '-png', str(pdf_path), str(Path(td) / 'frame')], check=True)
        frames = sorted(Path(td).glob('frame-*.png'))
        if len(frames) != EXPECTED_FRAMES:
            raise ValueError(f'Expected {EXPECTED_FRAMES} frames, got {len(frames)}')
        for frame, side, content in parse_pages(xml_bytes.decode('utf-8')):
            if '<gap' in content:
                continue
            text = extract_reference(content)
            if len(text) < MIN_CHARS:
                continue
            image, gutter = crop_half(frames[frame - 1], side)
            staged.append(E.StagedPage(f'montgomerie1597-f{frame:03d}{side[0]}', image, text, {
                'item_url': ITEM_URL,
                'reference_url': TCP_URL,
                'reference_source_sha256': TCP_SHA256,
                'source_image_sha256': PDF_SHA256,
                'opening_frame': frame,
                'opening_side': side,
                'crop_div_x': gutter,
            }, suffix='.png'))
    if len(staged) != EXPECTED_PAGES:
        raise ValueError(f'Expected {EXPECTED_PAGES} pages, got {len(staged)}')
    return E.stage_stratum(output, staged, fields=FIELDS, image_checks={'fmt': 'PNG', 'min_side': 600},
                           verify=verify)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('xml_path', type=Path)
    parser.add_argument('pdf_path', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--draft', action='store_true', help='Stage before registering the draw pin')
    args = parser.parse_args()
    stage(args.xml_path, args.pdf_path, args.output, verify=not args.draft)


if __name__ == '__main__':
    main()
