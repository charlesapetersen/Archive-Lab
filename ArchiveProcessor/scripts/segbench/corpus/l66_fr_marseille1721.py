#!/usr/bin/env python3
"""Stage 40 clean 18c Early Modern French printed book pages (1721) from fr.wikisource.org."""
import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata
from urllib.parse import quote

from PIL import Image

import common as C
import extension_manifest as E


STRATUM = 'L66'
SOURCE = 'fr-wikisource-marseille-peste-1721'
DJVU_NAME = 'Relation_historique_de_la_peste_de_Marseille_en_1720__1721.djvu'
DJVU_TITLE = 'File:Relation historique de la peste de Marseille en 1720, 1721.djvu'
DJVU_SHA1 = 'a85eb3c27426434bb5ccaf215cdb0d2830183902'
DJVU_SHA256 = 'e26ddcf09bf21d356430b6068fbc971042e30a76b9ae4a27ff984059190983aa'
CACHE_DIR = C.CACHE.parent / 'W52.bench-expand-depth-fr-18c'
DJVU_PATH = CACHE_DIR / 'sample' / DJVU_NAME
PINNED_JSON = CACHE_DIR / 'pinned-40.json'
STAGE = CACHE_DIR / 'staged'
FIELDS = {
    'stratum': STRATUM,
    'source': SOURCE,
    'collection': 'Jean-Baptiste Bertrand, Relation historique de la peste de Marseille en 1720 (Cologne [Marseille]: Pierre Marteau, 1721) — fr.wikisource ProofreadPage',
    'language': 'French',
    'script': 'Latn',
    'era': '1721 (18th-century Early Modern French printed book)',
    'kind': 'Printed 18c Early Modern French letterpress book with authentic long-s (ſ) and pre-reform orthography',
    'licence': 'Public domain (1721 imprint; Wikimedia Commons DjVu + fr.wikisource CC BY-SA 4.0 proofread text; publish_image=false)',
    'edition_url': 'https://fr.wikisource.org/wiki/Livre:Relation_historique_de_la_peste_de_Marseille_en_1720,_1721.djvu',
    'convention': 'Forty evenly spaced pure-prose ProofreadPage quality-3 pages (26 even, 14 odd; '
                  'DjVu leaves 32–473) rendered at native resolution to RGB PNG from the pinned '
                  'Wikimedia Commons DjVu (SHA-256 e26ddcf09bf21d356430b6068fbc971042e30a76b9ae4a27ff984059190983aa, '
                  '1,316–1,420 px wide × ~2,332 px tall). Deterministic wikitext extraction from '
                  'pinned fr.wikisource revision IDs: preserves authentic 18c orthography and '
                  'long-s (ſ, 1,146 occurrences), keeps running header ({{Nr}}), resolves page-boundary '
                  'hyphenation templates to the fragment visible on the page ({{tiret|A|B}}->A, '
                  '{{tiret2|A|B}}->B), unwraps {{sc}}, strips italics/markup, NFC-normalized. '
                  'Excludes pages with signature marks ({{d}}), marginal quote marks („), {{Corr}}, '
                  'headings, footnotes, tables, or editorial markup; 0 PUA, 0 Latin Extended-D, 0 residual markup.',
    'contamination': '1721 print text is public domain and OCR/reprints circulate online, so '
                     'general-model exposure is unknown. Checked against pinned CHURRO-DS cbeaba69.',
    'gt_origin': 'external-human-verified',
    'track': 'depth',
}


def parse_nr(header: str) -> str:
    m3 = re.search(r'\{\{Nr\|([^|]*)\|([^|]+)\|([^\}]+)\}\}', header)
    if m3:
        parts = [p.replace("''", '').strip() for p in m3.groups()]
        return ' '.join(p for p in parts if p)
    m2 = re.search(r'\{\{Nr\|([^|]+)\|([^\}]+)\}\}', header)
    if m2:
        parts = [p.replace("''", '').strip() for p in m2.groups()]
        return ' '.join(p for p in parts if p)
    raise ValueError(f'Missing {{{{Nr}}}} running header: {header[:120]!r}')


def clean_wikitext(txt: str, page_num: int) -> str:
    if not re.search(r'<pagequality level="[34]"', txt):
        raise ValueError(f'Page {page_num} is below ProofreadPage quality level 3')
    if any(q in txt for q in ('„', '“', '«', '»')):
        raise ValueError(f'Page {page_num} contains marginal/guillemet quote marks')
    m_end = txt.find('</noinclude>')
    if m_end == -1:
        raise ValueError(f'Page {page_num} missing header </noinclude>')
    header = txt[:m_end]
    body = txt[m_end + len('</noinclude>'):]
    footer_m = re.search(r'<noinclude>(.*?)</noinclude>', body, flags=re.S)
    footer = footer_m.group(1) if footer_m else ''
    if '{{d|' in footer:
        raise ValueError(f'Page {page_num} carries a signature mark {{{{d}}}}')
    body_clean = re.sub(r'<noinclude>.*?</noinclude>', '', body, flags=re.S)
    hdr = parse_nr(header)
    body_tpls = set(tm.group(1).strip() for tm in re.finditer(r'\{\{\s*([^|\}\n]+)', body_clean))
    bad_tpls = body_tpls - {'tiret', 'tiret2', 'sc', 'brn'}
    if bad_tpls:
        raise ValueError(f'Page {page_num} has disallowed templates: {sorted(bad_tpls)}')
    for bad in ('<ref', '{|', '[[', '<table', '<poem', '<hr', '<div', '<span', '<center', '<br', '<blockquote', '<!--'):
        if bad in body_clean:
            raise ValueError(f'Page {page_num} has disallowed tag: {bad}')
    s = body_clean
    s = re.sub(r'<includeonly>.*?</includeonly>', '', s, flags=re.S)
    s = re.sub(r'<section[^>]*/>', '', s)
    s = re.sub(r'<nowiki\s*/>', '', s)
    s = re.sub(r'\{\{tiret\|([^|]+)\|([^\}]+)\}\}', r'\1', s)
    s = re.sub(r'\{\{tiret2\|([^|]+)\|([^\}]+)\}\}', r'\2', s)
    s = re.sub(r'\{\{sc\|([^\}]+)\}\}', r'\1', s)
    s = re.sub(r'\{\{brn\|[^}]+\}\}', '', s)
    s = s.replace("''", '')
    if any(ch in s for ch in '{}[]<>|\\'):
        raise ValueError(f'Page {page_num} has residual markup characters')
    out_lines = [hdr]
    prev_blank = False
    for raw_ln in s.splitlines():
        ln = raw_ln.strip()
        if not ln:
            if not prev_blank and len(out_lines) > 1:
                out_lines.append('')
            prev_blank = True
        else:
            out_lines.append(ln)
            prev_blank = False
    while out_lines and out_lines[-1] == '':
        out_lines.pop()
    text = unicodedata.normalize('NFC', '\n'.join(out_lines) + '\n')
    if len(text) < 700:
        raise ValueError(f'Page {page_num} too short: {len(text)} chars')
    if any(unicodedata.category(c).startswith('C') and c not in '\n' for c in text):
        raise ValueError(f'Page {page_num} contains control/PUA characters')
    if any(0xA720 <= ord(c) <= 0xA7FF for c in text):
        raise ValueError(f'Page {page_num} contains Latin Extended-D characters')
    return text


def render_djvu_page_png(djvu_path: Path, page_num: int) -> bytes:
    with tempfile.NamedTemporaryFile(suffix='.tif', delete=True) as tmp:
        subprocess.run(
            ['ddjvu', '-format=tiff', f'-page={page_num}', str(djvu_path), tmp.name],
            check=True,
        )
        with Image.open(tmp.name) as im:
            rgb = im.convert('RGB')
            buf = io.BytesIO()
            rgb.save(buf, format='PNG', optimize=True)
            return buf.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', type=Path, default=STAGE)
    parser.add_argument('--djvu', type=Path, default=DJVU_PATH)
    parser.add_argument('--pinned', type=Path, default=PINNED_JSON)
    args = parser.parse_args()

    actual_djvu_sha = sha256(args.djvu.read_bytes()).hexdigest()
    if actual_djvu_sha != DJVU_SHA256:
        raise ValueError(f'DjVu SHA-256 mismatch: {actual_djvu_sha} != {DJVU_SHA256}')

    entries = json.loads(args.pinned.read_text())
    pages = []
    for entry in entries:
        num = int(entry['page'])
        text = clean_wikitext(entry['content'], num)
        img_bytes = render_djvu_page_png(args.djvu, num)
        C.verify_image(img_bytes, fmt='PNG', min_side=1000, portrait=True)
        revid = entry['revid']
        page_title = entry['title']
        item_url = f'https://commons.wikimedia.org/wiki/{quote(DJVU_TITLE)}#page={num}'
        ref_url = f'https://fr.wikisource.org/w/index.php?title={quote(page_title)}&oldid={revid}'
        pages.append(
            E.StagedPage(
                f'p{num:03d}',
                img_bytes,
                text,
                {
                    'item_url': item_url,
                    'reference_url': ref_url,
                    'reference_source_sha256': sha256(entry['content'].encode('utf-8')).hexdigest(),
                    'source_image_sha256': sha256(img_bytes).hexdigest(),
                    'djvu_page': num,
                    'djvu_sha1': DJVU_SHA1,
                    'djvu_sha256': DJVU_SHA256,
                    'wikisource_revid': revid,
                    'wikisource_user': entry['user'],
                    'wikisource_timestamp': entry['timestamp'],
                },
                suffix='.png',
            )
        )

    E.stage_stratum(
        args.stage,
        pages,
        fields=FIELDS,
        image_checks={'fmt': 'PNG', 'min_side': 1000, 'portrait': True},
        min_pages=40,
    )
    print(
        f'Staged {len(pages)} pages -> {args.stage} '
        f'(chars={sum(len(p.truth) for p in pages):,}, '
        f'long_s={sum(p.truth.count("ſ") for p in pages):,})'
    )


if __name__ == '__main__':
    main()
