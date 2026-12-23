#!/usr/bin/env python3
"""Stage 20 validated (q4) pages of Gazzetta Musicale di Milano (1842) from it.wikisource.org + Wikimedia Commons."""

import argparse
from hashlib import sha256
import html
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata
from urllib.parse import quote

from PIL import Image

import extension_manifest as E

STRATUM = 'L82'
SOURCE = 'it-wikisource-gazzetta-musicale-1842'
DJVU_NAME = 'Gazzetta_Musicale_di_Milano__1842.djvu'
DJVU_URL = 'https://upload.wikimedia.org/wikipedia/commons/a/aa/Gazzetta_Musicale_di_Milano%2C_1842.djvu'
DJVU_SHA256 = 'f161e5a82ca831bc25d11fdb6d801f715373d4a604920364aa664e7130580939'
INDEX_URL = 'https://it.wikisource.org/wiki/Indice:Gazzetta_Musicale_di_Milano,_1842.djvu'
SELECTED_PAGES = (6, 7, 8, 9, 10, 15, 29, 52, 59, 122, 124, 126, 127, 144, 155, 171, 217, 220, 225, 229)

MASTHEAD_BOILERPLATE = (
    "GAZZETTA MUSICALE DI MILANO\n"
    "N. {issue}. DOMENICA {date}.\n"
    "Si pubblica ogni domenica. — Nel corso dell’anno si danno ai signori Associati dodici pezzi di scelta "
    "musica classica antica e moderna, destinati a comporre un volume in 4.° di centocinquanta pagine circa, "
    "il quale in apposito elegante frontespizio figurato si intitolerà Antologia classica musicale.\n"
    "La musique, par des inflexions vives, accentuées, et, pour ainsi dire, parlantes, exprime toutes les "
    "passions, peint tous les tableaux, rend tous les objets, soumet la nature entière à ses savantes "
    "imitations, et porte ainsi jusqu’au coeur de l’homme des sentiments propres à l’émouvoir. J. J. Rousseau.\n"
    "Il prezzo dell’associazione annua alla Gazzetta e all’Antologia classica musicale è di Aust. lire 24 "
    "anticipate. Pel semestre e pel trimestre in proporzione. L’affrancazione postale della sola Gazzetta "
    "per l’interno della Monarchia e per l’estero fino a confini è stabilita ad annue lire 4. — La spedizione "
    "dei pezzi di musica viene fatta mensilmente e franca di porto ai diversi corrispondenti dello Studio "
    "Ricordi, nel modo indicato nel Manifesto — Le associazioni si ricevono in Milano presso l’Ufficio della "
    "Gazzetta in casa Ricordi, contrada degli Omenoni N.° 1720; all’estero presso i principali negozianti di "
    "musica e presso gli Uffici postali. Le lettere, i gruppi, ec. vorranno essere mandati franchi di porto."
)

FIELDS = {
    'stratum': STRATUM,
    'source': SOURCE,
    'collection': 'Gazzetta Musicale di Milano, Anno I (1842), Giovanni Ricordi, Milano',
    'language': 'Italian',
    'script': 'Latn',
    'era': '1842 (pre-unification Italy, Kingdom of Lombardy–Venetia)',
    'kind': 'Printed 19th-century multi-column weekly newspaper/music gazette with footnotes',
    'licence': 'Public domain (published 1842; scan via Wikimedia Commons / Archivio Ricordi; '
               'ProofreadPage validated transcriptions CC BY-SA 4.0 via it.wikisource.org).',
    'edition_url': INDEX_URL,
    'publication_city': 'Milano',
    'publication_country': 'Italy',
    'convention': 'Twenty it.wikisource.org ProofreadPage level-4 (validated, two-user) pages from the '
                  '1842 volume (14 interior body pages and 6 issue-opener pages). Running page-number headers, '
                  'inline footnotes (appended in document order after the body), and colophon footers are kept. '
                  'The {{Gazzetta Musicale di Milano|issue|date}} masthead template is expanded for the 6 '
                  'issue-opener pages. {{Ec|printed|corrected}} keeps the printed reading (arg 1). '
                  'Original 1842 Italian orthography (Gennajo, esempii, stromenti, ecc.) is preserved in NFC; '
                  'wikitext formatting markup (italics, bold, section tags, small-caps, alignment templates) '
                  'is stripped.',
    'contamination': 'Public on Italian Wikisource and Wikimedia Commons; general-model training exposure '
                     'is possible/unknown. Audited against pinned CHURRO-DS cbeaba69 (see '
                     'l82-it-gazzetta-musicale-churro-audit.json).',
    'gt_origin': 'external-human-verified',
    'track': 'depth',
}


def _split_top_level(s, sep='|'):
    parts, buf, depth_t, depth_l = [], [], 0, 0
    i = 0
    while i < len(s):
        two = s[i:i + 2]
        if two == '{{':
            depth_t += 1
            buf.append(two)
            i += 2
            continue
        if two == '}}' and depth_t > 0:
            depth_t -= 1
            buf.append(two)
            i += 2
            continue
        if two == '[[':
            depth_l += 1
            buf.append(two)
            i += 2
            continue
        if two == ']]' and depth_l > 0:
            depth_l -= 1
            buf.append(two)
            i += 2
            continue
        if s[i] == sep and depth_t == 0 and depth_l == 0:
            parts.append(''.join(buf))
            buf = []
            i += 1
            continue
        buf.append(s[i])
        i += 1
    parts.append(''.join(buf))
    return parts


def _parse_template_args(raw_args):
    positional = []
    for part in raw_args:
        if '=' in part:
            k, _ = part.split('=', 1)
            if re.fullmatch(r'\s*[a-zA-Z0-9_-]+\s*', k):
                continue
        positional.append(part)
    return positional


def _expand_template(inner, refs):
    parts = _split_top_level(inner)
    name = parts[0].strip().casefold()
    pos = _parse_template_args(parts[1:])

    def val(idx):
        return _render_wikitext(pos[idx], refs) if idx < len(pos) else ''

    if name == 'gazzetta musicale di milano':
        return '\n' + MASTHEAD_BOILERPLATE.format(issue=val(0).strip(), date=val(1).strip()) + '\n'
    if name == 'rule':
        return '\n'
    if name in {'wl', 'autorecitato'}:
        return val(1) if len(pos) > 1 else val(0)
    if name == 'ec':
        # Keep printed reading (arg 1), never corrected arg 2.
        return val(0)
    if name in {'centrato', 'a destra', 'blocco a destra', 'ct'}:
        return '\n' + val(0) + '\n'
    if name == 'indentatura':
        return '\n' + (val(1) if len(pos) > 1 else val(0))
    if name in {'sc', 'larger', 'smaller', 'capolettera', 'nowrap', 'type', 't'}:
        return val(0)
    if name == 'rigaintestazione':
        vals = [val(i).strip() for i in range(min(3, len(pos)))]
        vals = [v for v in vals if v]
        return ('\n' + ' '.join(vals) + '\n') if vals else ''
    raise ValueError(f'Unhandled Wikisource template: {{{{{parts[0].strip()}}}}}')


def _render_wikitext(text, refs):
    # Strip HTML comments, pagequality, section markers, and <references/>.
    text = re.sub(r'<!--.*?-->', '', text, flags=re.S)
    text = re.sub(r'<pagequality\b[^>]*/>', '', text, flags=re.I)
    text = re.sub(r'<section\b[^>]*/>', '', text, flags=re.I)
    text = re.sub(r'<references\s*/>', '', text, flags=re.I)
    # Extract <ref>...</ref> bodies into refs list in document order.
    def _pull_ref(m):
        refs.append(_clean_ws(_render_wikitext(m.group(1), [])))
        return ''
    text = re.sub(r'<ref(?:\s[^>]*)?>(.*?)</ref>', _pull_ref, text, flags=re.S | re.I)

    # Expand balanced {{...}} templates.
    out, i = [], 0
    while i < len(text):
        if text[i:i + 2] == '{{':
            depth, j = 1, i + 2
            while j < len(text) and depth > 0:
                if text[j:j + 2] == '{{':
                    depth += 1
                    j += 2
                elif text[j:j + 2] == '}}':
                    depth -= 1
                    j += 2
                else:
                    j += 1
            if depth != 0:
                raise ValueError(f'Unbalanced template starting at: {text[i:i+60]!r}')
            out.append(_expand_template(text[i + 2:j - 2], refs))
            i = j
        else:
            out.append(text[i])
            i += 1
    text = ''.join(out)

    # Replace [[target|label]] or [[target]] wikilinks.
    text = re.sub(r'\[\[(?:[^|\]]*\|)?([^\]]+)\]\]', r'\1', text)
    # Replace block and inline HTML tags.
    text = re.sub(r'</?(?:br|hr)\s*/?>', '\n', text, flags=re.I)
    text = re.sub(r'</?(?:div|p|center)(?:\s[^>]*)?>', '\n', text, flags=re.I)
    text = re.sub(r'</?(?:big|small|sup|sub|span|i|b|em|strong|nowiki)(?:\s[^>]*)?>', '', text, flags=re.I)
    return html.unescape(text)


def _clean_ws(text):
    text = text.replace("'''", '').replace("''", '')
    text = text.replace('\u00a0', ' ')
    lines = [' '.join(line.split()) for line in text.splitlines()]
    lines = [line for line in lines if line]
    return unicodedata.normalize('NFC', '\n'.join(lines))


def extract_reference(wikitext):
    """Extract NFC plain-text transcription from a validated (level=4) it.wikisource.org ProofreadPage."""
    m = re.search(r'<pagequality\s+level="(\d)"\s+user="([^"]*)"', wikitext)
    if not m or m.group(1) != '4':
        raise ValueError(f'Expected level-4 validated page, got {m.group(0) if m else None}')
    validator = m.group(2)

    noinc = re.findall(r'<noinclude>(.*?)</noinclude>', wikitext, flags=re.S)
    header_raw = noinc[0] if noinc else ''
    footer_raw = noinc[1] if len(noinc) > 1 else ''
    body_raw = re.sub(r'<noinclude>.*?</noinclude>', '', wikitext, flags=re.S)

    refs = []
    header_txt = _clean_ws(_render_wikitext(header_raw, refs))
    body_txt = _clean_ws(_render_wikitext(body_raw, refs))
    footer_txt = _clean_ws(_render_wikitext(footer_raw, refs))

    sections = [s for s in (header_txt, body_txt, '\n'.join(refs), footer_txt) if s]
    out = unicodedata.normalize('NFC', '\n'.join(sections))
    for bad in ('{{', '}}', '[[', ']]', '<ref', '<section', '<pagequality', "'''", "''"):
        if bad in out:
            raise ValueError(f'Leftover wikitext token {bad!r} in extracted text')
    if len(out) < 500:
        raise ValueError(f'Unexpectedly short page ({len(out)} chars)')
    return out, validator


def load_api_pages(api_dir):
    pages = {}
    for p in sorted(api_dir.glob('gmm_1842_batch_*.json')):
        data = json.loads(p.read_text(encoding='utf-8'))
        for info in data.get('query', {}).get('pages', {}).values():
            title = info.get('title', '')
            if not title.startswith('Pagina:Gazzetta Musicale di Milano, 1842.djvu/'):
                continue
            num = int(title.rsplit('/', 1)[1])
            rev = (info.get('revisions') or [{}])[0]
            content = rev.get('slots', {}).get('main', {}).get('*', '')
            pages[num] = {
                'title': title,
                'revid': rev.get('revid'),
                'timestamp': rev.get('timestamp'),
                'user': rev.get('user'),
                'content': content,
            }
    return pages


def render_djvu_page(djvu_path, page_num, tmpdir):
    ppm = tmpdir / f'p{page_num:03d}.ppm'
    jpg = tmpdir / f'p{page_num:03d}.jpg'
    subprocess.run(
        ['ddjvu', '-format=ppm', f'-page={page_num}', '-size=2400x3200', str(djvu_path), str(ppm)],
        check=True,
    )
    with Image.open(ppm) as im:
        rgb = im.convert('RGB')
        rgb.save(jpg, 'JPEG', quality=92)
    return jpg.read_bytes()


def stage(api_dir, djvu_path, output, *, verify=True):
    api_pages = load_api_pages(api_dir)
    djvu_sha = sha256(djvu_path.read_bytes()).hexdigest()
    if djvu_sha != DJVU_SHA256:
        raise ValueError(f'Source DjVu digest differs: {djvu_sha}')
    staged = []
    with tempfile.TemporaryDirectory(prefix='l82-gmm-') as td:
        tmpdir = Path(td)
        for num in SELECTED_PAGES:
            info = api_pages[num]
            text, validator = extract_reference(info['content'])
            image = render_djvu_page(djvu_path, num, tmpdir)
            title = info['title']
            revid = info['revid']
            ref_url = f'https://it.wikisource.org/w/index.php?title={quote(title.replace(" ", "_"), safe=":/_,")}&oldid={revid}'
            staged.append(E.StagedPage(f'gmm1842-p{num:03d}', image, text, {
                'item_url': f'https://it.wikisource.org/wiki/{quote(title.replace(" ", "_"), safe=":/_,")}',
                'reference_url': ref_url,
                'reference_source_sha256': sha256(info['content'].encode('utf-8')).hexdigest(),
                'source_image_sha256': djvu_sha,
                'validator': validator,
                'revid': str(revid),
                'djvu_page': num,
            }))
    return E.stage_stratum(output, staged, fields=FIELDS, image_checks={'fmt': 'JPEG', 'min_side': 960},
                           verify=verify)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('api_dir', type=Path)
    parser.add_argument('djvu_path', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--draft', action='store_true', help='Stage before registering the draw pin')
    args = parser.parse_args()
    stage(args.api_dir, args.djvu_path, args.output, verify=not args.draft)


if __name__ == '__main__':
    main()
