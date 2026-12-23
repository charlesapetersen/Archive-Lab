"""Freeze 20 Syriac Estrangelo manuscript bifolios from MS Jerusalem SMMJ 36 (Zenodo 18157525; PAGE-XML)."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import shutil
import unicodedata
from xml.etree import ElementTree

from PIL import Image


RECORD = 'https://zenodo.org/records/18157525'
SOURCE = 'htr-ws-2025-syriac-smmj36'
IMAGES_ZIP_SHA256 = '5642d4bf476e073bec03acdd7b06405d60fd096898198ddf5b917bd2e01b89bf'
EXPECTED_COUNT = 20
CONVENTION = (
    'Full two-page bifolio opening of a 12th–14th century Syriac Estrangelo manuscript '
    '(MS Jerusalem, Saint Mark’s Monastery 36; HTR Winter School 2025, Zenodo 18157525). '
    'Read all manually corrected Transkribus PAGE-XML lines in ReadingOrder (four RTL '
    'MainZone columns plus annotated MarginTextZone and NumberingZone entries), NFC '
    'normalized in Syriac script. Guidelines include Syriac letters, punctuation '
    '(. ܆ ܇ : ܀), and selective diacritics (syome, feminine suffix heh dots, pronoun/'
    'verb/homograph dots), excluding vowel dots and qushoyo/rukokho.'
)


def parse_line_y(line, ns: dict) -> int:
    baseline = line.find('p:Baseline', ns)
    if baseline is not None and baseline.attrib.get('points'):
        ys = [int(pt.split(',')[1]) for pt in baseline.attrib['points'].split() if ',' in pt]
        if ys:
            return sum(ys) // len(ys)
    coords = line.find('p:Coords', ns)
    if coords is not None and coords.attrib.get('points'):
        ys = [int(pt.split(',')[1]) for pt in coords.attrib['points'].split() if ',' in pt]
        if ys:
            return sum(ys) // len(ys)
    return 0


def read_page_xml(path: Path):
    root = ElementTree.parse(path).getroot()
    ns_uri = root.tag.split('}')[0].strip('{')
    ns = {'p': ns_uri}
    page = root.find('p:Page', ns)
    if page is None:
        raise ValueError(f'{path.name}: no Page element')
    img_name = page.attrib['imageFilename']
    size = (int(page.attrib['imageWidth']), int(page.attrib['imageHeight']))

    regions = {r.attrib['id']: r for r in page.findall('p:TextRegion', ns)}
    ro = page.find('p:ReadingOrder', ns)
    ordered_ids = []
    if ro is not None:
        refs = sorted(
            ro.findall('.//p:RegionRefIndexed', ns),
            key=lambda el: int(el.attrib.get('index', '0')),
        )
        ordered_ids = [el.attrib['regionRef'] for el in refs if el.attrib.get('regionRef') in regions]
    # Append any regions not listed in ReadingOrder (fail-loud guard not needed if empty)
    seen = set(ordered_ids)
    for rid in regions:
        if rid not in seen:
            ordered_ids.append(rid)

    lines_out = []
    main_xs = []
    for rid in ordered_ids:
        reg = regions[rid]
        cust = reg.attrib.get('custom', '')
        region_lines = []
        for tl in reg.findall('p:TextLine', ns):
            u = tl.find('p:TextEquiv/p:Unicode', ns)
            if u is None or not u.text:
                continue
            txt = ' '.join(u.text.split())
            if txt:
                region_lines.append((parse_line_y(tl, ns), txt))
        if not region_lines:
            continue
        if 'MainZone' in cust:
            coords = reg.find('p:Coords', ns)
            if coords is not None and coords.attrib.get('points'):
                xs = [int(pt.split(',')[0]) for pt in coords.attrib['points'].split() if ',' in pt]
                if xs:
                    main_xs.append(sum(xs) // len(xs))
        region_lines.sort(key=lambda item: item[0])
        lines_out.extend(t for _, t in region_lines)

    if len(lines_out) < 50:
        raise ValueError(f'{path.name}: expected >=50 lines on bifolio, got {len(lines_out)}')
    if len(main_xs) >= 2 and not all(main_xs[i] > main_xs[i + 1] for i in range(len(main_xs) - 1)):
        raise ValueError(f'{path.name}: MainZone columns are not strictly RTL: {main_xs}')

    text = unicodedata.normalize('NFC', '\n'.join(lines_out))
    return img_name, size, text, len(lines_out)


def freeze(images_dir: Path, xml_dir: Path, stage: Path, stratum: str = 'N126'):
    pages = stage / 'pages'
    pages.mkdir(parents=True, exist_ok=True)
    xmls = sorted(xml_dir.glob('*.xml'))
    if len(xmls) != 133:
        raise ValueError(f'Expected 133 SMMJ 36 XMLs, found {len(xmls)}')
    idxs = [round(i * (len(xmls) - 1) / (EXPECTED_COUNT - 1)) for i in range(EXPECTED_COUNT)]
    selected = [xmls[i] for i in idxs]

    rows = []
    for slot, xml_path in enumerate(selected, start=1):
        img_name, size, text, line_count = read_page_xml(xml_path)
        img_path = images_dir / img_name
        if not img_path.exists():
            raise FileNotFoundError(f'Missing image {img_path}')
        raw = img_path.read_bytes()
        with Image.open(img_path) as scan:
            if scan.size != size or scan.format != 'JPEG':
                raise ValueError(f'{img_path.name}: format={scan.format} size={scan.size}, XML={size}')
            scan.verify()
        page_id = xml_path.stem.lower()
        stem = pages / f'{SOURCE}__{page_id}'
        shutil.copyfile(img_path, stem.with_suffix('.jpg'))
        truth = (text + '\n').encode('utf-8')
        stem.with_suffix('.txt').write_bytes(truth)
        rows.append(dict(
            stratum=stratum,
            source=SOURCE,
            page_id=page_id,
            source_page=slot,
            collection='MS Jerusalem, Saint Mark’s Monastery 36 — HTR Winter School 2025 (Zenodo 18157525)',
            language='Syriac',
            script='Syre',
            era='Medieval (12th–14th c., c. 1100–1399 CE)',
            document_date='1100-1399',
            document_type='Handwritten Syriac Estrangelo manuscript bifolio',
            kind='Handwritten Syriac Estrangelo manuscript bifolio (pre-modern paleography)',
            publication_city='Jerusalem',
            publication_country='Palestine / Israel',
            item_url=f'{RECORD}/files/images.zip?member={img_name}',
            reference_url=RECORD,
            source_archive='images.zip',
            source_archive_sha256=IMAGES_ZIP_SHA256,
            source_image_member=img_name,
            source_xml_member=xml_path.name,
            source_xml_sha256=sha256(xml_path.read_bytes()).hexdigest(),
            licence='Aboud Ishac, Roughan et al. (2025), HTR Winter School Vienna, CC BY 4.0.',
            convention=CONVENTION,
            contamination='Public HTR dataset (Zenodo 18157525, HTR Winter School 2025); '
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
    print(f'{len(rows)} bifolios frozen for {stratum} ({sum(r["truth_lines"] for r in rows)} lines, '
          f'{sum(r["truth_chars"] for r in rows)} chars).')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('images_dir', type=Path)
    parser.add_argument('xml_dir', type=Path)
    parser.add_argument('stage', type=Path)
    parser.add_argument('--stratum', default='N126')
    args = parser.parse_args()
    freeze(args.images_dir, args.xml_dir, args.stage, args.stratum)
