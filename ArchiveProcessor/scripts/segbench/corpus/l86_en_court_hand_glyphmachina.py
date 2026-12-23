#!/usr/bin/env python3
"""Stage 20 held-out medieval English royal Court Hand cases from Glyph Machina / AALT.

Source images: The National Archives (UK), digitized by the Anglo-American Legal Tradition
(AALT, http://aalt.law.uh.edu/), distributed in the held-out test_data/ split of
https://github.com/ideasrule/glyph_machina_public (master).
Source transcriptions: PageXML ground truth hand-transcribed and cross-checked by
Elise Wang and Charlotte Whatley for Zhang et al., "Democratizing the medieval English legal
tradition" (arXiv:2605.00977, 2026-05-01; CC BY-SA 4.0).
"""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET

from PIL import Image

STRATUM = 'L86'
SOURCE = 'aalt-glyph-machina-court-hand'
REPO_OWNER_NAME = 'ideasrule/glyph_machina_public'
REPO_BRANCH = 'master'
PAPER_URL = 'https://arxiv.org/abs/2605.00977'
RAW_BASE = f'https://raw.githubusercontent.com/{REPO_OWNER_NAME}/{REPO_BRANCH}/test_data'

# All 20 held-out test_data cases from arXiv:2605.00977 (zero overlap with train_data).
# Tuple: (stem, img_ext, roll_ref, court_type, approx_date)
SELECTED_CASES = (
    ('CP40-58m14b', '.jpg', 'CP40/58 m.14d', 'Common Pleas (De Banco)', '13c (Edward I)'),
    ('CP40-236m280', '.jpg', 'CP40/236 m.280', 'Common Pleas (De Banco)', 'early 14c (Edward II)'),
    ('CP40-648m81a', '.jpg', 'CP40/648 m.81', 'Common Pleas (De Banco)', '1423 (Hilary, 1 Henry VI)'),
    ('CP40-649m116a', '.jpg', 'CP40/649 m.116', 'Common Pleas (De Banco)', '1423 (Easter, 1 Henry VI)'),
    ('JUST1-230m2', '.png', 'JUST1/230 m.2', 'Justices Itinerant (Eyre)', '13c (Henry III / Edward I)'),
    ('JUST1-235m13', '.png', 'JUST1/235 m.13', 'Justices Itinerant (Eyre)', '13c (Henry III / Edward I)'),
    ('JUST1-633m52', '.jpeg', 'JUST1/633 m.52', 'Justices Itinerant (Eyre)', '13c–14c (Edward I–II)'),
    ('JUST1-633m5a', '.jpeg', 'JUST1/633 m.5', 'Justices Itinerant (Eyre)', '13c–14c (Edward I–II)'),
    ('JUST1-633m60d', '.jpeg', 'JUST1/633 m.60d', 'Justices Itinerant (Eyre)', '13c–14c (Edward I–II)'),
    ('JUST1-734m17da', '.jpeg', 'JUST1/734 m.17d', 'Justices Itinerant (Eyre)', '1256 (Shropshire Eyre)'),
    ('JUST1-734m24d', '.jpeg', 'JUST1/734 m.24d', 'Justices Itinerant (Eyre)', '1256 (Shropshire Eyre)'),
    ('JUST1-734m4', '.jpeg', 'JUST1/734 m.4', 'Justices Itinerant (Eyre)', '1256 (Shropshire Eyre)'),
    ('KB27-263m21', '.jpeg', 'KB27/263 m.21', "King's Bench (Coram Rege)", '1326 (19 Edward II)'),
    ('KB27-645m22a', '.jpg', 'KB27/645 m.22', "King's Bench (Coram Rege)", 'c. 1422 (Henry V / Henry VI)'),
    ('KB27.342.DORSES.0414.thresk', '.jpg', 'KB27/342 dorse', "King's Bench (Coram Rege)", '1341–1342 (15–16 Edward III)'),
    ('kb27.344.aalt.8774', '.jpg', 'KB27/344', "King's Bench (Coram Rege)", '1342–1343 (16–17 Edward III)'),
    ('KB27.345.aalt.5840.1', '.jpg', 'KB27/345 (1)', "King's Bench (Coram Rege)", '1342–1343 (16–17 Edward III)'),
    ('KB27.345.aalt.5840.2', '.jpg', 'KB27/345 (2)', "King's Bench (Coram Rege)", '1342–1343 (16–17 Edward III)'),
    ('kb27.352.aalt.2707', '.jpg', 'KB27/352', "King's Bench (Coram Rege)", '1347–1348 (21–22 Edward III)'),
    ('KB27.359.AALT.4467', '.jpg', 'KB27/359', "King's Bench (Coram Rege)", '1349–1350 (23–24 Edward III)'),
)

FIELDS = {
    'stratum': STRATUM,
    'source': SOURCE,
    'collection': (
        'The National Archives (UK), Plea Rolls of the Common Pleas (CP40), '
        "King's Bench (KB27), and Justices Itinerant / Eyre (JUST1), digitized via "
        'Anglo-American Legal Tradition (AALT, http://aalt.law.uh.edu/); held-out test_data/ '
        'from Zhang et al. (2026), arXiv:2605.00977 (github.com/ideasrule/glyph_machina_public).'
    ),
    'language': 'Latin',
    'script': 'Latn',
    'era': 'c. 1256–1423 (13th–15th century medieval English royal Court Hand)',
    'kind': 'Medieval English royal legal / Court Hand plea rolls (abbreviated legal Latin)',
    'licence': (
        'Transcriptions: CC BY-SA 4.0 (arXiv:2605.00977, Zhang et al. 2026). '
        'Images: Crown copyright (The National Archives, UK), reproduced via AALT for '
        'research, private study, or education only. Private benchmark storage; publish_image=false.'
    ),
    'edition_url': f'https://github.com/{REPO_OWNER_NAME}/tree/{REPO_BRANCH}/test_data',
    'paper_url': PAPER_URL,
    'publication_city': 'London (Westminster / county eyres)',
    'publication_country': 'United Kingdom',
    'publish_image': False,
    'licence_permits_images': False,
    'doc_type': 'handwriting',
    'gt_origin': 'external-human-verified',
    'convention': (
        'All 20 held-out test_data/ cases from Zhang et al. (2026, arXiv:2605.00977), '
        'spanning 4 Common Pleas (CP40), 8 Eyre (JUST1), and 8 King\'s Bench (KB27) '
        'membranes (427 lines, 48,339 chars). Hand-transcribed and cross-checked by '
        'specialist paleographers Elise Wang and Charlotte Whatley directly against AALT '
        'scans; zero overlap with the paper\'s 173 training cases. Scribal abbreviations '
        'are silently expanded in standard medieval legal Latin; pilcrow (¶, U+00B6) is '
        'preserved; zero editorial brackets; zero PUA codepoints; NFC-normalized. '
        'Lines extracted verbatim from each PageXML <Unicode> element in document order, '
        'trimmed and joined by single newlines. Marginal county/writ cues (e.g. Lincoln, '
        'Eboracum, Devonia) appear at the start of line 1 where encoded in the PageXML. '
        'Note: kb27.344.aalt.8774 and kb27.352.aalt.2707 are separate roll entries for the '
        'same ongoing dispute (Prioratus de Colwyk, Devon). Fills Tier 1.a en-hw-court-hand '
        '(English legal court system; written in abbreviated legal Latin as standard in '
        'Common Pleas, King\'s Bench, and Eyre rolls prior to 1733).'
    ),
    'contamination': (
        'Dataset published 2026-05-01 (arXiv:2605.00977), after pinned CHURRO-DS cbeaba69. '
        'Audited against pinned CHURRO-DS cbeaba69 via churro_audit_stream.py '
        '(see l86-en-court-hand-glyphmachina-churro-audit.json). Exclude any model trained '
        'or fine-tuned on Glyph Machina / glyph_machina_public from scoring on L86.'
    ),
}


def fetch_bytes(url: str, cache_path: Path) -> bytes:
    if cache_path.exists() and cache_path.stat().st_size > 0:
        return cache_path.read_bytes()
    req = urllib.request.Request(url, headers={'User-Agent': 'ArchiveSuiteBenchResearch/1.0'})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read()
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_bytes(data)
    return data


def parse_pagexml_lines(xml_bytes: bytes) -> list[str]:
    root = ET.fromstring(xml_bytes)
    lines: list[str] = []
    for elem in root.iter():
        if elem.tag.endswith('}Unicode') or elem.tag == 'Unicode':
            text = (elem.text or '').strip()
            if text:
                lines.append(unicodedata.normalize('NFC', text))
    if not lines:
        raise ValueError('No <Unicode> text lines found in PageXML')
    return lines


def assert_clean_text(text: str, page_id: str) -> None:
    if not text.strip():
        raise ValueError(f'{page_id}: empty text')
    if re.search(r'[\[\]\{\}\<\>]', text):
        raise ValueError(f'{page_id}: unexpected editorial bracket')
    for ch in text:
        cp = ord(ch)
        if 0xE000 <= cp <= 0xF8FF:
            raise ValueError(f'{page_id}: PUA codepoint U+{cp:04X}')
        if cp == 0xFFFD:
            raise ValueError(f'{page_id}: replacement character U+FFFD')


def slugify(stem: str) -> str:
    return re.sub(r'[^a-z0-9]+', '-', stem.lower()).strip('-')


def stage(out_dir: Path, raw_dir: Path) -> list[dict]:
    pages_dir = out_dir / 'pages'
    pages_dir.mkdir(parents=True, exist_ok=True)
    records: list[dict] = []

    for stem, ext, roll_ref, court_type, approx_date in SELECTED_CASES:
        xml_url = f'{RAW_BASE}/{stem}.xml'
        img_url = f'{RAW_BASE}/{stem}{ext}'
        xml_bytes = fetch_bytes(xml_url, raw_dir / f'{stem}.xml')
        img_bytes = fetch_bytes(img_url, raw_dir / f'{stem}{ext}')

        lines = parse_pagexml_lines(xml_bytes)
        text = unicodedata.normalize('NFC', '\n'.join(lines) + '\n')
        page_id = f'gm-{slugify(stem)}'
        assert_clean_text(text, page_id)

        img_out = pages_dir / f'{SOURCE}__{page_id}{ext}'
        txt_out = pages_dir / f'{SOURCE}__{page_id}.txt'
        img_out.write_bytes(img_bytes)
        txt_out.write_text(text, encoding='utf-8')

        with Image.open(img_out) as im:
            width, height = im.size

        rec = dict(FIELDS)
        rec.update({
            'page_id': page_id,
            'source_page': roll_ref,
            'source_work': f'{court_type}: {roll_ref}',
            'source_filename': f'{stem}{ext}',
            'source_xml': f'{stem}.xml',
            'source_xml_sha256': sha256(xml_bytes).hexdigest(),
            'document_date': approx_date,
            'item_url': img_url,
            'image_url': img_url,
            'reference_url': xml_url,
            'image_sha256': sha256(img_bytes).hexdigest(),
            'truth_sha256': sha256(text.encode('utf-8')).hexdigest(),
            'truth_chars': len(text),
            'truth_lines': len(lines),
            'width': width,
            'height': height,
            'primary_slot': 'en-hw-court-hand',
        })
        records.append(rec)

    pairs_path = out_dir / 'source-pairs.jsonl'
    with pairs_path.open('w', encoding='utf-8') as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + '\n')

    return records


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True, type=Path)
    ap.add_argument('--raw', required=True, type=Path)
    args = ap.parse_args()
    recs = stage(args.out, args.raw)
    total_chars = sum(r['truth_chars'] for r in recs)
    total_lines = sum(r['truth_lines'] for r in recs)
    digest = sha256(
        '\n'.join(f"{r['page_id']}:{r['image_sha256']}:{r['truth_sha256']}" for r in recs).encode()
    ).hexdigest()
    print(f'Staged {len(recs)} pages to {args.out}')
    print(f'Total chars: {total_chars} | Total lines: {total_lines} | Draw digest: {digest}')
    for r in recs:
        print(f"  {r['page_id']:32s} {r['width']}x{r['height']} lines={r['truth_lines']:>2d} chars={r['truth_chars']:>4d}")


if __name__ == '__main__':
    main()
