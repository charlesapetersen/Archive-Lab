#!/usr/bin/env python3
"""Stage 20 clean blackletter body pages of William Bullein's A Dialogue bothe pleasaunte and pietifull (1564).

Source images: Huntington Library copy (STC 4036.5 / ESTC S255 / EEBO reel 1747:26 /
ProQuest Document ID 2240894405 / OCLC 22157977), downloaded privately via Stanford
University institutional EEBO access on 2026-12-22.
Source transcription: EEBO-TCP Phase 1, A17158.xml (CC0 1.0 Universal, Oxford Text Archive / GitHub).
"""

import argparse
from hashlib import sha256
import html
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata

from PIL import Image

import extension_manifest as E

STRATUM = 'L83'
SOURCE = 'eebo-tcp-a17158-bullein-1564'
PDF_SHA256 = 'dab6c3ef0a0b4db2a4e356e14cd9f4144bba61e036c9d36d7e2ae94f36c33c0c'
TCP_URL = 'https://raw.githubusercontent.com/textcreationpartnership/A17158/master/A17158.xml'
TCP_SHA256 = '4985a52c9ed76fd7c966bc67fdc6b6d06da91b9d507e80c9abdc51105d4edc9d'
EDITION_URL = 'https://github.com/textcreationpartnership/A17158'

# 20 clean body pages from A17158.xml (all <body> <pb> after frame 5 with >=350 chars,
# zero <gap>, zero <note>, zero <expan>/<am>/<ex>, zero editorial bullets/brackets).
# Each tuple is (tcp_frame_1based, side, folio_n_or_empty).
SELECTED_PAGES = (
    (6, 'left', ''),
    (6, 'right', '2'),
    (7, 'left', ''),
    (8, 'left', ''),
    (9, 'left', ''),
    (9, 'right', '5'),
    (11, 'left', ''),
    (13, 'left', ''),
    (13, 'right', '9'),
    (15, 'right', '11'),
    (16, 'right', '12'),
    (17, 'left', ''),
    (20, 'right', '16'),
    (21, 'right', '17'),
    (23, 'right', '19'),
    (26, 'right', '22'),
    (27, 'left', ''),
    (37, 'left', ''),
    (48, 'right', '42'),
    (55, 'right', '51'),
)

FIELDS = {
    'stratum': STRATUM,
    'source': SOURCE,
    'collection': (
        'William Bullein, A dialogue bothe pleasaunte and pietifull wherein is a goodly '
        'regimente against the feuer pestilence (London: John Kingston, 1564; Huntington '
        'Library copy, STC 4036.5 / ESTC S255 / EEBO reel 1747:26)'
    ),
    'language': 'English',
    'script': 'Latn',
    'era': '1564 (Early Modern Tudor blackletter printing)',
    'kind': 'Printed 16th-century Tudor blackletter dialogue book with long-s and nasal macrons',
    'licence': (
        'Transcription: EEBO-TCP Phase 1 (A17158), CC0 1.0 Universal. '
        'Images: Henry E. Huntington Library / ProQuest EEBO (reel 1747:26, docview 2240894405, '
        'OCLC 22157977), private benchmark storage only; publish_image=false.'
    ),
    'edition_url': EDITION_URL,
    'publication_city': 'London',
    'publication_country': 'United Kingdom',
    'publish_image': False,
    'convention': (
        'Twenty clean interior body pages from EEBO-TCP Phase 1 A17158.xml paired 1-to-1 with '
        'the corresponding half-opening split from the Huntington Library EEBO microfilm PDF '
        '(STC 4036.5, reel 1747:26; lossless 1-bit CCITT frames extracted with pdfimages, '
        'ProQuest bottom copyright banner cropped above the frame border, and split at the '
        'detected vertical center divider). Selection rule: every <body> <pb> after frame 5 '
        'with >=350 chars, zero <gap>, zero <note>, zero <expan>/<am>/<ex>, and zero editorial '
        'brackets/bullets (•/◊/{/[). XML conversion: <g ref="char:EOLhyphen"/> removed to join '
        'line-broken words; <g ref="char:cmbAbbrStroke">̄</g> preserved as U+0304 combining '
        'macron (NFC); <g ref="char:punc">▪</g> preserved verbatim (2 occurrences across 20 pages); '
        '<hi>/<q>/<sp> wrapper tags stripped; <speaker>/<p>/<l> boundaries joined as single '
        'newlines. Per EEBO-TCP Phase 1 conventions, long ſ is transcribed as modern s, while '
        '16c spelling (u/v, i/j, doe, hym, be/béene) is preserved; running headers (A DIALOGVE, '
        'FOL. X), signatures, and catchwords are excluded from TCP <pb> body transcriptions.'
    ),
    'contamination': (
        'EEBO-TCP Phase 1 (A17158) is public domain (CC0) and widely distributed in GitHub/'
        'OTA text corpora; general-model text pretraining exposure is likely/unknown (image '
        'exposure is less likely because Huntington microfilm scans are ProQuest-gated). '
        'Audited against pinned CHURRO-DS cbeaba69 (see '
        'l83-en-bullein-1564-churro-audit.json).'
    ),
    'gt_origin': 'external-human-verified',
    'track': 'depth',
}


def parse_tcp_pages(xml_text):
    m = re.search(r'<body[^>]*>(.*)</body>', xml_text, flags=re.S)
    if not m:
        raise ValueError('No <body> found in A17158.xml')
    body = m.group(1)
    parts = re.split(r'(<pb\b[^>]*/>)', body)
    pages = []
    for i in range(1, len(parts), 2):
        pb_tag = parts[i]
        content = parts[i + 1]
        facs_m = re.search(r'facs="([^"]+)"', pb_tag)
        if not facs_m:
            continue
        facs = facs_m.group(1)
        n_m = re.search(r'\bn="([^"]+)"', pb_tag)
        n = n_m.group(1) if n_m else ''
        frame = int(facs.rsplit(':', 1)[1])
        pages.append({'frame': frame, 'facs': facs, 'n': n, 'content': content})

    by_frame = {}
    for p in pages:
        by_frame.setdefault(p['frame'], []).append(p)
    result = {}
    for frame, ps in by_frame.items():
        if len(ps) == 2:
            ps[0]['side'] = 'left'
            ps[1]['side'] = 'right'
        else:
            for idx, p in enumerate(ps):
                p['side'] = f's{idx}'
        for p in ps:
            result[(frame, p['side'])] = p
    return result


def extract_reference(raw_xml):
    if '<gap' in raw_xml or '<note' in raw_xml or '<expan' in raw_xml or '<am' in raw_xml or '<ex' in raw_xml:
        raise ValueError('Unexpected <gap>/<note>/<expan> in selected page XML')
    for bad_ch in ('•', '◊', '{', '['):
        if bad_ch in raw_xml:
            raise ValueError(f'Unexpected editorial char {bad_ch!r} in selected page XML')

    s = raw_xml
    # Join end-of-line hyphenated breaks cleanly (remove any surrounding whitespace)
    s = re.sub(r'<g\s+ref="char:EOLhyphen"\s*/>\s*', '', s)
    # Preserve combining macron and punctuation glyphs
    s = re.sub(r'<g\s+ref="char:cmbAbbrStroke"\s*>(.*?)</g>', r'\1', s, flags=re.S)
    s = re.sub(r'<g\s+ref="char:punc"\s*>(.*?)</g>', r'\1', s, flags=re.S)
    # Turn structural block endings/starts into newlines
    s = re.sub(r'</?(?:speaker|p|l|sp)\b[^>]*>', '\n', s)
    # Strip inline formatting tags (<hi>, <q>)
    s = re.sub(r'</?(?:hi|q)\b[^>]*>', '', s)
    if '<' in s or '>' in s:
        raise ValueError(f'Leftover XML tag in extracted text: {s[:200]!r}')
    s = html.unescape(s)
    lines = []
    for raw_line in s.splitlines():
        line = re.sub(r'[ \t]+', ' ', raw_line).strip()
        if line:
            lines.append(line)
    out = unicodedata.normalize('NFC', '\n'.join(lines))
    if len(out) < 350:
        raise ValueError(f'Unexpectedly short page ({len(out)} chars)')
    return out


def crop_half_page(frame_png_path, side):
    """Crop ProQuest bottom banner above the frame border, then split at center divider."""
    with Image.open(frame_png_path) as im:
        gray = im.convert('L')
        w, h = gray.size
        px = gray.tobytes()

        # Find the horizontal dark frame rule above the ProQuest copyright banner (bottom ~100px).
        def row_dark(y):
            off = y * w
            return sum(1 for x in range(w) if px[off + x] < 128) / w

        border_y = h - 62
        best_rule_y = None
        for y in range(h - 35, max(0, h - 110), -1):
            if row_dark(y) > 0.45:
                best_rule_y = y
                break
        if best_rule_y is not None:
            # Walk up past the thick border band to the white interior margin.
            y = best_rule_y
            while y > h - 120 and row_dark(y) > 0.15:
                y -= 1
            border_y = max(int(h * 0.88), y - 2)

        # Locate the vertical center divider inside the middle 16% of width.
        mid_lo, mid_hi = int(w * 0.42), int(w * 0.58)
        best_x, best_score = w // 2, -1.0
        for x in range(mid_lo, mid_hi):
            score = sum(1 for y in range(border_y) if px[y * w + x] < 128) / border_y
            if score > best_score:
                best_score, best_x = score, x

        # Trim a small margin around the black center rule so it doesn't add edge noise.
        margin = 6
        if side == 'left':
            box = (0, 0, max(1, best_x - margin), border_y)
        elif side == 'right':
            box = (min(w - 1, best_x + margin), 0, w, border_y)
        else:
            raise ValueError(f'Unknown side: {side}')

        cropped = im.crop(box)
        # Re-save as lossless 1-bit or grayscale PNG
        import io
        buf = io.BytesIO()
        cropped.save(buf, format='PNG', optimize=True)
        return buf.getvalue(), (box[2] - box[0], box[3] - box[1]), (best_x, border_y, round(best_score, 3))


def extract_all_frames(pdf_path, tmpdir):
    prefix = tmpdir / 'frame'
    subprocess.run(['pdfimages', '-png', str(pdf_path), str(prefix)], check=True)
    return sorted(tmpdir.glob('frame-*.png'))


def stage(xml_path, pdf_path, output, *, verify=True):
    xml_bytes = xml_path.read_bytes()
    xml_sha = sha256(xml_bytes).hexdigest()
    if xml_sha != TCP_SHA256:
        raise ValueError(f'TCP A17158.xml digest differs: {xml_sha}')
    pdf_sha = sha256(pdf_path.read_bytes()).hexdigest()
    if pdf_sha != PDF_SHA256:
        raise ValueError(f'Source PDF digest differs: {pdf_sha}')

    tcp_pages = parse_tcp_pages(xml_bytes.decode('utf-8'))
    staged = []
    with tempfile.TemporaryDirectory(prefix='l83-bullein-') as td:
        tmpdir = Path(td)
        frames = extract_all_frames(pdf_path, tmpdir)
        if len(frames) != 105:
            raise ValueError(f'Expected 105 PDF frames, got {len(frames)}')
        for frame_num, side, expected_n in SELECTED_PAGES:
            page = tcp_pages[(frame_num, side)]
            if page['n'] != expected_n:
                raise ValueError(f'Frame {frame_num} {side}: expected n={expected_n!r}, got {page["n"]!r}')
            text = extract_reference(page['content'])
            frame_png = tmpdir / f'frame-{frame_num - 1:03d}.png'
            img_bytes, (cw, ch), (div_x, border_y, div_score) = crop_half_page(frame_png, side)
            if cw < 600 or ch < 1000:
                raise ValueError(f'Unexpected cropped size {cw}x{ch} for frame {frame_num} {side}')
            side_code = 'v' if side == 'left' else 'r'
            page_id = f'bullein1564-f{frame_num:03d}{side_code}'
            staged.append(E.StagedPage(page_id, img_bytes, text, {
                'item_url': 'https://www.proquest.com/eebo/books/dialogue-bothe-pleasaunte-pietifull-wherein-is/docview/2240894405/sem-2?accountid=14026',
                'reference_url': TCP_URL,
                'reference_source_sha256': xml_sha,
                'source_image_sha256': pdf_sha,
                'tcp_facs': page['facs'],
                'printed_folio': expected_n or f'f{frame_num:03d}v',
                'opening_frame': frame_num,
                'opening_side': side,
                'crop_div_x': div_x,
                'crop_border_y': border_y,
                'crop_div_score': div_score,
            }))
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
