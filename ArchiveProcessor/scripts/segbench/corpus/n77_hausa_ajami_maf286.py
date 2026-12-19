"""Freeze 20 Hausa Ajami manuscript pages from Arewa House AH/MSS/MAF 286 (manual ALTO XML)."""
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
SOURCE = 'ajami-htr-maf286'
ARCHIVE_MD5 = '16a4453e6a8192c88b6a071bcb79e2d9'
MEMBER_DIR = 'Hausa/AH_MSS_MAF286 قصيدة مدح النبي ص/manual'
PREFIX = 'MAF_286.pdf_page_'
EXPECTED_COUNT = 20
CONVENTION = (
    'Full handwritten manuscript page. Read all manually annotated lines in the '
    'single ALTO TextBlock in line order (top to bottom; on colophon page 20 this '
    'includes the framed colophon and scribal marginalia), retaining Hausa Ajami '
    'letters and extended Arabic Unicode characters (e.g. U+069F, U+06A2, U+06A7, '
    'U+0752, U+08BD, U+08F8), vocalization, verse dividers, and catchwords. '
    'Skip blank annotations and keep the text in Arabic script (NFC normalized).'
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
                lines.append((int(line.attrib['VPOS']), text))
    if len(lines) < 5:
        raise ValueError(f'{path.name}: only {len(lines)} non-empty lines')
    if len(blocks) == 1 and path.name != f'{PREFIX}20.xml':
        if lines != sorted(lines, key=lambda item: item[0]):
            lines.sort(key=lambda item: item[0])
    text = unicodedata.normalize('NFC', '\n'.join(t for _, t in lines))
    if len(text) < 500:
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
            matched.append((int(m.group(1)), p))
    matched.sort(key=lambda x: x[0])
    if len(matched) != EXPECTED_COUNT:
        raise ValueError(f'Expected {EXPECTED_COUNT} XMLs, found {len(matched)}')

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
        page_id = f'maf286_p{number:02d}'
        stem = pages / f'{SOURCE}__{page_id}'
        shutil.copyfile(original, stem.with_suffix('.png'))
        truth = (text + '\n').encode('utf-8')
        stem.with_suffix('.txt').write_bytes(truth)
        rows.append(dict(
            stratum='N77',
            source=SOURCE,
            page_id=page_id,
            source_page=number,
            collection='Arewa House AH/MSS/MAF 286 — Qaṣīdat Madḥ al-Nabī / Karāmat Mahdī al-Muntaẓar (Hausa Ajami)',
            language='Hausa',
            script='Arab',
            era='Undated West African manuscript (Arewa House, Modibbo Ahmadu Fufure Collection)',
            document_date='Undated manuscript (Modibbo Ahmadu Fufure Collection, AH/MSS/MAF 286; colophon completed Wednesday 26 Muḥarram, year not stated)',
            document_type='Handwritten Ajami poetry manuscript',
            kind='Handwritten Ajami poetry manuscript',
            publication_city='Kaduna',
            publication_country='Nigeria',
            item_url=f'{RECORD}#description',
            reference_url=f'{RECORD}#description',
            source_archive='Hausa.zip',
            source_archive_md5=ARCHIVE_MD5,
            source_image_member=f'{MEMBER_DIR}/{original.name}',
            source_alto_member=f'{MEMBER_DIR}/{alto.name}',
            source_alto_sha256=sha256(alto.read_bytes()).hexdigest(),
            licence='Yousuf et al., Ajami Handwritten Text Recognition Dataset v2, CC BY 4.0; '
                    'source manuscript facsimile from Arewa House (Ahmadu Bello University, Kaduna) '
                    'Modibbo Ahmadu Fufure Collection (AH/MSS/MAF 286).',
            convention=CONVENTION,
            contamination='Public HTR dataset (Ajami HTR v2, Zenodo 20392539); '
                          'exclude Hausa/Ajami HTR models trained on Zenodo 20392539 or 15691686. '
                          'See the N77 CHURRO-DS audit.',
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
    parser.add_argument('source', type=Path, help='Directory containing extracted MAF_286 PNG and ALTO XML files.')
    parser.add_argument('stage', type=Path, help='Output directory for the frozen pairs.')
    args = parser.parse_args()
    freeze(args.source, args.stage)
