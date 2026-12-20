#!/usr/bin/env python3
"""Freeze 20 single-column 19th-century isiZulu newspaper letters from Inkanyiso yase Natal (1890–1893).

Source: Five Hundred Year Archive (FHYA) EMANDULO (University of Cape Town), Magema Magwaza Fuze
collection — scanned issues of *Inkanyiso yase Natal* (Pietermaritzburg, edited by Solomon Khumalo)
paired 1-to-1 with diplomatic human transcriptions prepared by Sizakele Gumede (MA, Historical
Studies, UCT, 2022).
"""
from argparse import ArgumentParser
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
import subprocess
import unicodedata

from PIL import Image

SOURCE = 'emandulo-inkanyiso-zulu'
BASE_URL = 'https://emandulo.apc.uct.ac.za/collection/Fuze/'
LICENCE = (
    'FHYA EMANDULO (University of Cape Town) scans and human transcriptions by Sizakele Gumede '
    '(2022), CC BY-NC-ND 4.0. Internal noncommercial evaluation. Cite Five Hundred Year Archive '
    '(FHYA), Magema Magwaza Fuze Collection, Inkanyiso yase Natal.'
)
CONVENTION = (
    'Single-column 19th-century isiZulu newspaper letter crop from Inkanyiso yase Natal '
    '(1890–1893, Magema Magwaza Fuze). Read the column top to bottom from the salutation/header '
    'through the signature line (and any dateline). Preserve original 19th-century isiZulu '
    'orthography (e.g. "ukuti", "umteto", "ngitsho") as printed, NFC-normalized. FHYA metadata '
    'headers/footers (NEWSPAPER/DATE/OFFENSIVE WORDS/LEGEND/TRANSCRIBER) are stripped; words '
    'wrapped across line breaks are kept as line-broken/joined in the FHYA typescript.'
)

# (page_id, issue_date, printed_page, column, scan_pdf, ts_pdf, (x0, y0, x1, y1))
PAGES = [
    ('1890-09-06-p4-c2', '1890-09-06', 4, 2, 'IYN_Sept_6_1890_p_4_c_2.pdf',   'Inkanyiso_6_September_1890.pdf', (0.338, 0.345, 0.645, 0.530)),
    ('1890-12-13-p4-c3', '1890-12-13', 4, 3, 'IYN_Dec_13_1890_p_4_c_3.pdf',   'Inkanyiso_13_December_1890.pdf', (0.668, 0.145, 0.965, 0.315)),
    ('1891-03-19-p6-c3', '1891-03-19', 6, 3, 'IYN_March_19_1891_p_6_c_3.pdf', 'Inkanyiso_19_March_1891.pdf',    (0.665, 0.060, 0.968, 0.438)),
    ('1891-04-16-p5-c3', '1891-04-16', 5, 3, 'IYN_April_16_1891_p_5_c_3.pdf', 'Inkanyiso_16_April_1891.pdf',    (0.675, 0.822, 0.975, 0.962)),
    ('1891-04-23-p5-c3', '1891-04-23', 5, 3, 'IYN_April_23_1891_p_5_c_3.pdf', 'Inkanyiso_23_April_1891.pdf',    (0.668, 0.764, 0.972, 0.955)),
    ('1891-05-07-p9-c1', '1891-05-07', 9, 1, 'IYN_May_7_1891_p_9_c_1.pdf',    'Inkanyiso_7_May_1891.pdf',       (0.242, 0.265, 0.482, 0.742)),
    ('1891-06-25-p5-c3', '1891-06-25', 5, 3, 'IYN_June_25_1891_p_5_c_3.pdf',  'Inkanyiso_25_June_1891.pdf',     (0.665, 0.625, 0.965, 0.975)),
    ('1891-07-16-p6-c1', '1891-07-16', 6, 1, 'IYN_July_16_1891_p_6_c_1.pdf',  'Inkanyiso_16_July_1891.pdf',     (0.025, 0.315, 0.252, 0.728)),
    ('1891-07-30-p6-c1', '1891-07-30', 6, 1, 'IYN_July_30_1891_p_6_c_1.pdf',  'Inkanyiso_30_July_1891.pdf',     (0.045, 0.056, 0.275, 0.452)),
    ('1891-09-03-p6-c1', '1891-09-03', 6, 1, 'IYN_Sept_3_1891_p_6_c_1.pdf',   'Inkanyiso_3_September_1891.pdf', (0.042, 0.068, 0.320, 0.252)),
    ('1891-12-24-p5-c2', '1891-12-24', 5, 2, 'IYN_Dec_24_1891_p_5_c_2.pdf',   'Inkanyiso_24_December_1891.pdf', (0.375, 0.720, 0.680, 0.942)),
    ('1892-01-28-p5-c1', '1892-01-28', 5, 1, 'IYN_Jan_28_1892_p_5_c_1.pdf',   'Inkanyiso_28_January_1892.pdf',  (0.055, 0.502, 0.355, 0.885)),
    ('1892-02-18-p5-c2', '1892-02-18', 5, 2, 'IYN_Feb_18_1892_p_5_c_2.pdf',   'Inkanyiso_18_February_1892.pdf', (0.055, 0.785, 0.355, 0.975)),
    ('1892-03-24-p5-c1', '1892-03-24', 5, 1, 'IYN_March_24_1892_p_5_c_1.pdf', 'Inkanyiso_24_March_1892.pdf',    (0.032, 0.678, 0.348, 0.868)),
    ('1892-06-23-p5-c2', '1892-06-23', 5, 2, 'IYN_June_23_1892_p_5_c_2.pdf',  'Inkanyiso_23_June_1892.pdf',     (0.348, 0.440, 0.652, 0.695)),
    ('1892-07-07-p5-c1', '1892-07-07', 5, 1, 'IYN_July_7_1892_p_5_c_1.pdf',   'Inkanyiso_7_July_1892.pdf',      (0.032, 0.060, 0.348, 0.232)),
    ('1892-07-14-p5-c2', '1892-07-14', 5, 2, 'IYN_July_14_1892_p_5_c_2.pdf',  'Inkanyiso_14_July_1892_.pdf',    (0.365, 0.265, 0.595, 0.542)),
    ('1892-11-04-p4-c3', '1892-11-04', 4, 3, 'IYN_Nov_4_1892_p_4_c_3.pdf',    'Inkanyiso_4_November_1892.pdf',  (0.665, 0.435, 0.968, 0.650)),
    ('1893-04-28-p3-c4', '1893-04-28', 3, 4, 'IYN_April_28_1893_p_3_c_4.pdf', 'Inkanyiso_28_April_1893.pdf',    (0.592, 0.025, 0.785, 0.275)),
    ('1893-06-09-p3-c4', '1893-06-09', 3, 4, 'IYN_June_9_1893_p_3_c_4.pdf',   'Inkanyiso_9_June_1893.pdf',      (0.418, 0.680, 0.555, 0.905)),
]


def file_sha256(path: Path) -> str:
    with path.open('rb') as f:
        return file_digest(f, 'sha256').hexdigest()


def extract_body(ts_pdf: Path) -> str:
    """Deterministically strip FHYA metadata header and LEGEND/TRANSCRIBER footer."""
    raw = subprocess.check_output(['pdftotext', str(ts_pdf), '-'], text=True)
    raw = raw.replace('\x0c', '\n')
    lines = [ln.rstrip() for ln in raw.splitlines()]

    # Drop everything through the OFFENSIVE WORDS/TERMS line
    start = 0
    for i, ln in enumerate(lines):
        if ln.strip().upper().startswith('OFFENSIVE WORDS/TERMS:'):
            start = i + 1
            break
    if start == 0:
        raise ValueError(f'{ts_pdf.name}: missing OFFENSIVE WORDS/TERMS header marker')

    # Drop from LEGEND: or TRANSCRIBER: onward, keeping any floating signature line after TRANSCRIBER
    body = []
    trailing_sig = []
    in_footer = False
    for ln in lines[start:]:
        s = ln.strip()
        if not in_footer and (s.upper().startswith('LEGEND:') or s.upper().startswith('TRANSCRIBER:')):
            in_footer = True
            continue
        if in_footer:
            if s and not any(k in s for k in ('[ ? ]', '[ ]', 'TRANSCRIBER:', 'LEGEND:', 'Sizakele Gumede', 'MA in Historical Studies')):
                trailing_sig.append(s)
            continue
        if not any(x.strip() for x in body) and re.match(r'^Inkanyiso,\s+\d+', s):
            continue
        body.append(ln)

    body.extend(trailing_sig)
    # Remove leading/trailing blank lines and collapse runs of >1 blank line
    cleaned = []
    prev_blank = True
    for ln in body:
        s = ' '.join(ln.split())
        if not s:
            if not prev_blank:
                cleaned.append('')
            prev_blank = True
        else:
            cleaned.append(s)
            prev_blank = False
    while cleaned and not cleaned[-1]:
        cleaned.pop()
    text = unicodedata.normalize('NFC', '\n'.join(cleaned))
    if len(text) < 400:
        raise ValueError(f'{ts_pdf.name}: extracted body too short ({len(text)} chars)')
    return text


def freeze(stage: Path):
    scans_dir = stage / 'scans'
    ts_dir = stage / 'ts'
    rendered_dir = stage / 'rendered'
    pages_dir = stage / 'pages'
    pages_dir.mkdir(parents=True, exist_ok=True)
    rendered_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    for page_id, issue_date, printed_page, column, scan_fn, ts_fn, crop in PAGES:
        scan_pdf = scans_dir / scan_fn
        ts_pdf = ts_dir / ts_fn
        stem_png = rendered_dir / scan_pdf.stem
        rendered_png = rendered_dir / f'{scan_pdf.stem}-1.png'
        if not rendered_png.exists():
            subprocess.run(
                ['pdftoppm', '-png', '-r', '220', '-f', '1', '-l', '1', str(scan_pdf), str(stem_png)],
                check=True,
            )
            matches = sorted(rendered_dir.glob(f'{scan_pdf.stem}-*.png'))
            rendered_png = matches[0]

        with Image.open(rendered_png) as im:
            w, h = im.size
            x0, y0, x1, y1 = crop
            px_box = (int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h))
            cropped = im.crop(px_box).convert('RGB')
            out_stem = pages_dir / f'{SOURCE}__{page_id}'
            img_out = out_stem.with_suffix('.png')
            cropped.save(img_out)
            cw, ch = cropped.size

        text = extract_body(ts_pdf)
        truth_bytes = (text + '\n').encode('utf-8')
        out_stem.with_suffix('.txt').write_bytes(truth_bytes)

        rows.append(dict(
            stratum='L57',
            source=SOURCE,
            page_id=page_id,
            issue_date=issue_date,
            printed_page=printed_page,
            column=column,
            collection='Inkanyiso yase Natal (Pietermaritzburg, 1890–1893; Magema Magwaza Fuze correspondence)',
            language='isiZulu',
            script='Latn',
            era='19th century (1890–1893)',
            document_date=issue_date,
            document_type='Newspaper (single-column letter crop)',
            kind='Newspaper',
            publication_city='Pietermaritzburg',
            publication_country='South Africa',
            item_url=f'{BASE_URL}Inkanyiso/{scan_fn}',
            reference_url=f'{BASE_URL}typescripts/Inkanyiso/{ts_fn}',
            work_url='https://emandulo.apc.uct.ac.za/',
            scan_pdf_sha256=file_sha256(scan_pdf),
            reference_pdf_sha256=file_sha256(ts_pdf),
            scan_crop_norm=list(crop),
            scan_crop_px=list(px_box),
            width=cw,
            height=ch,
            image_sha256=sha256(img_out.read_bytes()).hexdigest(),
            truth_sha256=sha256(truth_bytes).hexdigest(),
            truth_chars=len(text),
            licence=LICENCE,
            convention=CONVENTION,
            contamination='Public 19th-century isiZulu newspaper serial via FHYA EMANDULO. See the L57 pinned CHURRO-DS audit.',
            licence_permits_images=False,
            publish_image=False,
        ))

    pairs_path = stage / 'source-pairs.jsonl'
    pairs_path.write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows), encoding='utf-8')
    draw_digest = sha256(
        '\n'.join(f"{r['page_id']}:{r['image_sha256']}:{r['truth_sha256']}" for r in rows).encode('utf-8')
    ).hexdigest()
    print(f'Staged {len(rows)} L57 pages -> {pairs_path}')
    print(f'Total chars: {sum(r["truth_chars"] for r in rows)}')
    print(f'Draw digest: {draw_digest}')


def main():
    ap = ArgumentParser()
    ap.add_argument('--stage', type=Path, required=True)
    args = ap.parse_args()
    freeze(args.stage)


if __name__ == '__main__':
    main()
