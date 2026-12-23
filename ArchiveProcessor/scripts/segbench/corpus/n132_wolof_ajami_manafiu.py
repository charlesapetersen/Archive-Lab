"""Freeze 18 Wolof Ajami manuscript pages from Manāfiʿu l-Muslim (Zenodo 20392539; manual ALTO XML)."""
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
SOURCE = 'ajami-htr-manafiu-l-muslim'
ARCHIVE_MD5 = '94bead235f1ebf305699e89e7c7b1697'
MEMBER_DIR = 'Wolof/A Healing Manual for Muslims (Manāfiʿu l-Muslim)/manual'
PREFIX = 'A_Healing_Manual_for_Muslims_Manāfiʿu_l-Muslim.pdf_page_'
START_PAGE = 1
END_PAGE = 18
EXPECTED_COUNT = 18
CONVENTION = (
    'Full handwritten Wolof Ajami medical/healing manual page '
    '(A Healing Manual for Muslims / Manāfiʿu l-Muslim, Touba / Senegal Murid tradition). '
    'Read all manually annotated lines in top-to-bottom order (by ALTO VPOS, including '
    'title, page numbers, catchwords, and embedded Arabic formulas when annotated), retaining '
    'extended Wolof Ajami Unicode characters (e.g. U+0670, U+068E, U+06A1, U+06A2, U+06A7, '
    'U+06A9, U+087A, U+08AE, U+08BD, U+08C5, U+08CC, U+08F6, U+08F8, U+08FB, U+08FD) and '
    'vocalization marks. Skip blank annotations and keep the text in Arabic script '
    '(NFC normalized).'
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
    if len(text) < 200:
        raise ValueError(f'{path.name}: too short ({len(text)} chars)')
    for bad in '<>[]_?':
        if bad in text:
            raise ValueError(f'{path.name}: unexpected markup char {bad!r}')
    return (int(page.attrib['WIDTH']), int(page.attrib['HEIGHT'])), text, len(lines)


def freeze(source: Path, stage: Path, stratum: str = 'N132'):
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
        page_id = f'manafiu_p{page_num:02d}'
        stem = pages / f'{SOURCE}__{page_id}'
        shutil.copyfile(original, stem.with_suffix('.png'))
        truth = (text + '\n').encode('utf-8')
        stem.with_suffix('.txt').write_bytes(truth)
        rows.append(dict(
            stratum=stratum,
            source=SOURCE,
            page_id=page_id,
            source_page=page_num,
            collection='A Healing Manual for Muslims (Manāfiʿu l-Muslim) — Wolof Ajami manuscript (Zenodo 20392539)',
            language='Wolof',
            script='Arab',
            era='20th-century Senegalese Murid Wolof Ajami manuscript (exact copy date not stated on title leaf)',
            document_date='undated (Senegalese Murid / Touba tradition)',
            document_type='Handwritten Wolof Ajami medical and healing manual (with Arabic formulas)',
            kind='Handwritten Wolof Ajami medical and healing manual',
            publication_city='Touba',
            publication_country='Senegal',
            item_url=f'{RECORD}/files/Wolof.zip?member=A_Healing_Manual_for_Muslims_Manafiu_l-Muslim',
            reference_url=f'{RECORD}#description',
            source_archive='Wolof.zip',
            source_archive_md5=ARCHIVE_MD5,
            source_image_member=f'{MEMBER_DIR}/{original.name}',
            source_alto_member=f'{MEMBER_DIR}/{alto.name}',
            source_alto_sha256=sha256(alto.read_bytes()).hexdigest(),
            licence='Yousuf et al., Ajami Handwritten Text Recognition Dataset v2, CC BY 4.0; '
                    'Wolof Ajami manuscript distributed via Ajami HTR v2 (Zenodo 20392539).',
            convention=CONVENTION,
            contamination='Public HTR dataset (Ajami HTR v2, Zenodo 20392539); '
                          'exclude Wolof/Ajami HTR models trained on Zenodo 20392539 or 15691686. '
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
    parser.add_argument('source', type=Path, help='Directory containing extracted Manāfiʿu l-Muslim PNG and ALTO XML files.')
    parser.add_argument('stage', type=Path, help='Output directory for the frozen pairs.')
    parser.add_argument('--stratum', default='N132', help='Stratum ID (default: N132).')
    args = parser.parse_args()
    freeze(args.source, args.stage, args.stratum)
