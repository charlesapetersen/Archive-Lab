#!/usr/bin/env python3
"""Stage DBNL's 1945 Papiamentu–Dutch dictionary, printed pages 14–53."""
from argparse import ArgumentParser
from collections import defaultdict
from hashlib import file_digest, sha256
import json
from pathlib import Path
import unicodedata
import xml.etree.ElementTree as ET

from pypdf import PdfReader

import gt_integrity as gt


STRATUM = 'L74'
SOURCE = 'dbnl-jans550dicc01-1945'
TITLE = 'Diccionario Papiamentu Holandes (G. P. Jansen, first edition, 1945)'
PDF_URL = 'https://www.dbnl.org/arch/jans550dicc01_01/pag/jans550dicc01_01.pdf'
TEI_URL = 'https://www.dbnl.org/nieuws/xml.php?id=jans550dicc01'
EDITION_URL = 'https://www.dbnl.org/titels/titel.php?id=jans550dicc01'
PDF_SHA256 = '50efede8688f710bbbdc43ff7ba17982d0a7564f60b68f1f17985a5e3aaf9a9b'
TEI_SHA256 = 'a1310e94700c89a7a2f0f2a63d65274696985c60eca76860f73851d412e20d84'
DRAW = tuple(range(14, 54))
CONVENTION = (
    'Consecutive main dictionary pages after the editorial heading on p. 13. Split the '
    'published diplomatic TEI at its page breaks, including those inside dictionary entries. '
    'Keep headings and original entry text, flatten inline styling, collapse whitespace within '
    'each entry or fragment, and apply NFC. Omit page numbers and retain both languages.'
)


def extract_tei(path):
    body = ET.parse(path).find('./text/body')
    if body is None:
        raise ValueError('Expected DBNL TEI.2 text/body')
    markers = list(body.iter('pb'))
    if len(markers) != 176 or [marker.get('n') for marker in markers[17:57]] != [
        str(number) for number in DRAW
    ]:
        raise ValueError('Unexpected DBNL physical-to-printed page sequence')

    lines = defaultdict(list)
    fragments = []
    page = None
    selected = {str(number) for number in DRAW}

    def flush():
        line = ' '.join(''.join(fragments).split())
        if line and page in selected:
            lines[page].append(unicodedata.normalize('NFC', line))
        fragments.clear()

    def walk(element):
        nonlocal page
        if element.tag == 'pb':
            flush()
            page = element.get('n')
            return
        if page in selected and element.tag not in {'div', 'list', 'head', 'label', 'item', 'hi'}:
            raise ValueError(f'Unexpected TEI element {element.tag} on printed p. {page}')
        block = element.tag in {'head', 'label', 'item'}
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
    if set(lines) != selected or any(len(page_lines) < 25 for page_lines in lines.values()):
        raise ValueError('Missing or unusually short dictionary page')
    return {int(number): '\n'.join(page_lines) + '\n' for number, page_lines in lines.items()}


def stage(pdf_path, tei_path, output):
    for path, expected in ((pdf_path, PDF_SHA256), (tei_path, TEI_SHA256)):
        with path.open('rb') as stream:
            if file_digest(stream, 'sha256').hexdigest() != expected:
                raise ValueError(f'Source bytes changed: {path.name}')
    text = extract_tei(tei_path)
    pdf = PdfReader(pdf_path)
    if len(pdf.pages) != 176:
        raise ValueError('Unexpected DBNL facsimile page count')

    pages = output / 'pages'
    pages.mkdir(parents=True)
    rows = []
    for number in DRAW:
        pdf_page = number + 4
        page = pdf.pages[pdf_page - 1]
        # The searchable PDF layer is used only to check the printed folio number.
        page_numbers = {line.strip() for line in page.extract_text().splitlines()}
        if str(number) not in page_numbers:
            raise ValueError(f'Printed p. {number} missing from facsimile page {pdf_page}')
        (image,) = page.images
        stream = image.indirect_reference.get_object()
        if stream['/Filter'] != '/DCTDecode' or page.rotation:
            raise ValueError(f'Expected one upright JPEG on facsimile page {pdf_page}')
        jpeg = stream.get_data()

        page_id = f'jans550dicc01-p{number:03d}'
        truth = text[number].encode('utf-8')
        if any(unicodedata.category(char) in {'Co', 'Cc'} for char in text[number] if char != '\n'):
            raise ValueError(f'Unexpected character category on printed p. {number}')
        (pages / f'{page_id}.jpg').write_bytes(jpeg)
        (pages / f'{page_id}.txt').write_bytes(truth)
        rows.append({
            'collection': TITLE,
            'contamination': 'Public DBNL edition and institutional scan mirrors; model exposure is '
                             'unknown. See the pinned CHURRO-DS and other source inventory checks.',
            'convention': CONVENTION,
            'edition_url': EDITION_URL,
            'era': '1945',
            'gt_origin': 'external-human-verified',
            'height': int(stream['/Height']),
            'image_sha256': sha256(jpeg).hexdigest(),
            'image_url': f'{PDF_URL}#page={pdf_page}',
            'item_url': f'{PDF_URL}#page={pdf_page}',
            'kind': 'Printed bilingual dictionary',
            'language': 'Papiamentu / Dutch',
            'licence': 'DBNL: potentially copyright protected; scholarly benchmark use only.',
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
            'source_place': 'Willemstad, Curaçao',
            'stratum': STRATUM,
            'truth_chars': len(text[number]),
            'truth_sha256': sha256(truth).hexdigest(),
            'width': int(stream['/Width']),
        })

    (output / 'source-pairs.jsonl').write_text(
        ''.join(json.dumps(row, ensure_ascii=False, sort_keys=True) + '\n' for row in rows),
        encoding='utf-8',
    )
    return rows


def main():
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
