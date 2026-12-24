#!/usr/bin/env python3
"""Stage DBNL's 1997 Sranan Tongo print edition of Sranan Anansi tori (pp. 1-10, 12-26)."""
from argparse import ArgumentParser
from collections import defaultdict
from hashlib import file_digest, sha256
import json
from pathlib import Path
import unicodedata
import xml.etree.ElementTree as ET

from pypdf import PdfReader

import gt_integrity as gt


STRATUM = 'L146'
SOURCE = 'dbnl-hecb001sran02-1997'
TITLE = 'Sranan Anansi tori (Heloise Hecbert, 7th rev. ed., Paramaribo, 1997)'
PDF_URL = 'https://www.dbnl.org/arch/hecb001sran02_01/pag/hecb001sran02_01.pdf'
TEI_URL = 'https://www.dbnl.org/nieuws/xml.php?id=hecb001sran02'
EDITION_URL = 'https://www.dbnl.org/tekst/hecb001sran02_01/colofon.php'
PDF_SHA256 = '306d186ddb2ab873704f9b6abdf840be331860237f16b243e595ed4c26e73d16'
TEI_SHA256 = '9f019d47c528d044fc6369c25fcf647b6f30a34db7c826358aee82b9d06ca9b6'
DRAW = tuple(range(1, 11)) + tuple(range(12, 27))
CONVENTION = (
    'All 25 Sranan Tongo text pages (printed pp. 1-10 and 12-26; p. 11 is a full-page '
    'captionless illustration; pp. 29-44 are the Dutch translation). Split the published '
    'diplomatic DBNL TEI at its <pb> markers, keep headings and paragraphs in original '
    'Sranan Tongo spelling, skip captionless <figure>/<xptr> elements, collapse whitespace '
    'within each paragraph, apply NFC, and omit printed page numbers. DBNL house style '
    'encodes the print double quotation marks as single typographic quotes.'
)


def extract_tei(path: Path) -> dict[int, str]:
    body = ET.parse(path).find('./text/body')
    if body is None:
        raise ValueError('Expected DBNL TEI.2 text/body')
    markers = list(body.iter('pb'))
    if len(markers) != 52:
        raise ValueError(f'Expected 52 <pb> markers, found {len(markers)}')
    expected_seq = [str(n) for n in range(1, 27)]
    actual_seq = [m.get('n') for m in markers[6:32]]
    if actual_seq != expected_seq:
        raise ValueError(f'Unexpected DBNL physical-to-printed page sequence: {actual_seq[:10]}')

    lines: dict[str, list[str]] = defaultdict(list)
    fragments: list[str] = []
    page: str | None = None
    selected = {str(n) for n in DRAW}

    def flush() -> None:
        line = ' '.join(''.join(fragments).split())
        if line and page in selected:
            lines[page].append(unicodedata.normalize('NFC', line))
        fragments.clear()

    def walk(element: ET.Element) -> None:
        nonlocal page
        if element.tag == 'pb':
            flush()
            page = element.get('n')
            return
        if element.tag == 'figure':
            if page in selected and any(fragment.strip() for fragment in element.itertext()):
                raise ValueError(f'Unexpected figure text on printed p. {page}')
            flush()
            return
        if page in selected and element.tag not in {'div', 'head', 'p', 'hi'}:
            raise ValueError(f'Unexpected TEI element <{element.tag}> on printed p. {page}')
        block = element.tag in {'head', 'p'}
        if block:
            flush()
        fragments.append(element.text or '')
        for child in element:
            walk(child)
            fragments.append(child.tail or '')
        if block:
            flush()

    walk(body)
    flush()
    if set(lines) != selected:
        missing = sorted(selected - set(lines))
        raise ValueError(f'Missing expected Sranan Tongo pages: {missing}')
    out = {int(n): '\n'.join(page_lines) + '\n' for n, page_lines in lines.items()}
    if any(len(text) < 200 for text in out.values()):
        short = {n: len(t) for n, t in out.items() if len(t) < 200}
        raise ValueError(f'Unusually short page(s): {short}')
    return out


def stage(pdf_path: Path, tei_path: Path, output: Path) -> list[dict]:
    for path, expected in ((pdf_path, PDF_SHA256), (tei_path, TEI_SHA256)):
        with path.open('rb') as stream:
            actual = file_digest(stream, 'sha256').hexdigest()
            if actual != expected:
                raise ValueError(f'Source bytes changed for {path.name}: {actual} != {expected}')

    text = extract_tei(tei_path)
    pdf = PdfReader(pdf_path)
    if len(pdf.pages) != 52:
        raise ValueError(f'Expected 52 PDF pages, found {len(pdf.pages)}')

    pages = output / 'pages'
    pages.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    for number in DRAW:
        pdf_page = number + 6
        page = pdf.pages[pdf_page - 1]
        (image,) = page.images
        stream = image.indirect_reference.get_object()
        filt = stream['/Filter']
        is_jpeg = filt == '/DCTDecode' or (isinstance(filt, list) and list(filt) == ['/DCTDecode'])
        if not is_jpeg or page.rotation:
            raise ValueError(f'Expected one upright JPEG on facsimile page {pdf_page}')
        jpeg = stream.get_data()

        page_id = f'hecb001sran02-p{number:03d}'
        truth_str = text[number]
        if any(unicodedata.category(ch) in {'Co', 'Cc'} for ch in truth_str if ch != '\n'):
            raise ValueError(f'Unexpected character category on printed p. {number}')
        truth = truth_str.encode('utf-8')
        (pages / f'{page_id}.jpg').write_bytes(jpeg)
        (pages / f'{page_id}.txt').write_bytes(truth)
        rows.append({
            'collection': TITLE,
            'contamination': (
                'Public DBNL edition (2023) and KITLV Leiden scan (M 1997 A 3437). No known '
                'overlap in the pinned CHURRO-DS audit or screened public source lists. '
                'Exposure through undisclosed training sets remains unknown.'
            ),
            'convention': CONVENTION,
            'edition_url': EDITION_URL,
            'era': '1997',
            'gt_origin': 'external-human-verified',
            'height': int(stream['/Height']),
            'image_sha256': sha256(jpeg).hexdigest(),
            'image_url': f'{PDF_URL}#page={pdf_page}',
            'item_url': f'{PDF_URL}#page={pdf_page}',
            'kind': 'Printed Sranan Tongo folktale book',
            'language': 'Sranan Tongo',
            'licence': (
                'DBNL labels the edition copyright protected. The original colophon records '
                '© 1983 Instituut voor Taalwetenschap (SIL), all rights reserved for the 1997 '
                'revised edition. Private benchmark evaluation only.'
            ),
            'licence_permits_images': False,
            'over_cap': False,
            'page_id': page_id,
            'printed_page': number,
            'publish_image': False,
            'reference_source_sha256': TEI_SHA256,
            'reference_url': TEI_URL,
            'script': 'Latn',
            'source': SOURCE,
            'source_pdf_page': pdf_page,
            'source_pdf_sha256': PDF_SHA256,
            'source_place': 'Paramaribo, Suriname',
            'stratum': STRATUM,
            'truth_chars': len(truth_str),
            'truth_sha256': sha256(truth).hexdigest(),
            'width': int(stream['/Width']),
        })

    (output / 'source-pairs.jsonl').write_text(
        ''.join(json.dumps(row, ensure_ascii=False, sort_keys=True) + '\n' for row in rows),
        encoding='utf-8',
    )
    return rows


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--pdf', required=True, type=Path)
    parser.add_argument('--tei', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    rows = stage(args.pdf, args.tei, args.out)
    print(f'{len(rows)} pages, {sum(row["truth_chars"] for row in rows):,} characters')
    print(f'Draw digest: {gt.draw_digest(rows)}')


if __name__ == '__main__':
    main()
