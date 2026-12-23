"""Freeze 11 Fulfulde (Pular) Ajami manuscript pages from Gandal Fii Rewugol Alla (Zenodo 20392539; manual ALTO XML)."""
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
SOURCE = 'ajami-htr-gandal-fii-rewugol-alla'
ARCHIVE_MD5 = '4621cd99a1edbb6cab22dd024bb4dd27'
MEMBER_DIR = 'Fulfulde/Knowledge to Follow God (Gandal Fii Rewugol Alla)/manual'
PREFIX = 'Knowledge_to_Follow_God_Gandal_Fii_Rewugol_Alla.pdf_page_'
START_PAGE = 1
END_PAGE = 11
EXPECTED_COUNT = 11
CONVENTION = (
    'Full handwritten bilingual Arabic / Fulfulde (Pular) Ajami manuscript page '
    '(Knowledge to Follow God / Gandal Fii Rewugol Alla, West African / Fuuta Jaloo tradition). '
    'Read all manually annotated lines in top-to-bottom order (by ALTO VPOS, including '
    'archival page number and catchword when annotated), retaining extended Ajami Unicode '
    'characters (e.g. U+06A2, U+06A9, U+06D2, U+0876-U+087D, U+08BD, U+08F5, U+08F6, U+08F8, '
    'U+08FB, U+08FD) and vocalization marks. Skip blank annotations and keep the text in '
    'Arabic script (NFC normalized).'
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
    lines.sort(key=lambda item: item[0])
    text = unicodedata.normalize('NFC', '\n'.join(t for _, t in lines))
    if len(text) < 500:
        raise ValueError(f'{path.name}: too short ({len(text)} chars)')
    for bad in '<>[]_?':
        if bad in text:
            raise ValueError(f'{path.name}: unexpected markup char {bad!r}')
    return (int(page.attrib['WIDTH']), int(page.attrib['HEIGHT'])), text, len(lines)


def freeze(source: Path, stage: Path, stratum: str = 'N124'):
    pages = stage / 'pages'
    pages.mkdir(parents=True, exist_ok=True)
    pattern = re.compile(re.escape(PREFIX) + r'(\d+)\.xml$')
    matched = []
    for p in source.iterdir():
        m = pattern.match(p.name)
        if m:
            num = int(m.group(1))
            if START_PAGE <= num <= END_PAGE:
                matched.append((num, p))
    matched.sort(key=lambda x: x[0])
    if len(matched) != EXPECTED_COUNT:
        raise ValueError(f'Expected {EXPECTED_COUNT} XMLs ({START_PAGE}-{END_PAGE}), found {len(matched)}')

    rows = []
    for page_num, alto in matched:
        size, text, line_count = read_alto(alto)
        original = alto.with_suffix('.png')
        if not original.exists():
            raise FileNotFoundError(f'Missing image {original}')
        raw = original.read_bytes()
        with Image.open(original) as scan:
            if scan.size != size or scan.format != 'PNG':
                raise ValueError(f'{original.name}: format={scan.format} size={scan.size}, ALTO={size}')
            scan.verify()
        page_id = f'gandal_p{page_num:02d}'
        stem = pages / f'{SOURCE}__{page_id}'
        shutil.copyfile(original, stem.with_suffix('.png'))
        truth = (text + '\n').encode('utf-8')
        stem.with_suffix('.txt').write_bytes(truth)
        rows.append(dict(
            stratum=stratum,
            source=SOURCE,
            page_id=page_id,
            source_page=page_num,
            collection='Knowledge to Follow God (Gandal Fii Rewugol Alla) — Fulfulde / Pular Ajami manuscript (Zenodo 20392539)',
            language='Fulfulde',
            script='Arab',
            era='West African Fuuta Jaloo Ajami manuscript (exact date not stated in manuscript)',
            document_date='undated (West African Fuuta Jaloo manuscript tradition)',
            document_type='Handwritten bilingual Arabic / Fulfulde Ajami religious treatise',
            kind='Handwritten bilingual Arabic / Fulfulde Ajami religious treatise',
            publication_city='Fuuta Jaloo',
            publication_country='Guinea',
            item_url=f'{RECORD}/files/Fulfulde.zip?member=Knowledge_to_Follow_God_Gandal_Fii_Rewugol_Alla',
            reference_url=f'{RECORD}#description',
            source_archive='Fulfulde.zip',
            source_archive_md5=ARCHIVE_MD5,
            source_image_member=f'{MEMBER_DIR}/{original.name}',
            source_alto_member=f'{MEMBER_DIR}/{alto.name}',
            source_alto_sha256=sha256(alto.read_bytes()).hexdigest(),
            licence='Yousuf et al., Ajami Handwritten Text Recognition Dataset v2, CC BY 4.0; '
                    'Fulfulde (Pular) Ajami manuscript distributed via Ajami HTR v2 (Zenodo 20392539).',
            convention=CONVENTION,
            contamination='Public HTR dataset (Ajami HTR v2, Zenodo 20392539); '
                          'exclude Fulfulde/Ajami HTR models trained on Zenodo 20392539 or 15691686. '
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
    parser.add_argument('source', type=Path, help='Directory containing extracted Gandal Fii Rewugol Alla PNG and ALTO XML files.')
    parser.add_argument('stage', type=Path, help='Output directory for the frozen pairs.')
    parser.add_argument('--stratum', default='N124', help='Stratum ID (default: N124).')
    args = parser.parse_args()
    freeze(args.source, args.stage, args.stratum)
