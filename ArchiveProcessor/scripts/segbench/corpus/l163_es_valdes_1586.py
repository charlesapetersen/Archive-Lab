#!/usr/bin/env python3
"""Stage 20 clean body pages of Alfonso de Valdés, Dialogo en que particularmente
se tratan las cosas acaecidas en Roma el año de M.D.XXVII (Oxford [imprint: Paris]:
Joseph Barnes, 1586; STC 24568 / ESTC S112536; EEBO-TCP Phase 2 A14252).

Images: ProQuest EEBO PDF of the Bodleian Library microfilm (image set 12846,
Early English books, 1475-1640; reel 1612:14), 1-bit CCITT Group-4 400-DPI
two-page spreads, downloaded privately via Stanford Libraries access.
Transcription: EEBO-TCP Phase 2, A14252.xml (CC0 1.0).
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

STRATUM = 'L163'
SOURCE = 'eebo-tcp-a14252-valdes-1586'
PDF_SHA256 = '99b7557dec3dcd041f7d3ae0973b0d9fea6241188d1deaf11c9a73c759d12a9e'
TCP_SHA256 = 'e6cb95371e7a4aa659459e856d2f7d7762e78ff661c2a4107a83ec006780d9d4'
TCP_URL = 'https://raw.githubusercontent.com/TextCreationPartnership/A14252/master/A14252.xml'
ITEM_URL = 'https://www.proquest.com/eebo/docview/2240944216'
EXPECTED_FRAMES = 45
# Share of the frame height kept: cuts the ProQuest footer banner, keeps the catchword line.
KEEP_HEIGHT = 0.945

# 20 clean body pages spanning the book (frames 4-39) with zero <gap>, zero <expan>,
# zero <note>, and only char:EOLhyphen and char:cmbAbbrStroke glyphs.
SELECTED_PAGES = [
    (4, 'left', '2'),
    (6, 'left', '6'),
    (6, 'right', '7'),
    (10, 'right', '15'),
    (12, 'left', '18'),
    (15, 'right', '25'),
    (16, 'left', '26'),
    (17, 'left', '28'),
    (20, 'right', '35'),
    (21, 'left', '36'),
    (24, 'right', '43'),
    (25, 'left', '44'),
    (25, 'right', '45'),
    (28, 'left', '50'),
    (29, 'left', '52'),
    (29, 'right', '53'),
    (34, 'right', '63'),
    (37, 'left', '68'),
    (38, 'right', '59'),
    (39, 'right', '73'),
]

FIELDS = {
    'stratum': STRATUM,
    'source': SOURCE,
    'collection': (
        'Alfonso de Valdés, Dialogo en que particularmente se tratan las cosas acaecidas '
        'en Roma: el año de M.D.XXVII, ed. Antonio del Corro (Oxford [imprint: Paris]: '
        'Joseph Barnes, 1586; STC 24568 / ESTC S112536; Bodleian Library microfilm, reel 1612:14)'
    ),
    'language': 'Spanish',
    'script': 'Latn',
    'era': '1586 (Spanish Golden Age / Early Modern microfilm print)',
    'kind': 'Single-column 16c Spanish dialogue printed book, 1-bit microfilm scan with long s and macrons',
    'licence': (
        'Transcription: EEBO-TCP Phase 2 (A14252), CC0 1.0. Images: Bodleian Library microfilm '
        'via ProQuest EEBO, private benchmark storage only; publish_image=false.'
    ),
    'edition_url': 'https://github.com/TextCreationPartnership/A14252',
    'publication_city': 'Oxford',
    'publication_country': 'United Kingdom',
    'publish_image': False,
    'convention': (
        '20 clean body pages (frames 4-39) with zero <gap>, zero <expan>, and zero <note> '
        'elements in EEBO-TCP A14252.xml, paired with their exact half of each two-page '
        '400-DPI 1-bit CCITT microfilm spread (ProQuest footer banner cropped at KEEP_HEIGHT=0.945, '
        'split at the widest near-blank gutter band near center). '
        '<g ref="char:EOLhyphen"/> removed to join end-of-line hyphenated words; '
        '<g ref="char:cmbAbbrStroke"> retained verbatim as combining macron (U+0304); '
        'literal long s (ſ, U+017F) and original 1586 orthography preserved verbatim. '
        'Structural tags (<sp>, <speaker>, <p>, <l>, <head>, <div>, <stage>, <q>) mapped to newlines; '
        'running heads, signatures, page numbers, and catchwords are not in the truth. '
        'NFC normalized.'
    ),
    'contamination': (
        'EEBO-TCP A14252 is public and CC0, and Valdés\'s Diálogo has modern editions, so '
        'general-model text exposure is possible. Non-scriptural historical/political dialogue; '
        'distinct from L101 (1573 Valencia two-column commercial law book) in genre, layout, '
        'and degraded 1-bit microfilm scan medium. CHURRO-DS audit in L163-churro-audit.json.'
    ),
    'gt_origin': 'external-human-verified',
    'track': 'depth',
}


def parse_pages(xml_text):
    text_el = re.search(r'<text\b[^>]*>(.*)</text>', xml_text, flags=re.S).group(1)
    parts = re.split(r'(<pb\b[^>]*/>)', text_el)
    seen, pages = {}, {}
    for tag, content in zip(parts[1::2], parts[2::2]):
        frame = int(re.search(r'facs="tcp:12846:(\d+)"', tag).group(1))
        n_match = re.search(r'n="([^"]+)"', tag)
        printed_page = n_match.group(1) if n_match else ''
        side = ('left', 'right')[seen.get(frame, 0)]
        seen[frame] = seen.get(frame, 0) + 1
        pages[(frame, side)] = (printed_page, content)
    return pages


def extract_reference(raw_xml):
    if re.search(r'<(?:gap|note|expan|am|ex)\b', raw_xml):
        raise ValueError('Unexpected <gap>/<note>/<expan>/<am>/<ex> in selected page XML')
    for bad_ch in ('•', '◊', '{', '['):
        if bad_ch in raw_xml:
            raise ValueError(f'Unexpected editorial char {bad_ch!r} in selected page XML')
    s = re.sub(r'<g\s+ref="char:EOLhyphen"\s*/>\s*', '', raw_xml)
    s = re.sub(r'<g\s+ref="char:cmbAbbrStroke"\s*>(.*?)</g>', r'\1', s, flags=re.S)
    if re.search(r'<g\b', s):
        raise ValueError(f'Unhandled <g> tag in selected page XML: {s[:200]!r}')
    s = re.sub(r'</?(?:speaker|p|l|sp|head|div|stage|q)\b[^>]*>', '\n', s)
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
        # Fallback: pick the column with lowest average ink density around center.
        gutter = min(range(lo, hi), key=lambda x: ink[x])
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
    pages = parse_pages(xml_bytes.decode('utf-8'))
    staged = []
    with tempfile.TemporaryDirectory(prefix='l163-valdes-') as td:
        subprocess.run(['pdfimages', '-png', str(pdf_path), str(Path(td) / 'frame')], check=True)
        frames = sorted(Path(td).glob('frame-*.png'))
        if len(frames) != EXPECTED_FRAMES:
            raise ValueError(f'Expected {EXPECTED_FRAMES} frames, got {len(frames)}')
        for frame, side, expected_n in SELECTED_PAGES:
            printed_page, content = pages[(frame, side)]
            if printed_page != expected_n:
                raise ValueError(
                    f'Frame {frame} {side}: expected printed page {expected_n!r}, got {printed_page!r}'
                )
            text = extract_reference(content)
            image, gutter = crop_half(frames[frame - 1], side)
            staged.append(E.StagedPage(f'valdes1586-f{frame:03d}{side[0]}', image, text, {
                'item_url': ITEM_URL,
                'reference_url': TCP_URL,
                'reference_source_sha256': TCP_SHA256,
                'source_image_sha256': PDF_SHA256,
                'opening_frame': frame,
                'opening_side': side,
                'printed_page': printed_page,
                'crop_div_x': gutter,
            }, suffix='.png'))
    if len(staged) != len(SELECTED_PAGES):
        raise ValueError(f'Expected {len(SELECTED_PAGES)} pages, got {len(staged)}')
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
