"""Freeze 23 Wolof Ajami manuscript pages from Qasidak Wolofalu Maam Jaaratul Laahi (manual ALTO XML)."""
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
SOURCE = 'ajami-htr-maam-jaara'
ARCHIVE_MD5 = '94bead235f1ebf305699e89e7c7b1697'
MEMBER_DIR = 'Wolof/A Wolof Poem Praising Maam Jaaratul Laahi/manual'
PREFIX = 'A_Wolof_Poem_Praising_Maam_Jaaratul_Laahi_Qasidak_Wolofalu_Maam_Jaaratul_Laahi.pdf_page_'
FIRST_PAGE = 2
LAST_PAGE = 24
EXPECTED_COUNT = 23
CONVENTION = (
    'Full handwritten Wolof Ajami poetry manuscript page. Read all manually annotated '
    'lines in ALTO TextBlock/TextLine reading order (body poem lines top to bottom, '
    'followed by any left-margin gloss on pp. 3/13, catchword, and bottom page numeral; '
    'decorative title cover p. 1 and bleed-through verso p. 25 excluded). Retain Wolof '
    'Ajami letters and extended Arabic Unicode characters (e.g. U+068E, U+06A2, U+06A7, '
    'U+06A9, U+0751, U+0763, U+08BD, U+08C5, U+08F8, U+08FB, U+08FD), vocalization, and '
    'Arabic-script text NFC-normalized.'
)


def read_alto(path: Path):
    alto = ElementTree.parse(path)
    page = alto.find('./{*}Layout/{*}Page')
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
                lines.append(text)
    if len(lines) < 5:
        raise ValueError(f'{path.name}: only {len(lines)} non-empty lines')
    text = unicodedata.normalize('NFC', '\n'.join(lines))
    if len(text) < 300:
        raise ValueError(f'{path.name}: too short ({len(text)} chars)')
    return (int(page.attrib['WIDTH']), int(page.attrib['HEIGHT'])), text, len(lines)


def freeze(source: Path, stage: Path):
    pages = stage / 'pages'
    pages.mkdir(parents=True, exist_ok=True)
    pattern = re.compile(re.escape(PREFIX) + r'(\d+)\.xml$')
    matched = []
    for p in source.iterdir():
        m = pattern.match(p.name)
        if m:
            num = int(m.group(1))
            if FIRST_PAGE <= num <= LAST_PAGE:
                matched.append((num, p))
    matched.sort(key=lambda x: x[0])
    if len(matched) != EXPECTED_COUNT:
        raise ValueError(f'Expected {EXPECTED_COUNT} XMLs ({FIRST_PAGE}-{LAST_PAGE}), found {len(matched)}')

    rows = []
    for number, alto in matched:
        size, text, line_count = read_alto(alto)
        original = alto.with_suffix('.png')
        if not original.exists():
            raise FileNotFoundError(f'Missing image {original}')
        raw = original.read_bytes()
        with Image.open(original) as scan:
            if scan.size != size or scan.format != 'PNG':
                raise ValueError(f'{original.name}: format={scan.format} size={scan.size}, ALTO={size}')
            scan.verify()
        folio = number - 1  # PDF page 2 is manuscript folio 1; PDF page 24 is folio 23
        page_id = f'maam_jaara_p{folio:02d}'
        stem = pages / f'{SOURCE}__{page_id}'
        shutil.copyfile(original, stem.with_suffix('.png'))
        truth = (text + '\n').encode('utf-8')
        stem.with_suffix('.txt').write_bytes(truth)
        rows.append(dict(
            stratum='N83',
            source=SOURCE,
            page_id=page_id,
            source_page=number,
            printed_folio=str(folio),
            collection='Qasidak Wolofalu Maam Jaaratul Laahi — Serigne Muusaa Ka (Wolof Ajami poem)',
            language='Wolof',
            script='Arab',
            era='Early-mid 20th c. composition (Serigne Muusaa Ka, 1889–1963; undated hand-copied pamphlet)',
            document_date='Undated manuscript pamphlet (copied by Ibraahiima Jaakhaate Mookamool; poem composed by Serigne Muusaa Ka, 1889–1963)',
            document_type='Handwritten Ajami poetry manuscript',
            kind='Handwritten Ajami poetry manuscript',
            publication_city='Touba',
            publication_country='Senegal',
            item_url=f'{RECORD}/files/Wolof.zip',
            reference_url=f'{RECORD}#description',
            work_url='https://sites.bu.edu/nehajami/',
            source_archive='Wolof.zip',
            source_archive_md5=ARCHIVE_MD5,
            source_image_member=f'{MEMBER_DIR}/{original.name}',
            source_alto_member=f'{MEMBER_DIR}/{alto.name}',
            source_alto_sha256=sha256(alto.read_bytes()).hexdigest(),
            licence='Yousuf et al., Ajami Handwritten Text Recognition Dataset v2, CC BY 4.0; '
                    'source manuscript scans via Boston University NEH Ajami Project.',
            convention=CONVENTION,
            contamination='Public HTR dataset (Ajami HTR v2, Zenodo 20392539); '
                          'exclude Wolof/Ajami HTR models trained on Zenodo 20392539 or 15691686. '
                          'See the N83 CHURRO-DS audit.',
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
    print(f'{len(rows)} pages frozen ({sum(r["truth_lines"] for r in rows)} lines, '
          f'{sum(r["truth_chars"] for r in rows)} chars).')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Directory containing extracted Maam Jaaratul Laahi PNG and ALTO XML files.')
    parser.add_argument('stage', type=Path, help='Output directory for the frozen pairs.')
    args = parser.parse_args()
    freeze(args.source, args.stage)
