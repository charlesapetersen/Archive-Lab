"""Freeze 13 Hausa Ajami offset-lithograph pages from Waqar Sanin Halin Mata (1398 AH / 1978 CE; manual ALTO XML)."""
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
SOURCE = 'ajami-htr-waqar-sanin-halin-mata'
ARCHIVE_MD5 = '16a4453e6a8192c88b6a071bcb79e2d9'
MEMBER_DIR = 'Hausa/Waqar Sanin Halin Mata/manual'
PREFIX = 'Infiraji_10.pdf_page_'
# All 13 PDF pages are complete, manually transcribed pages:
# - PDF p. 1: title page with short Arabic hadith quotation
# - PDF pp. 2-9: printed pp. 1-8, first poem (colophon dated 1398 AH / 1978 CE)
# - PDF pp. 10-12: printed pp. 9-11, second marriage poem by the same author
# - PDF p. 13: publisher/author announcement (Sanarwa)
START_PDF_PAGE = 1
END_PDF_PAGE = 13
EXPECTED_COUNT = 13
CONVENTION = (
    'Full offset-lithograph Hausa Ajami booklet page (by Alhaji Muhammadu al-Thani Jari Dangani, '
    'colophon dated 1398 AH / 1978 CE). Read all manually annotated lines sorted vertically by '
    'ALTO VPOS across TextBlocks (top to bottom, including title, headings, two-column verse, '
    'prose announcement, colophon, and printed page numbers when annotated), retaining extended '
    'Hausa Ajami Unicode characters (e.g. U+069F, U+06A2, U+06A7, U+0752, U+0763, U+08BD, U+08F8), '
    'vocalization, and verse markers. Skip blank annotations and keep the text in Arabic script '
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
    if len(text) < 500:
        raise ValueError(f'{path.name}: too short ({len(text)} chars)')
    for bad in '<>[]_?':
        if bad in text:
            raise ValueError(f'{path.name}: unexpected markup char {bad!r}')
    return (int(page.attrib['WIDTH']), int(page.attrib['HEIGHT'])), text, len(lines)


def freeze(source: Path, stage: Path, stratum: str = 'N193'):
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
        size, text, line_count = read_alto(alto)
        original = alto.with_suffix('.png')
        if not original.exists():
            raise FileNotFoundError(f'Missing image {original}')
        raw = original.read_bytes()
        with Image.open(original) as scan:
            if scan.size != size or scan.format != 'PNG':
                raise ValueError(f'{original.name}: format={scan.format} size={scan.size}, ALTO={size}')
            scan.verify()
        page_id = f'halin_mata_p{pdf_num:02d}'
        stem = pages / f'{SOURCE}__{page_id}'
        shutil.copyfile(original, stem.with_suffix('.png'))
        truth = (text + '\n').encode('utf-8')
        stem.with_suffix('.txt').write_bytes(truth)
        rows.append(dict(
            stratum=stratum,
            source=SOURCE,
            page_id=page_id,
            source_page=pdf_num,
            collection='Waqar da ake sanin halin mata (Hausa Ajami offset-lithograph booklet, 1398 AH / 1978 CE)',
            language='Hausa',
            script='Arab',
            era='Late 20th-century West African offset lithograph (1398 AH / 1978 CE)',
            document_date='1398 AH / 1978 CE (Alhaji Muhammadu al-Thani Jari Dangani)',
            document_type='Calligraphic offset-lithograph Ajami poetry booklet',
            kind='Calligraphic offset-lithograph Ajami poetry booklet',
            publication_city='Northern Nigeria',
            publication_country='Nigeria',
            item_url=f'{RECORD}/files/Hausa.zip?member=Waqar_Sanin_Halin_Mata',
            reference_url=f'{RECORD}#description',
            source_archive='Hausa.zip',
            source_archive_md5=ARCHIVE_MD5,
            source_image_member=f'{MEMBER_DIR}/{original.name}',
            source_alto_member=f'{MEMBER_DIR}/{alto.name}',
            source_alto_sha256=sha256(alto.read_bytes()).hexdigest(),
            licence='Yousuf et al., Ajami Handwritten Text Recognition Dataset v2, CC BY 4.0; '
                    '1398 AH / 1978 CE Hausa Ajami offset-lithograph booklet distributed via '
                    'Ajami HTR v2 (note: upstream zip filenames erroneously read '
                    'Infiraji_10.pdf_page_*.png; title page and colophon confirm Waqar da ake '
                    'sanin halin mata by Alhaji Muhammadu al-Thani Jari Dangani).',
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
    parser.add_argument('source', type=Path, help='Directory containing extracted Waqar Sanin Halin Mata PNG and ALTO XML files.')
    parser.add_argument('stage', type=Path, help='Output directory for the frozen pairs.')
    parser.add_argument('--stratum', default='N193', help='Stratum ID (default: N193).')
    args = parser.parse_args()
    freeze(args.source, args.stage, args.stratum)
