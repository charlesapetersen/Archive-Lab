#!/usr/bin/env python3
"""Stage 30 clean body pages of Daniel Defoe's The Chimera (London, 1720).

Images: Gale ECCO microfilm PDF (CW0103788455.pdf, ESTC T56874 / DOCNO CW103788455),
downloaded privately via Stanford Libraries institutional access (private benchmark
storage only; publish_image=false).
Transcription: ECCO-TCP Phase I TEI XML, K050274.000.xml (CC0 1.0 Universal), which
preserves original 18th-century long-s (ſ) and printer spelling verbatim.
"""

import argparse
from hashlib import sha256
import html
import io
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata

from PIL import Image

STRATUM = 'L161'
SOURCE = 'ecco-tcp-k050274-defoe-chimera-1720'
PDF_SHA256 = 'd4650878c1920edeb0f8ffe58a8b282c7c28550763c64f48f2a05c1ecd9b8a70'
TCP_SHA256 = 'fa49706b3f0375fe557f8022069fbbf4204d0bff90d437ca9d7c723011e394b9'
TCP_URL = 'https://raw.githubusercontent.com/TextCreationPartnership/K050274.000/master/K050274.000.xml'
EDITION_URL = 'https://github.com/TextCreationPartnership/K050274.000'
ITEM_URL = 'https://go.gale.com/ps/retrieve.do?docId=GALE%7CCW0103788455&prodId=ECCO'
EXPECTED_PDF_PAGES = 76
EXPECTED_PB_IN_BODY = 74
TARGET_PAGES = 30
MIN_CHARS = 500

BAD_TAGS = {
    'gap', 'note', 'unclear', 'figure', 'table', 'g',
    'expan', 'am', 'ex', 'add', 'del', 'floatingText', 'list', 'item',
}

FIELDS = {
    'stratum': STRATUM,
    'source': SOURCE,
    'collection': (
        'Daniel Defoe, The Chimera: or, the French Way of Paying National Debts, Laid Open '
        '(London: Printed for T. Warner, 1720; ESTC T56874 / Gale ECCO CW0103788455 / '
        'ECCO-TCP K050274.000)'
    ),
    'language': 'English',
    'script': 'Latn',
    'era': '1720 (18th-century British financial print on microfilm)',
    'kind': 'Printed 18th-century financial treatise with long-s and figures (degraded microfilm)',
    'licence': (
        'Transcription: ECCO-TCP Phase I (K050274.000), CC0 1.0 Universal. '
        'Images: Gale Eighteenth Century Collections Online (CW0103788455, microfilm scan), '
        'private benchmark storage only; publish_image=false.'
    ),
    'edition_url': EDITION_URL,
    'item_url': ITEM_URL,
    'reference_url': TCP_URL,
    'reference_source_sha256': TCP_SHA256,
    'publication_city': 'London',
    'publication_country': 'United Kingdom',
    'publish_image': False,
    'convention': (
        'Thirty clean interior body pages from ECCO-TCP Phase I K050274.000.xml paired 1-to-1 '
        'with the corresponding 1-bit CCITT microfilm page images extracted losslessly via '
        'pdfimages from Gale ECCO PDF CW0103788455.pdf (PDF pp. 1–75 map 1-to-1 to XML '
        'facs tcp:0040400500:1..75; PDF p. 76 is the Gale citation sheet). Selection rule: '
        'every <body> <pb> with >=500 characters and zero <gap>/<note>/<unclear>/<figure>/'
        '<table>/<list>/<item>/<floatingText>/<expan>/<am>/<ex>/<add>/<del>/non-EOLhyphen <g> tags '
        '(49 eligible); select all 25 clean pages containing numeric figures plus the first '
        '5 remaining clean pages, ordered by frame number. XML conversion: '
        '<g ref="char:EOLhyphen"/> removed to join line-broken words; block wrapper tags '
        '(<p>, <div>, <head>, <q>, <opener>, <dateline>, <date>, <closer>, <signed>, '
        '<trailer>, <seg>) mapped to newlines; <hi> stripped; HTML entities unescaped; '
        'whitespace collapsed per line; NFC normalized. Original 18th-century long-s (ſ) '
        'and printer spellings/typos are preserved verbatim as keyed in ECCO-TCP; running '
        'page-number headers and catchwords are excluded from TCP <pb> body transcriptions.'
    ),
    'contamination': (
        'ECCO-TCP Phase I (K050274.000) is public domain (CC0) and widely mirrored in '
        'GitHub/OTA text corpora, so general-model text pretraining exposure is likely/unknown. '
        'Gale ECCO microfilm images are subscription-gated and less likely to be widely '
        'exposed in public image pretraining. Audited against pinned CHURRO-DS in '
        'L161-churro-audit.json.'
    ),
    'gt_origin': 'external-human-verified',
    'track': 'depth',
}


def parse_body_pages(xml_text):
    """Return list of (frame, printed_n, raw_xml) for every <pb> inside <body>."""
    m = re.search(r'<body\b[^>]*>(.*)</body>', xml_text, flags=re.S)
    if not m:
        raise ValueError('No <body> found in XML')
    body = m.group(1)
    parts = re.split(r'(<pb\b[^>]*/?>)', body)
    pages = []
    for tag, content in zip(parts[1::2], parts[2::2]):
        fm = re.search(r'facs="tcp:\d+:(\d+)"', tag)
        if not fm:
            raise ValueError(f'Missing facs in <pb>: {tag}')
        frame = int(fm.group(1))
        nm = re.search(r'n="([^"]+)"', tag)
        printed_n = nm.group(1) if nm else ''
        pages.append((frame, printed_n, content))
    return pages


def is_clean_xml(raw_xml):
    s = re.sub(r'<g\s+ref="char:EOLhyphen"\s*/>\s*', '', raw_xml)
    tags = set(re.findall(r'</?([a-zA-Z0-9_]+)\b', s))
    return not (tags & BAD_TAGS)


def extract_reference(raw_xml):
    s = re.sub(r'<g\s+ref="char:EOLhyphen"\s*/>\s*', '', raw_xml)
    tags = set(re.findall(r'</?([a-zA-Z0-9_]+)\b', s))
    bad = tags & BAD_TAGS
    if bad:
        raise ValueError(f'Disallowed XML tags present: {sorted(bad)}')
    s = re.sub(
        r'</?(?:div|p|head|q|opener|dateline|date|closer|signed|trailer|seg)\b[^>]*>',
        '\n',
        s,
    )
    s = re.sub(r'</?hi\b[^>]*>', '', s)
    if '<' in s:
        raise ValueError(f'Leftover XML tag: {s[:200]!r}')
    lines = (' '.join(line.split()) for line in html.unescape(s).splitlines())
    return unicodedata.normalize('NFC', '\n'.join(line for line in lines if line))


def select_pages(body_pages, target=TARGET_PAGES, min_chars=MIN_CHARS):
    eligible = []
    for frame, printed_n, raw_xml in body_pages:
        if not is_clean_xml(raw_xml):
            continue
        text = extract_reference(raw_xml)
        if len(text) < min_chars:
            continue
        has_digit = any(ch.isdigit() for ch in text)
        eligible.append((frame, printed_n, text, has_digit))
    with_digits = [p for p in eligible if p[3]]
    without_digits = [p for p in eligible if not p[3]]
    chosen = list(with_digits)
    if len(chosen) < target:
        chosen.extend(without_digits[: target - len(chosen)])
    chosen = chosen[:target]
    chosen.sort(key=lambda p: p[0])
    if len(chosen) != target:
        raise ValueError(f'Expected {target} selected pages, got {len(chosen)}')
    return chosen


def extract_page_png(pdf_path, frame, workdir):
    prefix = workdir / f'img_{frame:03d}'
    subprocess.run(
        ['pdfimages', '-png', '-f', str(frame), '-l', str(frame), str(pdf_path), str(prefix)],
        check=True,
    )
    matches = sorted(workdir.glob(f'img_{frame:03d}-*.png'))
    if len(matches) != 1:
        raise ValueError(f'Expected 1 embedded image on PDF page {frame}, found {len(matches)}')
    with Image.open(matches[0]) as im:
        gray = im.convert('L')
        w, h = gray.size
        buf = io.BytesIO()
        gray.save(buf, format='PNG', optimize=True)
    return buf.getvalue(), w, h


def stage(xml_path, pdf_path, output_dir, *, verify=True):
    xml_bytes = xml_path.read_bytes()
    pdf_bytes = pdf_path.read_bytes()
    if verify:
        got_xml = sha256(xml_bytes).hexdigest()
        if got_xml != TCP_SHA256:
            raise ValueError(f'XML SHA-256 mismatch: {got_xml} != {TCP_SHA256}')
        got_pdf = sha256(pdf_bytes).hexdigest()
        if got_pdf != PDF_SHA256:
            raise ValueError(f'PDF SHA-256 mismatch: {got_pdf} != {PDF_SHA256}')

    body_pages = parse_body_pages(xml_bytes.decode('utf-8'))
    if verify and len(body_pages) != EXPECTED_PB_IN_BODY:
        raise ValueError(f'Expected {EXPECTED_PB_IN_BODY} body <pb> tags, got {len(body_pages)}')

    selected = select_pages(body_pages)
    output_dir.mkdir(parents=True, exist_ok=True)
    pages_dir = output_dir / 'pages'
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    with tempfile.TemporaryDirectory() as td:
        workdir = Path(td)
        for frame, printed_n, truth, has_digit in selected:
            page_id = f'defoe1720-f{frame:03d}'
            png_bytes, w, h = extract_page_png(pdf_path, frame, workdir)
            txt_bytes = (truth + '\n').encode('utf-8')
            img_name = f'{SOURCE}__{page_id}.png'
            txt_name = f'{SOURCE}__{page_id}.txt'
            (pages_dir / img_name).write_bytes(png_bytes)
            (pages_dir / txt_name).write_bytes(txt_bytes)

            row = dict(FIELDS)
            row.update({
                'page_id': page_id,
                'pdf_page': frame,
                'printed_page': printed_n,
                'tcp_facs': f'tcp:0040400500:{frame}',
                'has_digits': has_digit,
                'width': w,
                'height': h,
                'image_sha256': sha256(png_bytes).hexdigest(),
                'truth_sha256': sha256(txt_bytes).hexdigest(),
                'truth_chars': len(truth),
                'source_image_sha256': PDF_SHA256,
            })
            rows.append(row)

    pairs_path = output_dir / 'source-pairs.jsonl'
    with pairs_path.open('w', encoding='utf-8') as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + '\n')

    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--xml', type=Path, required=True)
    ap.add_argument('--pdf', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--no-verify', action='store_true')
    args = ap.parse_args()
    rows = stage(args.xml, args.pdf, args.out, verify=not args.no_verify)
    total_chars = sum(r['truth_chars'] for r in rows)
    n_digits = sum(1 for r in rows if r['has_digits'])
    print(f'Staged {len(rows)} pages to {args.out} ({total_chars} chars, {n_digits} w/ digits)')


if __name__ == '__main__':
    main()
