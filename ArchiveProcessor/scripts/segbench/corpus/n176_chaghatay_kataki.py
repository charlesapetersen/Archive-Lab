#!/usr/bin/env python3
"""Stage Lund Jarring Prov. 328 (Tadhkira of Jalal ud-Din Kataki) from Schluessel (2018), 11 manuscript excerpts."""

import argparse
from hashlib import sha256
import io
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata

from pypdf import PdfReader
from pypdf.generic import ByteStringObject, ContentStream, TextStringObject

from extension_manifest import StagedPage, stage_stratum

SOURCE = 'chaghatay-jarring-prov328'
PDF_FILE = 'schluessel-chaghatay.pdf'
PDF_SHA256 = '03d044e5247032d0041eecb3b69043adf8e208e9a681a5a45b79f8b315643aed'

# 11 full manuscript excerpt images from Chapters 14-15 of Eric Schluessel,
# An Introduction to Chaghatay (Maize Books / Michigan Publishing, 2018; DOI 10.3998/mpub.10110094),
# all reproducing Lund University Library MS Jarring Prov. 328 (19th c. Chaghatay Nasta'liq).
# Distinct manuscript from N118 (Jarring Prov. 9) and N120 (Jarring Prov. 24).
# Tuple: (page_id, image_pdf_page, folio_ref, text_slices[(pdf_page, min_y, max_y), ...])
EXCERPTS = (
    ('ch14-p1', 169, '1v:11-2r:3', ((169, 355.0, 440.0),)),
    ('ch14-p2', 172, '2r:5-13', ((172, 180.0, 320.0),)),
    ('ch14-p3', 177, '2r:14-2v:7', ((177, 165.0, 275.0),)),
    ('ch14-p4', 180, '2v:7-12', ((180, 390.0, 470.0),)),
    ('ch15-p1', 183, 'Ch.15 Passage 1', ((184, 520.0, 670.0),)),
    ('ch15-p2', 187, '6r:3-9', ((187, 245.0, 370.0),)),
    ('ch15-p3', 189, 'Ch.15 Passage 3', ((190, 520.0, 670.0),)),
    ('ch15-p4', 192, '6v:7-13', ((192, 338.0, 425.0),)),
    ('ch15-p5', 194, '7r:8-7v:6', ((194, 55.0, 180.0), (195, 600.0, 670.0))),
    ('ch15-p6', 197, '7v:6-10', ((197, 390.0, 470.0),)),
    ('ch15-p7', 198, 'Ch.15 Passage 7', ((198, 318.0, 405.0),)),
)

FIELDS = {
    'stratum': 'N176',
    'source': SOURCE,
    'collection': 'Lund University Library MS Jarring Prov. 328 (Tadhkira of Jalal ud-Din Kataki), '
                  'facsimiles & transcriptions in Eric Schluessel, An Introduction to Chaghatay '
                  '(Maize Books / Michigan Publishing, 2018; DOI 10.3998/mpub.10110094)',
    'language': 'Eastern Turki (Chagatai)',
    'script': 'Arab',
    'era': '1800-1900',
    'kind': '19th-century Central Asian Chaghatay Nasta\'liq manuscript excerpts (11 facsimiles from Jarring Prov. 328)',
    'doc_type': 'handwriting',
    'over_cap': False,
    'work_url': 'https://doi.org/10.3998/mpub.10110094',
    'edition_url': 'https://doi.org/10.3998/mpub.10110094',
    'licence': 'Eric Schluessel, An Introduction to Chaghatay (Maize Books / Michigan Publishing, 2018); '
               'facsimile excerpts from Lund University Library MS Jarring Prov. 328. Private evaluation only.',
    'licence_permits_images': False,
    'gt_origin': 'external-human-verified',
    'convention': 'Extracted deterministically from the born-digital Adobe InDesign PDF content stream '
                  '(YDGFKB+Calibri Identity-H subset) using /ActualText spans, ToUnicode CMaps, and a '
                  'verified 15-entry contextual ligature decoder for unmapped Calibri Arabic glyphs '
                  '(0x18C2-0x18C4, 0x18C6, 0x18CC-0x18CE, 0x18D1, 0x18D3, 0x18DB, 0x18EF-0x18F0, 0x18F4, '
                  '0x190D, 0x1910). Drops ZWNJ/ZWJ, collapses runs of whitespace, preserves line breaks, '
                  'NFC plain text. Zero U+FFFD replacement characters. Manuscript images are the lossless '
                  'embedded grayscale PNGs extracted via pdfimages (3570-3820 px wide, 706-896 ppi).',
    'contamination': 'Published open-access textbook (DOI 10.3998/mpub.10110094); checked against '
                     'CHURRO-DS, OmniDocBench, and baseline/extension manifests. Distinct manuscript '
                     'from N118 (Jarring Prov. 9) and N120 (Jarring Prov. 24).',
}

_STACKED_YA_CIDS = frozenset({
    '18CD', '18CE', '18D1', '18D3', '18DB', '18EF', '18F0', '18F4', '190D', '1910',
})


def _get_cmap(font_obj) -> dict[int, str]:
    tu = font_obj.get('/ToUnicode')
    if not tu:
        return {}
    data = tu.get_object().get_data().decode('latin1', 'replace')
    cmap: dict[int, str] = {}
    for block in re.findall(r'beginbfchar(.*?)endbfchar', data, re.S):
        for src, dst in re.findall(r'<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>', block):
            cmap[int(src, 16)] = bytes.fromhex(dst).decode('utf-16-be', 'replace')
    for block in re.findall(r'beginbfrange(.*?)endbfrange', data, re.S):
        for src1, src2, dst in re.findall(r'<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>', block):
            s1, s2, d0 = int(src1, 16), int(src2, 16), int(dst, 16)
            for k in range(s2 - s1 + 1):
                cmap[s1 + k] = chr(d0 + k)
    return cmap


def _extract_stream_tokens(page, min_y: float, max_y: float) -> list[tuple[float, list]]:
    fonts = {
        str(k): (_get_cmap(v.get_object()), str(v.get_object().get('/BaseFont', '')))
        for k, v in page.get('/Resources', {}).get('/Font', {}).items()
    }
    cs = ContentStream(page.get_contents(), page.pdf)
    cur_font = None
    lx = ly = 0.0
    tm = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    at_stack: list[tuple[str | None, int | None]] = []
    at_counter = 0
    lines: list[list] = []
    cur_line = None

    for ops, op in cs.operations:
        if op == b'Tf':
            cur_font = str(ops[0])
        elif op == b'BT':
            lx = ly = 0.0
            tm = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
        elif op == b'Tm':
            tm = tuple(float(v) for v in ops)
            lx, ly = tm[4], tm[5]
        elif op in (b'Td', b'TD'):
            dx, dy = float(ops[0]), float(ops[1])
            lx += dx * tm[0] + dy * tm[2]
            ly += dx * tm[1] + dy * tm[3]
        elif op == b'BDC':
            at = None
            at_id = None
            if len(ops) >= 2 and hasattr(ops[1], 'get') and ops[1].get('/ActualText') is not None:
                raw = ops[1].get('/ActualText')
                at = (
                    bytes(raw).decode('utf-16-be', 'replace')
                    if isinstance(raw, (ByteStringObject, bytes))
                    else str(raw)
                ).lstrip('\ufeff')
                at_counter += 1
                at_id = at_counter
            at_stack.append((at, at_id))
        elif op == b'EMC':
            if at_stack:
                at_stack.pop()
        elif op in (b'Tj', b'TJ') and cur_font in fonts:
            cmap, bf = fonts[cur_font]
            if 'Calibri' not in bf:
                continue
            if not (min_y <= ly <= max_y):
                continue
            if cur_line is None or abs(ly - cur_line[0]) > 10.0:
                cur_line = [ly, []]
                lines.append(cur_line)
            cur_at, cur_at_id = next(((a, aid) for a, aid in reversed(at_stack) if a is not None), (None, None))
            items = [ops[0]] if op == b'Tj' else [x for x in ops[0] if not isinstance(x, (int, float))]
            for obj in items:
                if isinstance(obj, (ByteStringObject, bytes)):
                    b = bytes(obj)
                elif isinstance(obj, TextStringObject):
                    b = obj.original_bytes
                else:
                    b = b''
                for i in range(0, len(b), 2):
                    cid = (b[i] << 8) | b[i + 1]
                    ch = cmap.get(cid, '\ufffd')
                    cur_line[1].append((f'{cid:04X}', ch, cur_at, cur_at_id))
    return [(ln[0], ln[1]) for ln in lines]


def _decode_line(vis_toks: list) -> str:
    """Decode visual LTR Calibri token stream into logical RTL Arabic string."""
    toks = list(reversed(vis_toks))
    out: list[str] = []
    used_at: set[int] = set()
    i = 0
    n = len(toks)
    while i < n:
        cid, ch, at, at_id = toks[i]
        # 18C2 triples/pairs (ra/zay + preceding tooth)
        if cid == '18C2' and i + 2 < n and toks[i + 1][0] == '1895' and toks[i + 2][0] == '1867':
            out.append('يز')
            if toks[i + 2][3] is not None:
                used_at.add(toks[i + 2][3])
            i += 3
            continue
        if cid == '18C2' and i + 1 < n and toks[i + 1][0] == '1895':
            out.append('ير')
            i += 2
            continue
        if cid == '18C2' and i + 1 < n and toks[i + 1][0] == '1894':
            out.append('بر')
            i += 2
            continue
        # 18C3 / 18C4 / 18C6 (ra ligatures with shin/sin/dad)
        if cid == '18C3' and i + 1 < n and toks[i + 1][0] == '186B':
            out.append('سر' if at == 'سر' else 'شر')
            if at_id is not None:
                used_at.add(at_id)
            i += 2
            continue
        if cid == '18C4' and i + 1 < n and toks[i + 1][0] == '186B':
            out.append('شر')
            i += 2
            continue
        if cid == '18C6' and i + 1 < n and toks[i + 1][0] == '1867':
            out.append('ضر')
            if toks[i + 1][3] is not None:
                used_at.add(toks[i + 1][3])
            i += 2
            continue
        # 18CC triple: ya + nun
        if cid == '18CC' and i + 2 < n and toks[i + 1][0] == '1895' and toks[i + 2][0] == '1867':
            out.append('ين')
            if toks[i + 2][3] is not None:
                used_at.add(toks[i + 2][3])
            i += 3
            continue
        # Stacked ya ligatures
        if cid in _STACKED_YA_CIDS and i + 1 < n:
            ncid, nch, nat, nat_id = toks[i + 1]
            base = nat if (nat is not None and nat != '\ufffd') else nch
            if cid == '18D3':
                if ncid == '186B':
                    out.append('شى')
                elif not base.strip():
                    # Standalone 'سى' ligature followed by word space (e.g. قسى ير on p.192)
                    out.append('سى' + base)
                else:
                    out.append(base + 'سى')
            elif cid == '18F4' and ncid == '186B':
                out.append('شي')
            elif cid == '1910' and ncid == '186B':
                out.append('شى')
            elif cid == '18F0' and ncid == '1868':
                out.append('تي' if (i + 2 < n and toks[i + 2][1] == 'د') else 'تى')
            elif cid == '18DB' and ncid == '1868':
                out.append('قى')
            else:
                out.append(base + 'ى')
            if nat_id is not None:
                used_at.add(nat_id)
            i += 2
            continue
        # Normal glyph
        if at is not None and at != '\ufffd':
            if at_id not in used_at:
                out.append(at)
                used_at.add(at_id)
        else:
            out.append(ch)
        i += 1
    s = ''.join(out)
    s = re.sub(r'[\u200c\u200d]', '', s)
    s = re.sub(r'[ \xa0\u2003]+', ' ', s).strip()
    return unicodedata.normalize('NFC', s)


def extract_excerpt_text(reader: PdfReader, page_id: str, text_slices: tuple) -> str:
    lines: list[str] = []
    for pno, min_y, max_y in text_slices:
        for _y, toks in _extract_stream_tokens(reader.pages[pno - 1], min_y, max_y):
            line = _decode_line(toks)
            if not line:
                continue
            if '\ufffd' in line:
                raise ValueError(f'{page_id} (PDF p.{pno}): residual U+FFFD in line: {line!r}')
            lines.append(line)
    text = '\n'.join(lines)
    if len(text) < 200:
        raise ValueError(f'{page_id}: unexpectedly short transcription ({len(text)} chars)')
    if re.search(r'[A-Za-z]', text):
        raise ValueError(f'{page_id}: unexpected Latin letters leaked into transcription: {text!r}')
    return text


def extract_excerpt_png(pdf_path: Path, pdf_page: int, out_dir: Path) -> bytes:
    prefix = out_dir / f'img-{pdf_page:03d}'
    subprocess.run(
        ['pdfimages', '-png', '-f', str(pdf_page), '-l', str(pdf_page), str(pdf_path), str(prefix)],
        check=True,
    )
    pngs = sorted(out_dir.glob(f'img-{pdf_page:03d}-*.png'))
    if len(pngs) != 1:
        raise ValueError(f'PDF p.{pdf_page}: expected exactly 1 embedded image, found {len(pngs)}')
    return pngs[0].read_bytes()


def draw(intake: Path):
    pdf_bytes = (intake / PDF_FILE).read_bytes()
    actual_sha = sha256(pdf_bytes).hexdigest()
    if actual_sha != PDF_SHA256:
        raise ValueError(f'PDF SHA-256 mismatch: {actual_sha} != {PDF_SHA256}')
    reader = PdfReader(io.BytesIO(pdf_bytes))

    with tempfile.TemporaryDirectory(prefix='n176-extract-') as tmp:
        out_dir = Path(tmp)
        pdf_snapshot = out_dir / PDF_FILE
        pdf_snapshot.write_bytes(pdf_bytes)
        for page_id, img_pdf_page, folio_ref, text_slices in EXCERPTS:
            text = extract_excerpt_text(reader, page_id, text_slices)
            img_bytes = extract_excerpt_png(pdf_snapshot, img_pdf_page, out_dir)
            text_pages = ','.join(str(s[0]) for s in text_slices)
            yield StagedPage(
                page_id,
                img_bytes,
                text,
                fields={
                    'source_page': folio_ref,
                    'pdf_page': str(img_pdf_page),
                    'text_pdf_page': text_pages,
                    'item_url': 'https://doi.org/10.3998/mpub.10110094',
                    'reference_url': 'https://doi.org/10.3998/mpub.10110094',
                    'reference_sha256': actual_sha,
                    'source_pdf_sha256': actual_sha,
                },
                suffix='.png',
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--intake', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--verify', action='store_true', help='verify against the reviewed draw pin')
    args = parser.parse_args()
    if args.out.exists():
        parser.error('--out must be a new directory')
    stage_stratum(
        args.out,
        draw(args.intake),
        fields=FIELDS,
        image_checks={'fmt': 'PNG'},
        verify=args.verify,
    )


if __name__ == '__main__':
    main()
