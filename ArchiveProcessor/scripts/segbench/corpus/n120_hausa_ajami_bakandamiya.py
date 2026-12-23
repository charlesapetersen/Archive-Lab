"""Freeze 23 Hausa Ajami offset-lithograph pages from Bakandamiya (Kano, 1393 AH / 1973 CE; manual ALTO XML)."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import unicodedata
from xml.etree import ElementTree

from PIL import Image


RECORD = 'https://zenodo.org/records/20392539'
SOURCE = 'ajami-htr-bakandamiya'
ARCHIVE_MD5 = '16a4453e6a8192c88b6a071bcb79e2d9'
MEMBER_DIR = 'Hausa/Bakandamiya/manual'
PREFIX = 'Infiraji_9.pdf_page_'
# PDF pages 1 (pink outer cover) and 2 (identical monochrome title page) are excluded;
# PDF pages 3-25 correspond to printed pages 1-23 (including the triangular colophon on p. 23).
START_PDF_PAGE = 3
END_PDF_PAGE = 25
EXPECTED_COUNT = 23
CONVENTION = (
    'Full offset-lithograph Hausa Ajami poetry page (printed in Kano, 1393 AH / 1973 CE). '
    'Read all manually annotated lines in ALTO TextBlock order (top to bottom, right-to-left '
    'two-column verse plus any section heading, catchword, colophon, and printed page number '
    'when annotated), retaining extended Hausa Ajami Unicode characters (e.g. U+069F, U+06A2, '
    'U+06A7, U+0752, U+08BD, U+08F8), vocalization, and verse markers. Skip blank annotations '
    'and keep the text in Arabic script (NFC normalized).'
)


def read_alto(path: Path):
    alto = ElementTree.parse(path)
    page = alto.find('./{*}Layout/{*}Page')
    if page is None:
        raise ValueError(f'{path.name}: no Page element found')
    filename = alto.findtext('.//{*}sourceImageInformation/{*}fileName')
    png_name = path.with_suffix('.png').name
    if filename and Path(filename).name != png_name:
        raise ValueError(f'{path.name}: ALTO names {filename!r}, expected {png_name!r}')
    blocks = page.findall('.//{*}TextBlock')
    if not blocks:
        raise ValueError(f'{path.name}: no TextBlock found')
    lines = []
    for block in blocks:
        for line in block.findall('./{*}TextLine'):
            words = (node.attrib['CONTENT'] for node in line.findall('./{*}String'))
            text = ' '.join(' '.join(words).split())
            if text:
                lines.append((int(line.attrib['VPOS']), text))
    if len(lines) < 5:
        raise ValueError(f'{path.name}: only {len(lines)} non-empty lines')
    if len(blocks) == 1:
        if lines != sorted(lines, key=lambda item: item[0]):
            lines.sort(key=lambda item: item[0])
    text = unicodedata.normalize('NFC', '\n'.join(t for _, t in lines))
    if len(text) < 500:
        raise ValueError(f'{path.name}: too short ({len(text)} chars)')
    for bad in '<>[]_?':
        if bad in text:
            raise ValueError(f'{path.name}: unexpected markup char {bad!r}')
    return (int(page.attrib['WIDTH']), int(page.attrib['HEIGHT'])), text, len(lines)


def freeze(source: Path, stage: Path, stratum: str = 'N120'):
    pages = stage / 'pages'
    pages.mkdir(parents=True, exist_ok=True)
    pattern = re.compile(re.escape(PREFIX) + r'(\d+)\.xml$')
    matched = []
    for p in source.iterdir():
        m = pattern.match(p.name)
        if m:
            num = int(m.group(1))
            if START_PDF_PAGE <= num <= END_PDF_PAGE:
                matched.append((num, p))
    matched.sort(key=lambda x: x[0])
    if len(matched) != EXPECTED_COUNT:
        raise ValueError(f'Expected {EXPECTED_COUNT} XMLs ({START_PDF_PAGE}-{END_PDF_PAGE}), found {len(matched)}')

    rows = []
    for pdf_num, alto in matched:
        printed_page = pdf_num - START_PDF_PAGE + 1
        size, text, line_count = read_alto(alto)
        original = alto.with_suffix('.png')
        if not original.exists():
            raise FileNotFoundError(f'Missing image {original}')
        raw = original.read_bytes()
        with Image.open(original) as scan:
            if scan.size != size or scan.format != 'PNG':
                raise ValueError(f'{original.name}: format={scan.format} size={scan.size}, ALTO={size}')
            scan.verify()
        page_id = f'bakandamiya_p{printed_page:02d}'
        stem = pages / f'{SOURCE}__{page_id}'
        shutil.copyfile(original, stem.with_suffix('.png'))
        truth = (text + '\n').encode('utf-8')
        stem.with_suffix('.txt').write_bytes(truth)
        rows.append(dict(
            stratum=stratum,
            source=SOURCE,
            page_id=page_id,
            source_page=printed_page,
            collection='Bakandamiya — Waƙar ƙarshen zamani (Hausa Ajami offset lithograph, Yan Tandu, Kano, 1393 AH / 1973 CE)',
            language='Hausa',
            script='Arab',
            era='Late 20th-century West African offset lithograph (1393 AH / 1973 CE)',
            document_date='1393 AH / 1973 CE (printed at the expense of Alhaji Muhammad al-Bashir na Alhaji Sa\'d, Yan Tandu, Kano)',
            document_type='Calligraphic offset-lithograph Ajami poetry booklet',
            kind='Calligraphic offset-lithograph Ajami poetry booklet',
            publication_city='Kano',
            publication_country='Nigeria',
            item_url=f'{RECORD}/files/Hausa.zip?member=Bakandamiya',
            reference_url=f'{RECORD}#description',
            source_archive='Hausa.zip',
            source_archive_md5=ARCHIVE_MD5,
            source_image_member=f'{MEMBER_DIR}/{original.name}',
            source_alto_member=f'{MEMBER_DIR}/{alto.name}',
            source_alto_sha256=sha256(alto.read_bytes()).hexdigest(),
            licence='Yousuf et al., Ajami Handwritten Text Recognition Dataset v2, CC BY 4.0; '
                    '1393 AH / 1973 CE Kano offset-lithograph booklet distributed via Boston University '
                    'African Ajami Library / Ajami HTR v2 (note: upstream zip filenames erroneously '
                    'read Infiraji_9.pdf_page_*.png; cover confirms Bakandamiya).',
            convention=CONVENTION,
            contamination='Public HTR dataset (Ajami HTR v2, Zenodo 20392539); '
                          'exclude Hausa/Ajami HTR models trained on Zenodo 20392539 or 15691686. '
                          f'See the {stratum} CHURRO-DS audit.',
            publish_image=False,
            licence_permits_images=True,
            track='breadth',
            width=size[0],
            height=size[1],
            truth_lines=line_count,
            image_sha256=sha256(raw).hexdigest(),
            truth_sha256=sha256(truth).hexdigest(),
            truth_chars=len(text),
        ))
    (stage / 'source-pairs.jsonl').write_text(
        ''.join(json.dumps(row, ensure_ascii=False, sort_keys=True) + '\n' for row in rows),
        encoding='utf-8',
    )
    print(f'{len(rows)} pages frozen for {stratum} ({sum(r["truth_lines"] for r in rows)} lines, '
          f'{sum(r["truth_chars"] for r in rows)} chars).')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Directory containing extracted Bakandamiya PNG and ALTO XML files.')
    parser.add_argument('stage', type=Path, help='Output directory for the frozen pairs.')
    parser.add_argument('--stratum', default='N120', help='Stratum ID (default: N120).')
    args = parser.parse_args()
    freeze(args.source, args.stage, args.stratum)
