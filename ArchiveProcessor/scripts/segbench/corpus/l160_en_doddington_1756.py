#!/usr/bin/env python3
"""Stage 13 low-gap body pages of An Authentic Narrative of the Loss of the Doddington Indiaman (1756).

Images: Gale ECCO microfilm PDF (CW0124634151.pdf; ESTC T27908; 31 native CCITT bitonal frames),
downloaded privately via Stanford Libraries access. Transcription: ECCO-TCP Phase 1, K032959.000.xml (CC0).
"""

import argparse
from hashlib import sha256
import html
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata

import extension_manifest as E

STRATUM = 'L160'
SOURCE = 'ecco-tcp-k032959-doddington-1756'
PDF_SHA256 = 'd07b64497d6bcf32681f62798d6700bf8d1c6bc7396dfc8cd419b995a5156fef'
TCP_SHA256 = 'dce70c4f8f9861e1d4088f92ed9e6be0298949550b1b3f1088cb916521088e66'
TCP_URL = 'https://raw.githubusercontent.com/textcreationpartnership/K032959.000/master/K032959.000.xml'
ITEM_URL = 'https://go.gale.com/ps/retrieve.do?docId=GALE%7CCW0124634151&prodId=ECCO'
EDITION_URL = 'https://github.com/textcreationpartnership/K032959.000'
EXPECTED_FRAMES = 31
EXPECTED_PAGES = 13
MAX_GAPS = 1
MIN_FRAME = 3

FIELDS = {
    'stratum': STRATUM,
    'source': SOURCE,
    'collection': (
        'William Webb (mate of the Doddington East Indiaman), '
        'An authentic narrative of the loss of the Doddington Indiaman (London: Bailey, [1756?]; '
        'ESTC T27908 / ECCO CW0124634151 / TCP K032959.000)'
    ),
    'language': 'English',
    'script': 'Latn',
    'era': '1756 (18th-century maritime narrative on Gale ECCO microfilm)',
    'kind': 'Degraded 18th-century bitonal microfilm print (roman & italic with long s)',
    'licence': (
        'Transcription: ECCO-TCP Phase 1 (K032959.000), CC0 1.0. '
        'Images: Gale Eighteenth Century Collections Online (ECCO) microfilm via Stanford Libraries, '
        'private benchmark storage only; publish_image=false.'
    ),
    'edition_url': EDITION_URL,
    'publication_city': 'London',
    'publication_country': 'United Kingdom',
    'publish_image': False,
    'convention': (
        'Body pages (frame >= 3) with at most 1 <gap reason="illegible"/> in ECCO-TCP K032959.000.xml '
        '(6 zero-gap pages: printed pp. 4, 17, 21, 24, 27, 29; 7 single-letter-gap pages: printed pp. '
        '7, 16, 18, 19, 20, 23, 31), paired 1:1 with the extracted lossless CCITT bitonal PNG frame '
        'from CW0124634151.pdf (Gale citation sheet on PDF page 32 excluded). <g ref="char:EOLhyphen"/> '
        'removed to join line-wrapped words; single <gap> elements omitted deterministically with no '
        'LLM/manual completion; literal long s (U+017F) preserved. Running page numbers, signatures, '
        'and catchwords are not in the truth.'
    ),
    'contamination': (
        'ECCO-TCP K032959.000 is public and CC0; general-model text exposure is possible. '
        'CHURRO-DS audit in L160-churro-audit.json.'
    ),
    'gt_origin': 'external-human-verified',
    'acquisition_medium': 'microfilm',
    'track': 'depth',
}


def parse_pages(xml_text):
    body = re.search(r'<body\b[^>]*>(.*)</body>', xml_text, flags=re.S).group(1)
    parts = re.split(r'(<pb\b[^>]*/>)', body)
    pages = []
    for tag, content in zip(parts[1::2], parts[2::2]):
        m_facs = re.search(r'facs="tcp:0090500800:(\d+)"', tag)
        if not m_facs:
            continue
        frame = int(m_facs.group(1))
        m_n = re.search(r'\bn="([^"]+)"', tag)
        printed_page = m_n.group(1) if m_n else str(frame)
        pages.append((frame, printed_page, content))
    return pages


def extract_reference(raw_xml):
    # Join end-of-line hyphenated words per EEBO/ECCO-TCP convention.
    s = re.sub(r'<g\s+ref="char:EOLhyphen"\s*/>\s*', '', raw_xml)
    # Remove single illegible gap marker deterministically without guessing missing letters.
    s = re.sub(r'<gap\b[^>]*>.*?</gap>', '', s, flags=re.S)
    if re.search(r'<(?:g|gap|note|expan|am|ex)\b', s):
        raise ValueError(f'Unhandled markup in extracted body: {s[:200]!r}')
    s = re.sub(r'</?(?:div|p|head|lg|l)\b[^>]*>', '\n', s)
    s = re.sub(r'</?hi\b[^>]*>', '', s)
    if '<' in s:
        raise ValueError(f'Leftover XML tag: {s[:200]!r}')
    lines = (' '.join(line.split()) for line in html.unescape(s).splitlines())
    return unicodedata.normalize('NFC', '\n'.join(line for line in lines if line))


def stage(xml_path, pdf_path, output, *, verify=True):
    xml_bytes = xml_path.read_bytes()
    if sha256(xml_bytes).hexdigest() != TCP_SHA256:
        raise ValueError('TCP XML digest differs')
    if sha256(pdf_path.read_bytes()).hexdigest() != PDF_SHA256:
        raise ValueError('Source PDF digest differs')
    staged = []
    with tempfile.TemporaryDirectory(prefix='l160-doddington-') as td:
        subprocess.run(['pdfimages', '-png', str(pdf_path), str(Path(td) / 'frame')], check=True)
        frames = sorted(Path(td).glob('frame-*.png'))
        if len(frames) != EXPECTED_FRAMES:
            raise ValueError(f'Expected {EXPECTED_FRAMES} frames, got {len(frames)}')
        for frame, printed_page, content in parse_pages(xml_bytes.decode('utf-8')):
            if frame < MIN_FRAME:
                continue
            ngaps = len(re.findall(r'<gap\b', content))
            if ngaps > MAX_GAPS:
                continue
            text = extract_reference(content)
            image = frames[frame - 1].read_bytes()
            staged.append(E.StagedPage(f'doddington1756-f{frame:03d}', image, text, {
                'item_url': ITEM_URL,
                'reference_url': TCP_URL,
                'reference_frame': f'tcp:0090500800:{frame}',
                'reference_xml_sha256': TCP_SHA256,
                'source_pdf_page': frame,
                'source_pdf_sha256': PDF_SHA256,
                'printed_folio': printed_page,
                'xml_gap_count': ngaps,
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
