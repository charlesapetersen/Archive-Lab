"""Freeze West African Arabic manuscript pages from ELIT_WAN_00130 (Zenodo 20392539; manual ALTO XML)."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import unicodedata
from xml.etree import ElementTree
import zipfile

from PIL import Image


RECORD = 'https://zenodo.org/records/20392539'
SOURCE = 'ajami-htr-elit-wan-00130'
ARCHIVE_MD5 = '4621cd99a1edbb6cab22dd024bb4dd27'
MEMBER_DIR = 'Fulfulde/ELIT_WAN_00130/manual'
EXPECTED_COUNT = 16
CONVENTION = (
    'Full handwritten Arabic manuscript page in a West African hand. Read all lines in '
    'top-to-bottom order, including the pencil folio number at the foot and any catchword. '
    'Keep the West African letter forms (e.g. U+06A1, U+06A2, U+08BD), hemistich separators '
    '(U+061E) and vocalization marks. Arabic script, NFC normalized.'
)


def read_page(xml: bytes, name: str):
    alto = ElementTree.fromstring(xml)
    page = alto.find('./{*}Layout/{*}Page')
    lines = []
    for line in page.iter():
        if line.tag.endswith('}TextLine'):
            words = (node.attrib['CONTENT'] for node in line.findall('./{*}String'))
            text = ' '.join(' '.join(words).split())
            if text:
                lines.append((float(line.attrib['VPOS']), text))
    text = unicodedata.normalize('NFC', '\n'.join(t for _, t in sorted(lines, key=lambda item: item[0])))
    # Pages with markup-like characters or under 500 characters are left out, never edited.
    if len(text) < 500 or any(c in text for c in '<>[]_?'):
        return None
    filename = alto.findtext('.//{*}sourceImageInformation/{*}fileName')
    if filename and Path(filename).stem != name:
        raise ValueError(f'{name}: ALTO names {filename!r}')
    return (int(page.attrib['WIDTH']), int(page.attrib['HEIGHT'])), text, len(lines)


def freeze(archive: Path, stage: Path, stratum: str = 'N161'):
    pages = stage / 'pages'
    pages.mkdir(parents=True, exist_ok=True)
    rows = []
    with zipfile.ZipFile(archive) as source:
        members = sorted(n for n in source.namelist()
                         if n.startswith(MEMBER_DIR + '/') and n.endswith('.xml') and not n.endswith('METS.xml'))
        for member in members:
            name = Path(member).stem
            xml = source.read(member)
            result = read_page(xml, name)
            if result is None:
                continue
            size, text, line_count = result
            image_member = f'{MEMBER_DIR}/{name}.JPG'
            raw = source.read(image_member)
            folio = name.rsplit('_', 1)[1]
            page_id = f'wan00130_f{folio}'
            stem = pages / f'{SOURCE}__{page_id}'
            stem.with_suffix('.jpg').write_bytes(raw)
            with Image.open(stem.with_suffix('.jpg')) as scan:
                if scan.size != size or scan.format != 'JPEG':
                    raise ValueError(f'{name}: format={scan.format} size={scan.size}, ALTO={size}')
                scan.verify()
            truth = (text + '\n').encode('utf-8')
            stem.with_suffix('.txt').write_bytes(truth)
            rows.append(dict(
                stratum=stratum,
                source=SOURCE,
                page_id=page_id,
                source_page=int(folio[:-1]) * 2 - (folio[-1] == 'r'),
                collection='ELIT_WAN_00130 — West African Arabic creed manuscript (Zenodo 20392539)',
                language='Arabic',
                script='Arab',
                era='West African manuscript (date not stated)',
                document_date='undated',
                document_type='Handwritten Arabic devotional prose and versified creed',
                kind='Handwritten Arabic devotional prose and versified creed',
                publication_city='',
                publication_country='',
                item_url=f'{RECORD}/files/Fulfulde.zip?member=ELIT_WAN_00130',
                reference_url=f'{RECORD}#description',
                source_archive='Fulfulde.zip',
                source_archive_md5=ARCHIVE_MD5,
                source_image_member=image_member,
                source_alto_member=member,
                source_alto_sha256=sha256(xml).hexdigest(),
                licence='Yousuf et al., Ajami Handwritten Text Recognition Dataset v2, CC BY 4.0.',
                convention=CONVENTION,
                contamination='Public HTR dataset (Zenodo 20392539); exclude Ajami/West African HTR models '
                              f'trained on Zenodo 20392539 or 15691686. See the {stratum} CHURRO-DS audit.',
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
    if len(rows) != EXPECTED_COUNT:
        raise ValueError(f'expected {EXPECTED_COUNT} pages, found {len(rows)}')
    (stage / 'source-pairs.jsonl').write_text(
        ''.join(json.dumps(row, ensure_ascii=False, sort_keys=True) + '\n' for row in rows), encoding='utf-8')
    print(f'{len(rows)} pages frozen for {stratum} ({sum(r["truth_lines"] for r in rows)} lines, '
          f'{sum(r["truth_chars"] for r in rows)} chars).')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path, help='Fulfulde.zip from Zenodo 20392539.')
    parser.add_argument('stage', type=Path, help='Output directory for the frozen pairs.')
    parser.add_argument('--stratum', default='N161')
    args = parser.parse_args()
    freeze(args.archive, args.stage, args.stratum)
