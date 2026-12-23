"""Freeze an OpenITI MAKHZAN Urdu Nastaliq lithograph (publication/kitabat) volume (Zenodo 19861912; ALTO v4)."""
from argparse import ArgumentParser
from hashlib import sha256
import csv
import json
from pathlib import Path
import shutil
import unicodedata
from xml.etree import ElementTree

from PIL import Image


RECORD = 'https://zenodo.org/records/19861912'
ZIP_SHA256 = 'ca7ba36d636e37aa272e78d937bbe105dfae07e308119b3eaa18cba20c504b6f'

DOC_SPECS = {
    '6737': dict(
        default_stratum='N127',
        source='openiti-makhzan-babak-khurrami-1956',
        title='Babak Khurrami',
        author='Abdul Halim Sharar',
        date='1956',
        city='Hyderabad / India',
        country='India',
        expected_pages=14,
        layer='kraken:39_from_pretrain_2_best (human-corrected, twice vetted)',
    ),
    '7510': dict(
        default_stratum='N128',
        source='openiti-makhzan-rostam-o-sohrab-1966',
        title='Rostam o Sohrab',
        author='Agha Hashr Kashmiri',
        date='1966',
        city='Pakistan',
        country='Pakistan',
        expected_pages=10,
        layer='manual (twice vetted)',
    ),
    '7145': dict(
        default_stratum='N129',
        source='openiti-makhzan-mahasin-e-kalam-e-ghalib-1921',
        title='Mahasin-e Kalam-e Ghalib',
        author='Abdul Rahman Bijnori',
        date='1921',
        city='Aligarh',
        country='India',
        expected_pages=11,
        layer='kraken:39_from_pretrain_2_best (human-corrected, twice vetted)',
    ),
}

CONVENTION = (
    'Full Urdu Nastaliq hand-calligraphed lithograph print page (publication/kitabat) '
    'from OpenITI MAKHZAN v2026.1.2 (Zenodo 19861912, CC BY-NC-SA 4.0). Read all vetted '
    'ALTO v4 lines in top-to-bottom order (by VPOS, including running head and page number '
    'when annotated), NFC normalized in Arabic/Urdu script. Twice human-vetted by named '
    'OpenITI annotators.'
)


def read_alto(path: Path):
    root = ElementTree.parse(path).getroot()
    page = root.find('./{*}Layout/{*}Page')
    if page is None:
        raise ValueError(f'{path.name}: no Page element')
    img_name = root.findtext('.//{*}sourceImageInformation/{*}fileName')
    png_name = path.with_suffix('.png').name
    if img_name and Path(img_name).name != png_name:
        raise ValueError(f'{path.name}: ALTO names {img_name!r}, expected {png_name!r}')
    lines = []
    for tl in page.findall('.//{*}TextLine'):
        words = [s.attrib.get('CONTENT', '') for s in tl.findall('./{*}String')]
        txt = ' '.join(' '.join(words).split())
        if txt:
            lines.append((int(tl.attrib.get('VPOS', '0')), txt))
    if not lines:
        raise ValueError(f'{path.name}: zero non-empty TextLine entries')
    lines.sort(key=lambda item: item[0])
    text = unicodedata.normalize('NFC', '\n'.join(t for _, t in lines))
    return (int(page.attrib['WIDTH']), int(page.attrib['HEIGHT'])), text, len(lines)


def freeze(doc_id: str, doc_dir: Path, stage: Path, stratum: str | None = None):
    if doc_id not in DOC_SPECS:
        raise ValueError(f'Unknown doc_id {doc_id!r}; expected one of {sorted(DOC_SPECS)}')
    spec = DOC_SPECS[doc_id]
    stratum = stratum or spec['default_stratum']
    pages = stage / 'pages'
    pages.mkdir(parents=True, exist_ok=True)
    xmls = sorted(p for p in doc_dir.glob(f'{doc_id}_*.xml'))
    if len(xmls) != spec['expected_pages']:
        raise ValueError(f'Doc {doc_id}: expected {spec["expected_pages"]} XMLs, found {len(xmls)}')

    rows = []
    for slot, xml_path in enumerate(xmls, start=1):
        size, text, line_count = read_alto(xml_path)
        png_path = xml_path.with_suffix('.png')
        if not png_path.exists():
            raise FileNotFoundError(f'Missing image {png_path}')
        raw = png_path.read_bytes()
        with Image.open(png_path) as scan:
            if scan.size != size or scan.format != 'PNG':
                raise ValueError(f'{png_path.name}: format={scan.format} size={scan.size}, ALTO={size}')
            scan.verify()
        page_id = xml_path.stem
        stem = pages / f'{spec["source"]}__{page_id}'
        shutil.copyfile(png_path, stem.with_suffix('.png'))
        truth = (text + '\n').encode('utf-8')
        stem.with_suffix('.txt').write_bytes(truth)
        rows.append(dict(
            stratum=stratum,
            source=spec['source'],
            page_id=page_id,
            source_page=slot,
            collection=f'OpenITI MAKHZAN v2026.1.2 — {spec["title"]} (Doc {doc_id}, Zenodo 19861912)',
            language='Urdu',
            script='Arab',
            era=f'20th century ({spec["date"]})',
            document_date=spec['date'],
            document_type='Urdu Nastaliq lithograph print (publication/kitabat)',
            kind='Urdu Nastaliq lithograph print (publication/kitabat; degraded/bleed-through candidate)',
            publication_city=spec['city'],
            publication_country=spec['country'],
            item_url=f'{RECORD}/files/OpenITI-Makhzan_Data_2026-1-2.zip?member=Doc{doc_id}.zip/{png_path.name}',
            reference_url=RECORD,
            source_archive='OpenITI-Makhzan_Data_2026-1-2.zip',
            source_archive_sha256=ZIP_SHA256,
            source_doc_zip=f'Doc{doc_id}.zip',
            source_image_member=png_path.name,
            source_alto_member=xml_path.name,
            source_alto_sha256=sha256(xml_path.read_bytes()).hexdigest(),
            transcription_layer=spec['layer'],
            licence='OpenITI MAKHZAN v2026.1.2 (CC BY-NC-SA 4.0).',
            convention=CONVENTION,
            contamination='Public HTR dataset (OpenITI MAKHZAN v2026.1.2, Zenodo 19861912); '
                          f'see the {stratum} CHURRO-DS audit.',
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
    print(f'{len(rows)} pages frozen for {stratum} (Doc {doc_id}, {spec["title"]}: '
          f'{sum(r["truth_lines"] for r in rows)} lines, {sum(r["truth_chars"] for r in rows)} chars).')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('doc_id', choices=sorted(DOC_SPECS))
    parser.add_argument('doc_dir', type=Path)
    parser.add_argument('stage', type=Path)
    parser.add_argument('--stratum', default=None)
    args = parser.parse_args()
    freeze(args.doc_id, args.doc_dir, args.stage, args.stratum)
