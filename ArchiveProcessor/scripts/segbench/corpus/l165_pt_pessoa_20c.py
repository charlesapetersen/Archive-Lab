#!/usr/bin/env python3
"""Stage 14 clean handwritten 20c Portuguese manuscript pages from the
Digital Edition of Fernando Pessoa: Projects and Publications (cceh/pessoa-corpus,
CC BY 4.0, DOI 10.5281/zenodo.10050917).

Images: Biblioteca Nacional de Portugal (BNP/E3) RGB JPEG scans hosted by CCeH
(images.cceh.uni-koeln.de / images.dh.uni-koeln.de), CC BY 4.0.
Transcription: Scholar-verified diplomatic TEI/XML (IELT NOVA Lisbon & CCeH,
Pedro Sepúlveda et al., corpus version C2.1.1), CC BY 4.0.
"""

import argparse
from hashlib import sha256
from pathlib import Path
import re
import unicodedata
import xml.etree.ElementTree as ET
import zipfile

import extension_manifest as E

STRATUM = 'L165'
SOURCE = 'pessoa-bnp-e3-20c-hw'
DOC_ZIP_URL = 'https://raw.githubusercontent.com/cceh/pessoa-corpus/master/app/data/doc.zip'
REPO_URL = 'https://github.com/cceh/pessoa-corpus'
NS = {'tei': 'http://www.tei-c.org/ns/1.0'}

# 14 clean single-image handwritten 20c Portuguese notebook & manuscript pages (1915-1935)
# with zero <gap>, zero <unclear>, zero <del>, zero <add>, zero <metamark function="ditto">,
# visually verified on contact sheets (excluding typewritten 48-9r/170r and printed headers).
# BNP_E3_48C-22 has 8 marginal checkmarks ('✓'/'+'/'(ex) ✓') omitted as non-prose marks;
# BNP_E3_48I-9r has 3 empty <supplied reason="omitted-in-original"/> tags.
SELECTED_XMLS = [
    'BNP_E3_48B-27r.xml',   # 1915
    'BNP_E3_48C-22.xml',    # 1917
    'BNP_E3_48G-29r.xml',   # 1917-11
    'BNP_E3_133F-24r.xml',  # 1918
    'BNP_E3_20-66r.xml',    # 1918
    'BNP_E3_5-83r.xml',     # 1918
    'BNP_E3_135A-54r.xml',  # 1919
    'BNP_E3_186r.xml',      # 1919
    'BNP_E3_44-47r.xml',    # 1920
    'BNP_E3_133F-34r.xml',  # 1922
    'BNP_E3_133I-23r.xml',  # 1923
    'BNP_E3_26B-52v.xml',   # 1924
    'BNP_E3_133F-26r.xml',  # 1935
    'BNP_E3_48I-9r.xml',    # c. 1917-1925 (undated)
]

FIELDS = {
    'stratum': STRATUM,
    'source': SOURCE,
    'collection': (
        'Digital Edition of Fernando Pessoa: Projects and Publications '
        '(IELT NOVA Lisbon & Cologne Center for eHumanities; BNP/E3 archival '
        'manuscripts, 1915-1935; corpus version C2.1.1)'
    ),
    'language': 'Portuguese',
    'script': 'Latn',
    'era': '1915-1935 (Early 20th-century Portuguese cursive manuscripts)',
    'kind': 'Handwritten early 20c Lusophone archival notebook & loose-leaf cursive manuscripts (ink/fountain pen/pencil)',
    'licence': 'CC BY 4.0 (https://doi.org/10.5281/zenodo.10050917; images hosted by CCeH/BNP)',
    'edition_url': 'https://pessoadigital.pt/',
    'publication_city': 'Lisbon',
    'publication_country': 'Portugal',
    'publish_image': True,
    'convention': (
        '14 clean single-image handwritten Portuguese pages from cceh/pessoa-corpus doc.zip '
        '(zero <gap>, zero <unclear>, zero <del>, zero <add>, zero <metamark function="ditto">). '
        'Diplomatic transcription extracted from TEI/XML <body> in reading order, preferring '
        '<abbr>/<orig>/<sic> inside <choice>, skipping <expan>/<del>/<metamark>/<note>/<fw>/<reg>/<corr>, '
        'converting <lb/> to space (unless break="no"), collapsing whitespace per <head>/<p>/<item> line, '
        'avoiding nested <item> duplication, and NFC-normalizing. Marginal checkmarks on 48C-22 '
        'and non-prose library stamps/archival shelfmarks are not in the truth.'
    ),
    'contamination': (
        'Non-scriptural archival editorial lists, publication plans, and notebook drafts '
        '(not canonical poems/prose). cceh/pessoa-corpus is public CC BY 4.0, so general-model '
        'text exposure is possible; exclude any model trained on pessoadigital.pt / pessoa-corpus. '
        'CHURRO-DS audit in L165-churro-audit.json.'
    ),
    'gt_origin': 'external-human-verified',
    'track': 'depth',
}


def _inline_text(elem):
    tag = elem.tag.split('}')[-1]
    if tag in ('expan', 'del', 'metamark', 'note', 'reg', 'corr', 'fw'):
        return ''
    if tag == 'lb':
        return '' if elem.attrib.get('break') == 'no' else ' '
    if tag == 'choice':
        for pref in ('abbr', 'orig', 'sic'):
            child = elem.find(f'tei:{pref}', NS)
            if child is not None:
                return _inline_text(child)
    parts = []
    if elem.text:
        parts.append(elem.text)
    for ch in elem:
        ct = ch.tag.split('}')[-1]
        if ct in ('list', 'table', 'div'):
            continue
        parts.append(_inline_text(ch))
        if ch.tail:
            parts.append(ch.tail)
    return ''.join(parts)


def _extract_lines(elem, out):
    tag = elem.tag.split('}')[-1]
    if tag in ('expan', 'del', 'metamark', 'note', 'reg', 'corr', 'fw'):
        return
    if tag in ('head', 'p'):
        t = re.sub(r'\s+', ' ', _inline_text(elem)).strip()
        if t:
            out.append(t)
        return
    if tag == 'item':
        t = re.sub(r'\s+', ' ', _inline_text(elem)).strip()
        if t:
            out.append(t)
        for ch in elem:
            ct = ch.tag.split('}')[-1]
            if ct in ('list', 'table', 'div'):
                _extract_lines(ch, out)
        return
    for ch in elem:
        _extract_lines(ch, out)


def extract_reference(xml_bytes):
    root = ET.fromstring(xml_bytes.decode('utf-8'))
    body = root.find('.//tei:text/tei:body', NS)
    if body is None:
        raise ValueError('Missing TEI <body>')
    for forbidden in ('gap', 'unclear', 'del', 'add'):
        if body.findall(f'.//tei:{forbidden}', NS):
            raise ValueError(f'Unexpected <{forbidden}> in selected TEI <body>')
    if body.findall('.//tei:metamark[@function="ditto"]', NS):
        raise ValueError('Unexpected ditto metamark in selected TEI <body>')
    lines = []
    _extract_lines(body, lines)
    text = unicodedata.normalize('NFC', '\n'.join(lines)).strip()
    if len(text) < 100:
        raise ValueError(f'Extracted text too short: {len(text)} chars')
    od = root.find('.//tei:origDate', NS)
    date_str = od.attrib.get('when', od.attrib.get('notBefore', '')) if od is not None else ''
    fac = root.find('.//tei:facsimile', NS)
    base = fac.attrib.get('{http://www.w3.org/XML/1998/namespace}base', '') if fac is not None else ''
    graphics = fac.findall('tei:graphic', NS) if fac is not None else []
    img_url = base + graphics[0].attrib.get('url', '') if len(graphics) == 1 else ''
    return text, date_str, img_url


def stage(doc_zip, img_dirs, output, *, verify=True):
    doc_zip_sha = sha256(doc_zip.read_bytes()).hexdigest()
    by_name = {}
    for d in img_dirs:
        if d.exists():
            for p in d.glob('*.jpg'):
                by_name[p.stem] = p

    staged = []
    with zipfile.ZipFile(doc_zip) as zf:
        by_base = {Path(n).name: n for n in zf.namelist() if n.endswith('.xml')}
        for xml_name in SELECTED_XMLS:
            stem = Path(xml_name).stem
            if xml_name not in by_base:
                raise ValueError(f'Missing {xml_name} in {doc_zip}')
            if stem not in by_name:
                raise ValueError(f'Missing downloaded image for {stem}')
            xml_bytes = zf.read(by_base[xml_name])
            text, date_str, img_url = extract_reference(xml_bytes)
            img_path = by_name[stem]
            img_bytes = img_path.read_bytes()
            page_id = stem.lower().replace('_', '-')
            staged.append(E.StagedPage(page_id, img_bytes, text, {
                'item_url': f'https://pessoadigital.pt/pt/doc/{stem}',
                'reference_url': f'{REPO_URL}/blob/master/app/data/doc/{xml_name}',
                'reference_source_sha256': sha256(xml_bytes).hexdigest(),
                'source_image_url': img_url,
                'source_image_sha256': sha256(img_bytes).hexdigest(),
                'doc_zip_sha256': doc_zip_sha,
                'shelfmark': stem.replace('BNP_E3_', 'BNP/E3 '),
                'date': date_str or 'c. 1917-1925',
            }, suffix='.jpg'))
    return E.stage_stratum(
        output, staged, fields=FIELDS,
        image_checks={'fmt': 'JPEG', 'min_side': 900},
        verify=verify,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('doc_zip', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--img-dir', action='append', type=Path, required=True)
    parser.add_argument('--draft', action='store_true', help='Stage before registering the draw pin')
    args = parser.parse_args()
    stage(args.doc_zip, args.img_dir, args.output, verify=not args.draft)


if __name__ == '__main__':
    main()
