#!/usr/bin/env python3
"""Stage 20 clean two-column Middle English folios from the Auchinleck Manuscript (c. 1330-1340).

Source images: Edinburgh, National Library of Scotland, Adv.MS.19.2.1 (IIIF v2 Image API,
https://dg-view.nls.uk/iiif/2/auchinleck%2F{folio}/full/1296,/0/default.jpg).
Source transcription: The Auchinleck Manuscript, eds. David Burnley and Alison Wiggins
(National Library of Scotland / University of Sheffield, v1.1, 2003),
https://auchinleck.nls.uk/mss/{text}.html.
"""

import argparse
from hashlib import sha256
import html as hmod
import json
from pathlib import Path
import re
import time
import unicodedata
import urllib.request

from PIL import Image

import extension_manifest as E

STRATUM = 'L84'
SOURCE = 'nls-auchinleck-adv-ms-19-2-1'
EDITION_URL = 'https://auchinleck.nls.uk/'

# 20 pristine full two-column folios (44+44=88 lines each, zero transcriber notes,
# zero editorial brackets/parentheses/braces, zero lacuna dots) drawn across 8 texts.
# Each tuple is (text_slug, text_title, folio).
SELECTED_PAGES = (
    ('tars', 'The King of Tars', '12r'),
    ('amiloun', 'Amis and Amiloun', '49r'),
    ('amiloun', 'Amis and Amiloun', '52v'),
    ('amiloun', 'Amis and Amiloun', '55v'),
    ('guy_cp', 'Guy of Warwick (couplets)', '116r'),
    ('guy_cp', 'Guy of Warwick (couplets)', '123r'),
    ('guy_cp', 'Guy of Warwick (couplets)', '124v'),
    ('guy_st', 'Guy of Warwick (stanzas)', '148v'),
    ('guy_st', 'Guy of Warwick (stanzas)', '162r'),
    ('guy_st', 'Guy of Warwick (stanzas)', '164v'),
    ('beues', 'Sir Beues of Hamtoun', '184v'),
    ('beues', 'Sir Beues of Hamtoun', '192v'),
    ('beues', 'Sir Beues of Hamtoun', '196v'),
    ('arthur', 'Of Arthour and of Merlin', '206r'),
    ('arthur', 'Of Arthour and of Merlin', '207v'),
    ('arthur', 'Of Arthour and of Merlin', '215v'),
    ('tristrem', 'Sir Tristrem', '283r'),
    ('tristrem', 'Sir Tristrem', '287r'),
    ('tristrem', 'Sir Tristrem', '289v'),
    ('horn', 'Horn Childe and Maiden Rimnild', '322r'),
)

FIELDS = {
    'stratum': STRATUM,
    'source': SOURCE,
    'collection': (
        'Edinburgh, National Library of Scotland, Adv.MS.19.2.1 (The Auchinleck Manuscript, '
        'c. 1330-1340, London; digital edition eds. David Burnley and Alison Wiggins, '
        'v1.1, 2003, https://auchinleck.nls.uk/)'
    ),
    'language': 'English',
    'script': 'Latn',
    'era': '1330-1340 (14th-century Middle English)',
    'kind': '14th-century Middle English vernacular bookhand (two-column verse manuscript)',
    'licence': (
        'Digital edition and images hosted by National Library of Scotland (auchinleck.nls.uk), '
        'eds. David Burnley & Alison Wiggins (2003, v1.1). Private benchmark storage only; '
        'publish_image=false.'
    ),
    'edition_url': EDITION_URL,
    'publication_city': 'London',
    'publication_country': 'United Kingdom',
    'publish_image': False,
    'convention': (
        'Twenty complete two-column folios (44+44=88 verse lines per folio where unrubricated, '
        'zero lacunae, zero transcriber popup notes, zero editorial brackets/braces/parentheses) '
        'from The Auchinleck Manuscript (Adv.MS.19.2.1, c. 1330-1340), drawn across 8 texts '
        '(The King of Tars, Amis and Amiloun, Guy of Warwick couplets & stanzas, Sir Beues of '
        'Hamtoun, Of Arthour and of Merlin, Sir Tristrem, Horn Childe & Maiden Rimnild). '
        'Paired 1-to-1 with NLS IIIF v2 full-folio JPEGs (1296px wide). Per the Burnley & '
        'Wiggins (2003) editorial policy: thorn (Þ/þ), yogh (ȝ, U+021D; upper-case mapped to '
        'lower-case by the edition), pilcrow (¶), and manuscript i/j, u/v, ff spellings are '
        'preserved; Tironian et is rendered as &; long ſ is normalized to s; conventional '
        'scribal abbreviations are silently expanded; punctuation and capitalization follow '
        'light modern practice; common compound spacing is regularized. Verse columns are '
        'extracted in reading order (column a then column b), single newline per verse line, '
        'NFC-normalized; folio markers, line numbers, and HTML chrome are excluded.'
    ),
    'contamination': (
        'The Auchinleck Manuscript online edition (auchinleck.nls.uk, 2003) is widely known '
        'in Middle English literary corpora, so general-model text pretraining exposure is '
        'likely/unknown. Audited against pinned CHURRO-DS cbeaba69 (see '
        'l84-en-auchinleck-1330-churro-audit.json).'
    ),
    'gt_origin': 'external-human-verified',
    'track': 'depth',
}

USER_AGENT = 'Mozilla/5.0'


def fetch_bytes(url: str, cache_path: Path | None = None, timeout: int = 30) -> bytes:
    if cache_path and cache_path.exists():
        return cache_path.read_bytes()
    req = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
    if cache_path:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_bytes(data)
    return data


def parse_auchinleck_columns(raw_html: str) -> dict[str, dict]:
    tokens = re.findall(
        r'<div class="divvy50">(.*?)</div>|<span class="mssspan">(.*?)</span>',
        raw_html,
        re.S,
    )
    cols: dict[str, dict] = {}
    cur = None
    for a, b in tokens:
        chunk = a or b
        m = re.search(r'\{f\.(\d+[rv][ab])\}', chunk)
        if m:
            cur = m.group(1)
            cols.setdefault(cur, {'lines': [], 'notes': 0})
        if cur is None:
            continue
        if 'myLayer' in chunk or 'note.gif' in chunk:
            cols[cur]['notes'] += 1
        clean = re.sub(r'<div id="myLayer.*$', '', chunk, flags=re.S)
        clean = re.sub(r'<a\s[^>]*>.*?</a>', '', clean, flags=re.S)
        clean = re.sub(r'<font[^>]*color="#E1DDD0"[^>]*>.*?</font>', '', clean, flags=re.S)
        clean = re.sub(r'<[^>]+>', '', clean)
        clean = clean.replace('&#182', '¶')
        clean = hmod.unescape(clean)
        clean = re.sub(r'\{f\.\d+[rv][ab]\}', '', clean)
        if b:
            clean = re.sub(r'^\s*\d+\s*', '', clean)
        clean = re.sub(r'\s+', ' ', clean).strip()
        if clean:
            cols[cur]['lines'].append(clean)
    return cols


def assert_clean_text(text: str, page_id: str) -> None:
    if not text:
        raise ValueError(f'{page_id}: empty text')
    for bad in ('[', ']', '{', '}', '(', ')', '..', '<', '>'):
        if bad in text:
            raise ValueError(f'{page_id}: forbidden marker {bad!r}')
    if '&' in re.sub(r'&(?=\s|$)', '', text):
        # Allow standalone '&' (Tironian et), reject stray HTML entities like &#541; or &thorn;
        m = re.search(r'&[#a-zA-Z0-9]+;?', text)
        if m:
            raise ValueError(f'{page_id}: unescaped HTML entity {m.group(0)!r}')
    for ch in text:
        cp = ord(ch)
        if 0xE000 <= cp <= 0xF8FF:
            raise ValueError(f'{page_id}: PUA codepoint U+{cp:04X}')
        if cp == 0xFFFD:
            raise ValueError(f'{page_id}: replacement character U+FFFD')


def stage(out_dir: Path, cache_dir: Path) -> list[dict]:
    pages_dir = out_dir / 'pages'
    pages_dir.mkdir(parents=True, exist_ok=True)
    html_cache = cache_dir / 'html'
    img_cache = cache_dir / 'iiif'
    html_cache.mkdir(parents=True, exist_ok=True)
    img_cache.mkdir(parents=True, exist_ok=True)

    parsed_by_text: dict[str, dict] = {}
    html_shas: dict[str, str] = {}
    records: list[dict] = []

    for slug, title, folio in SELECTED_PAGES:
        if slug not in parsed_by_text:
            url = f'https://auchinleck.nls.uk/mss/{slug}.html'
            raw = fetch_bytes(url, html_cache / f'{slug}.html')
            html_shas[slug] = sha256(raw).hexdigest()
            parsed_by_text[slug] = parse_auchinleck_columns(raw.decode('utf-8', errors='replace'))
        cols = parsed_by_text[slug]
        ca = cols.get(f'{folio}a')
        cb = cols.get(f'{folio}b')
        if not ca or not cb:
            raise ValueError(f'{slug} f.{folio}: missing column a or b')
        if ca['notes'] or cb['notes']:
            raise ValueError(f'{slug} f.{folio}: unexpected transcriber notes ({ca["notes"]}, {cb["notes"]})')

        text = unicodedata.normalize('NFC', '\n'.join(ca['lines'] + cb['lines']) + '\n')
        page_id = f'auchinleck-{folio}-{slug}'
        assert_clean_text(text, page_id)

        folio_num, folio_side = int(folio[:-1]), folio[-1]
        iiif_id = f'{folio_num:03d}{folio_side}'
        img_url = f'https://dg-view.nls.uk/iiif/2/auchinleck%2F{iiif_id}/full/1296,/0/default.jpg'
        img_bytes = fetch_bytes(img_url, img_cache / f'{iiif_id}.jpg')
        if not (img_cache / f'{iiif_id}.jpg').exists():
            time.sleep(0.2)

        img_out = pages_dir / f'{SOURCE}__{page_id}.jpg'
        txt_out = pages_dir / f'{SOURCE}__{page_id}.txt'
        img_out.write_bytes(img_bytes)
        txt_out.write_text(text, encoding='utf-8')

        with Image.open(img_out) as im:
            width, height = im.size

        rec = dict(FIELDS)
        rec.update({
            'page_id': page_id,
            'source_page': folio,
            'source_work': title,
            'source_html': f'https://auchinleck.nls.uk/mss/{slug}.html',
            'source_html_sha256': html_shas[slug],
            'item_url': f'https://dg-view.nls.uk/iiif/2/auchinleck%2F{iiif_id}/info.json',
            'reference_url': f'https://auchinleck.nls.uk/mss/{slug}.html',
            'doc_type': 'handwriting',
            'licence_permits_images': False,
            'image_url': img_url,
            'image_sha256': sha256(img_bytes).hexdigest(),
            'truth_sha256': sha256(text.encode('utf-8')).hexdigest(),
            'truth_chars': len(text),
            'truth_lines': len(text.splitlines()),
            'width': width,
            'height': height,
            'column_lines': [len(ca['lines']), len(cb['lines'])],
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
    ap.add_argument('--cache', required=True, type=Path)
    args = ap.parse_args()
    recs = stage(args.out, args.cache)
    total_chars = sum(r['truth_chars'] for r in recs)
    total_lines = sum(r['truth_lines'] for r in recs)
    digest = sha256('\n'.join(f"{r['page_id']}:{r['image_sha256']}:{r['truth_sha256']}" for r in recs).encode()).hexdigest()
    print(f'Staged {len(recs)} pages to {args.out}')
    print(f'Total chars: {total_chars} | Total lines: {total_lines} | Draw digest: {digest}')
    for r in recs:
        print(f"  {r['page_id']:26s} {r['width']}x{r['height']} lines={r['column_lines']} chars={r['truth_chars']}")


if __name__ == '__main__':
    main()
