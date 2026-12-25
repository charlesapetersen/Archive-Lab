#!/usr/bin/env python3
"""Stage 13 proofread (level 3) pages of 19c handwritten Malay Jawi literary manuscripts.

Fills Tier 1.b slot id-ms-hw-jawi-ms (try 2/3, standard >=10-page floor) from four
independent Malay Jawi syair and hikayat manuscripts proofread on Malay Wikisource
(ms.wikisource.org) against Wikimedia Commons / Leiden University Libraries facsimiles:
- Syair Rakis (pages 1-9, 9 full pages, public domain, Brunei, composed c. 1845-1847,
  handwritten Jawi copy; File:Syair_Rakis.pdf).
- Syair Sultan Abdul Muluk, Leiden Or. 1740 (page 7, full 2-page spread, 4 columns,
  CC BY 4.0, Ali Haji of Riau / Zaleha).
- Syair Sinyor Kista (or Kosta), Leiden Or. 1895 (page 8 illuminated opening spread +
  page 61 closing folio, CC BY 4.0).
- Hikayat Si Miskin, Leiden Or. 3319 (page 9 illuminated opening spread, CC BY 4.0,
  Utung bin Akir / Kursyima).

Unproofread (level 1) pages (e.g. Or. 1696 p8/p9, Or. 1740 p8/p101) are excluded.
Zero LLM edits are applied to the human Wikisource transcriptions; only wiki markup
and hemistich delimiters are stripped and text is NFC-normalized.
"""

import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata

from PIL import Image

import extension_manifest as E
from extract_wikisource import NOINCLUDE_RE, PAGEQUALITY_RE

STRATUM = 'N290'
SOURCE = 'wikisource-ms-jawi-literary-mss'
DUMP_SHA256 = 'd5e84e94b27097671121114f6bb694722a7e301e3406bf6e7f8fd988defa93fb'
RAKIS_PDF_SHA256 = 'a1d1b67f44b319d0ee40f8a122cc362f305180d53d73add129ac8c7d2822001c'

COMMONS_PAGES = (
    (
        'or1740_p07',
        'or1740_p07.jpg',
        '96dfb65fa0f11f742ff469739bcb194ad8f135f9f442a3e3c6e4eeb5919a0085',
        'Laman:Syair Sultan Abdul Muluk Or. 1740.pdf/7',
        'https://ms.wikisource.org/wiki/Indeks:Syair_Sultan_Abdul_Muluk_Or._1740.pdf',
        'Leiden Or. 1740',
        7,
    ),
    (
        'or1895_p08',
        'or1895_p08.jpg',
        'a5059bfb46a1a60a40c90d7e845afbb750000410f43eb29500a54a8c0f360dab',
        'Laman:Syair Sinyor Kista (or Kosta) Or. 1895.pdf/8',
        'https://ms.wikisource.org/wiki/Indeks:Syair_Sinyor_Kista_(or_Kosta)_Or._1895.pdf',
        'Leiden Or. 1895',
        8,
    ),
    (
        'or1895_p61',
        'or1895_p61.jpg',
        'daecff899ffd1dd3c00bd9f80883dc51832c5f0e2094f89b757c98e4233451df',
        'Laman:Syair Sinyor Kista (or Kosta) Or. 1895.pdf/61',
        'https://ms.wikisource.org/wiki/Indeks:Syair_Sinyor_Kista_(or_Kosta)_Or._1895.pdf',
        'Leiden Or. 1895',
        61,
    ),
    (
        'or3319_p09',
        'or3319_p09.jpg',
        '37755ff0c695fc1307d2b8a95443c82dd2c979499c259330eedfec19378c5692',
        'Laman:Hikayat Si Miskin Or. 3319.pdf/9',
        'https://ms.wikisource.org/wiki/Indeks:Hikayat_Si_Miskin_Or._3319.pdf',
        'Leiden Or. 3319',
        9,
    ),
)

RAKIS_INDEX_URL = 'https://ms.wikisource.org/wiki/Indeks:Syair_Rakis.pdf'

FIELDS = {
    'stratum': STRATUM,
    'source': SOURCE,
    'collection': (
        'Malay Jawi literary manuscripts (19c): Syair Rakis (Brunei, c. 1845-1847, pp. 1-9), '
        'Syair Sultan Abdul Muluk (Leiden Or. 1740, p. 7), Syair Sinyor Kista (Leiden Or. 1895, '
        'pp. 8, 61), and Hikayat Si Miskin (Leiden Or. 3319, p. 9)'
    ),
    'language': 'Malay (Jawi)',
    'script': 'Arab',
    'era': '19c (c. 1845-1900)',
    'kind': 'Handwritten Malay Jawi literary manuscripts (syair verse and hikayat prose)',
    'licence': (
        'Public domain (File:Syair_Rakis.pdf, Brunei, c. 1900 copy of c. 1845-1847 text) and '
        'CC BY 4.0 (Leiden University Libraries MSS Or. 1740, Or. 1895, Or. 3319 via Wikimedia Commons).'
    ),
    'edition_url': 'https://ms.wikisource.org/wiki/Kategori:Laman_indeks_karya_yang_asal_dalam_bahasa_Melayu_bertulisan_Jawi',
    'publication_city': 'Brunei / Leiden',
    'publication_country': 'Brunei Darussalam / Netherlands',
    'publish_image': False,
    'convention': (
        'Includes only Proofread (pagequality level 3) Jawi-script pages from ms.wikisource.org '
        '(13 pages total: 9 Syair Rakis + 1 Or. 1740 spread + 2 Or. 1895 pages + 1 Or. 3319 spread). '
        'Unproofread level 1 pages are excluded. Wiki markup (noinclude, File:Basmala.svg, color, '
        'ميره, تڠه, رڠکڤ, rangkap, and {{ء}} -> ء) is stripped; syair hemistich delimiters '
        '(\\\\) are replaced by a single space preserving line breaks; text is NFC-normalized. '
        'Zero LLM edits applied to human text. Known minor proofreader typos remain verbatim '
        '(e.g. Syair Rakis p. 1 retains proofreader-entered forms as transcribed on Wikisource).'
    ),
    'contamination': (
        'All four manuscripts are public on Wikimedia Commons and ms.wikisource.org, so a '
        'web-trained model may have seen them. No CHURRO-DS overlap (n290-id-ms-hw-jawi-ms-churro-audit.json).'
    ),
    'gt_origin': 'external-human-unreviewed',
    'track': 'breadth',
}

FILE_RE = re.compile(r'\[\[File:[^\]]+\]\]', re.I)


def extract_reference(wikitext):
    s = NOINCLUDE_RE.sub('', wikitext)
    s = FILE_RE.sub('', s)
    prev = None
    while prev != s:
        prev = s
        s = re.sub(r'\{\{ء\}\}', 'ء', s)
        s = re.sub(r'\{\{ميره\|([^{}]*)\}\}', r'\1', s)
        s = re.sub(r'\{\{color\|[^|{}]*\|([^{}]*)\}\}', r'\1', s, flags=re.I)
        s = re.sub(r'\{\{تڠه\|([^{}]*)\}\}', r'\1', s)
        s = re.sub(r'\{\{رڠکڤ\s*\|([^{}]*)\}\}', r'\1', s, flags=re.S)
        s = re.sub(r'\{\{rangkap\s*\|(?:\s*teks\s*=\s*)?([^{}]*)\}\}', r'\1', s, flags=re.I | re.S)
    s = s.replace('\\\\', ' ')
    if re.search(r'\{\{|\}\}|\{\||\[\[|\]\]|<|&[a-z#0-9]+;', s):
        raise ValueError(f'leftover wiki markup in: {s!r}')
    lines = [' '.join(line.split()) for line in s.splitlines()]
    return unicodedata.normalize('NFC', re.sub(r'\n{3,}', '\n\n', '\n'.join(lines)).strip())


def load_pages(dump):
    data = dump.read_bytes()
    if sha256(data).hexdigest() != DUMP_SHA256:
        raise ValueError(f'API dump digest differs: {dump.name}')
    found = json.loads(data)['query']['pages']
    pages = {}
    for page in found.values() if isinstance(found, dict) else found:
        rev = page['revisions'][0]
        body = rev.get('slots', {}).get('main', rev)
        title = page['title']
        pages[title] = (int(rev['revid']), body.get('content', body.get('*')))
    return pages


def render_pdf_page_jpeg(pdf_path, page_number, work_dir):
    prefix = work_dir / f'rakis_{page_number:02d}'
    subprocess.run(
        ['pdftoppm', '-png', '-r', '150', '-singlefile', '-f', str(page_number), '-l', str(page_number),
         str(pdf_path), str(prefix)],
        check=True,
    )
    png_path = Path(f'{prefix}.png')
    with Image.open(png_path) as im:
        gray = im.convert('L')
        buf = io.BytesIO()
        gray.save(buf, format='JPEG', quality=92, optimize=True)
    return buf.getvalue()


def stage(input_dir, output, *, verify=True):
    dump = input_dir / 'wikisource_n290_dump.json'
    rakis_pdf = input_dir / 'Syair_Rakis.pdf'
    if sha256(rakis_pdf.read_bytes()).hexdigest() != RAKIS_PDF_SHA256:
        raise ValueError('Syair_Rakis.pdf digest differs')
    pages = load_pages(dump)
    staged = []
    with tempfile.TemporaryDirectory(prefix='n290-jawi-') as td:
        work_dir = Path(td)
        for num in range(1, 10):
            title = f'Laman:Syair Rakis.pdf/{num}'
            revid, wikitext = pages[title]
            qmatch = PAGEQUALITY_RE.search(wikitext)
            if not qmatch or qmatch.group(1) != '3':
                raise ValueError(f'{title} is not Proofread (level 3)')
            img_bytes = render_pdf_page_jpeg(rakis_pdf, num, work_dir)
            text = extract_reference(wikitext)
            staged.append(E.StagedPage(
                f'rakis_p{num:02d}',
                img_bytes,
                text,
                {
                    'witness': 'Syair Rakis (Brunei)',
                    'source_page': num,
                    'item_url': RAKIS_INDEX_URL,
                    'reference_url': f'https://ms.wikisource.org/wiki/Special:PermanentLink/{revid}',
                    'wikisource_title': title,
                    'wikisource_revid': revid,
                    'wikisource_quality_level': 3,
                    'source_image_sha256': RAKIS_PDF_SHA256,
                },
                suffix='.jpg',
            ))
        for page_id, fname, expected_sha, title, index_url, witness, src_page in COMMONS_PAGES:
            img_path = input_dir / fname
            img_bytes = img_path.read_bytes()
            if sha256(img_bytes).hexdigest() != expected_sha:
                raise ValueError(f'{fname} digest differs')
            revid, wikitext = pages[title]
            qmatch = PAGEQUALITY_RE.search(wikitext)
            if not qmatch or qmatch.group(1) != '3':
                raise ValueError(f'{title} is not Proofread (level 3)')
            text = extract_reference(wikitext)
            staged.append(E.StagedPage(
                page_id,
                img_bytes,
                text,
                {
                    'witness': witness,
                    'source_page': src_page,
                    'item_url': index_url,
                    'reference_url': f'https://ms.wikisource.org/wiki/Special:PermanentLink/{revid}',
                    'wikisource_title': title,
                    'wikisource_revid': revid,
                    'wikisource_quality_level': 3,
                    'source_image_sha256': expected_sha,
                },
                suffix='.jpg',
            ))
    return E.stage_stratum(
        output,
        staged,
        fields=FIELDS,
        image_checks={'fmt': 'JPEG', 'min_side': 600},
        min_pages=10,
        verify=verify,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input_dir', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--draft', action='store_true', help='Stage before registering the draw pin')
    args = parser.parse_args()
    stage(args.input_dir, args.output, verify=not args.draft)


if __name__ == '__main__':
    main()
