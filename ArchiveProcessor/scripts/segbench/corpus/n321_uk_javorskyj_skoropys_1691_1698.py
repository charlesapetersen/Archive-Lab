#!/usr/bin/env python3
"""Stage N321: 17th-century Ukrainian/Ruthenian skoropys autograph sermons (1691-1698).

Source:
  Giovanna Brogi, Maksym Yaremenko, Tetiana Kuzyk, Marzanna Kuczyńska, Jakub Niedźwiedź (eds.),
  *Stefan Javors'kyj's Sermons: 1691–1698* (Leiden/Boston: Brill, 2025; Studies in Slavic Literature
  and Poetics; ISBN 978-90-04-73756-3; Open Access **CC BY-NC 4.0**;
  DOI: https://doi.org/10.1163/9789004737563; SearchWorks in00001167662).
  Original autograph manuscripts: Russian State Historical Archive (RGIA), f. 834, op. 2,
  d. 1592 a/b/v (*Стефан Яворський*, Kyiv Cave Monastery, 1691-1698).

Selection (12 clean, full-page autograph Ruthenian/Ukrainian skoropys leaves):
  One representative body leaf per sermon from 12 of the 15 sermons in the volume
  (omitting Fig. 5b/f. 853v which has only 4 lines, Figs. 7b/f. 306v and 16b/f. 903v
  which carry long vertical marginal notes, and Figs. 19-20 which illustrate heavily
  deleted/pasted draft sheets):
    1. S1  f. 447  (PDF p. 62,  Fig. 4b)  — Arcus in caelo relucens (1691)
    2. S3  f. 1054 (PDF p. 108, Fig. 6b)  — Novus Iordanes (1693)
    3. S5  f. 140v (PDF p. 142, Fig. 8b)  — Triplex consolatio a Sanctissima Trinitate
    4. S6  f. 147  (PDF p. 162, Fig. 9b)  — Commoda mansio (1694)
    5. S7  f. 464  (PDF p. 184, Fig. 10b) — Смԑртԑлноԑ разорԑніԑ (1694)
    6. S8  f. 859v (PDF p. 210, Fig. 11b) — Гроздъ здрѣлый мԑчнымъ урѣзаніԑмъ ꙍтсѣчԑнный
    7. S9  f. 632v (PDF p. 230, Fig. 12b) — Покровъ
    8. S10 f. 760v (PDF p. 254, Fig. 13b) — Aquilarum ad corpus excubiae
    9. S11 f. 383v (PDF p. 276, Fig. 14b) — Nova metaphora in verbo de tumulo in uterum
   10. S12 f. 1021v (PDF p. 298, Fig. 15b) — Talentum terrae infossum (1695)
   11. S14 f. 1065v (PDF p. 344, Fig. 17b) — Statera (1698)
   12. S15 f. 58v   (PDF p. 364, Fig. 18b) — Pascha explicata

Images:
  Exact unmodified embedded RGB JPEG plates extracted from the publisher Open Access PDF
  (768 px wide, 645–832 px tall). Marked `publish_image: false` because the plates carry
  "Reproduced with permission of RGIA" notices.

Truth:
  Diplomatic original-script Cyrillic transcription by Maksym Yaremenko (2025, Editorial
  Choices pp. 361–363), preserving historical graphemes (`ԑ`, `и̇҇`, `ꙍ`, `ъ`, `ы`, `ѣ`,
  `ѧ`, `ꙗ`, `ѕ`, `ѱ`, `ѯ`, `ө`, `ѵ`, `ѹ`), titlos, payeroks, and occasional Latin/Polish
  words as written in the autograph. Cleaned strictly of typesetter artifacts (running
  headers, bottom footnote blocks, superscript footnote callouts, printed line-break
  hyphens, and pypdf spaces around combining titlos). Kept conservatively at Tier 2
  (`external-human-unreviewed`).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import unicodedata
from typing import Any

from PIL import Image
import pypdf

STRATUM = "N321"
SOURCE = "brill-javorskyj-uk-skoropys-1691-1698"
PDF_DEFAULT = (
    pathlib.Path.home()
    / "Library/Caches/ArchiveSuiteRehearsal/clickthroughs/uk-javorskyj-sermons-2025/9789004737563-71769.pdf"
)
EDITION_URL = "https://doi.org/10.1163/9789004737563"
ITEM_URL = "https://searchworks.stanford.edu/view/in00001167662"
LICENCE = "CC BY-NC 4.0 (Brill Open Access 2025); plates reproduced with permission of RGIA (publish_image=false)"

# (page_id_suffix, sermon_no, folio, img_pdf_page, text_pdf_start, text_pdf_end, era, title_note, prepend_header)
PLATES: list[tuple[str, int, str, int, int, int, str, str, str]] = [
    ("s01_f447",   1,  "447",   62,  63,  65, "1691", "Sermon 1, Arcus in caelo relucens (f. 447, Fig. 4b)", "Успԑніԑ Прстыꙗ Бц̃ы. Ao. 1691. W Pieczarskim."),
    ("s03_f1054",  3,  "1054",  108, 111, 113, "1693", "Sermon 3, Novus Iordanes (f. 1054, Fig. 6b)", ""),
    ("s05_f140v",  5,  "140v",  142, 143, 146, "1690s", "Sermon 5, Triplex consolatio (f. 140v, Fig. 8b)", ""),
    ("s06_f147",   6,  "147",   162, 163, 166, "1694", "Sermon 6, Commoda mansio (f. 147, Fig. 9b)", ""),
    ("s07_f464",   7,  "464",   184, 185, 188, "1694", "Sermon 7, Смԑртԑлноԑ разорԑніԑ (f. 464, Fig. 10b)", "Deus benedic, Maria juva."),
    ("s08_f859v",  8,  "859v",  210, 210, 213, "1690s", "Sermon 8, Гроздъ здрѣлый (f. 859v, Fig. 11b)", ""),
    ("s09_f632v",  9,  "632v",  230, 230, 233, "1690s", "Sermon 9, Покровъ (f. 632v, Fig. 12b)", ""),
    ("s10_f760v",  10, "760v",  254, 254, 257, "1690s", "Sermon 10, Aquilarum ad corpus excubiae (f. 760v, Fig. 13b)", ""),
    ("s11_f383v",  11, "383v",  276, 276, 279, "1690s", "Sermon 11, Nova metaphora (f. 383v, Fig. 14b)", ""),
    ("s12_f1021v", 12, "1021v", 298, 298, 301, "1695", "Sermon 12, Talentum terrae infossum (f. 1021v, Fig. 15b)", ""),
    ("s14_f1065v", 14, "1065v", 344, 344, 347, "1698", "Sermon 14, Statera (f. 1065v, Fig. 17b)", ""),
    ("s15_f58v",   15, "58v",   364, 364, 367, "1690s", "Sermon 15, Pascha explicata (f. 58v, Fig. 18b)", ""),
]

IMG_PDF_PAGES = {p[3] for p in PLATES}

CYR = r"\u0400-\u052F\u1C80-\u1C8F\u2DE0-\u2DFF\uA640-\uA69F"
COMBINING = r"\u0300-\u036F\u0483-\u0489"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_body_only(reader: pypdf.PdfReader, pn: int) -> str:
    """Extract only body text (skipping running headers and bottom footnote blocks)."""
    parts: list[str] = []
    last_y: list[float | None] = [None]

    def visitor(text: str, cm: Any, tm: Any, fd: Any, fs: float) -> None:
        if not text:
            return
        x, y = tm[4], tm[5]
        if fs < 9.5 or y > 610 or y < 60:
            return
        t = text.strip()
        if (x < 48 or x > 380) and re.match(r"^\d{2,4}v?$", t):
            parts.append(f" [[FOL:{t}]] ")
            return
        if last_y[0] is not None and abs(y - last_y[0]) > 4.0:
            if parts and not parts[-1].endswith("\n"):
                parts.append("\n")
        parts.append(text)
        if text.strip():
            last_y[0] = y

    reader.pages[pn - 1].extract_text(visitor_text=visitor)
    return "".join(parts)


def clean_folio_text(raw: str, prepend_header: str = "") -> str:
    """Clean strictly typesetter/PDF artifacts while preserving historical Cyrillic Unicode."""
    s = raw.replace("\r\n", "\n").replace("\r", "\n")

    # Join printed end-of-line hyphenation (avoid joining spaces or dashes)
    s = re.sub(rf"([{CYR}{COMBINING}])-\s*\n\s*([{CYR}{COMBINING}])", r"\1\2", s)

    # Collapse spaces before combining titlos / diacritics inserted by pypdf
    s = re.sub(r"\s+([\u0303\u0483-\u0489\u0307\u0487])", r"\1", s)
    # Collapse spurious space right after titlo before Cyrillic lowercase (e.g. "Бж̃ іꙗ" -> "Бж̃іꙗ")
    s = re.sub(rf"([\u0303\u0483-\u0489])\s+([{CYR}])", r"\1\2", s)

    # Fix pypdf splitting spaces before punctuation
    s = re.sub(r"\s+([,:;.!?])", r"\1", s)

    # Strip Brill superscript footnote callouts glued directly after Cyrillic/combining/punct
    s = re.sub(
        rf"(?<=[{CYR}{COMBINING}:;.,!?&])([a-z](?:,\d+)?|\d{{1,2}})(?=[\s:;.,!?/)\]{CYR}]|$)",
        "",
        s,
    )
    # Strip trailing comma-digit / letter-digit footnote callout like "f3?" or "e" after "Mat th 25."
    s = re.sub(rf"(?<=[{CYR}{COMBINING}])([a-z]\d)(?=[\s:;.,!?])", "", s)
    # Strip trailing superscript callouts after period+space (e.g. "Pieczarskim. d,3" or "juva. 1")
    s = re.sub(r"(\.)\s+[a-z],(?=\s|$)", r"\1", s)
    s = re.sub(r"(juva\.)\s+1(?=\s|$)", r"\1", s)
    s = re.sub(r"(\b\d{2,4}\.)\s+[a-z\d](?=\s|$)", r"\1", s)
    s = re.sub(r"(?<=[\.:!?])([a-z])(?=[А-ЯІЇЄҐꙌꙖ])", " ", s)

    # Remove any leftover [[FOL:...]] tags
    s = re.sub(r"\[\[FOL:[^\]]+\]\]", "", s)

    # Restore spaces dropped by pypdf after sentence-ending punct followed directly by Cyrillic/Latin letter
    s = re.sub(rf"([.!?])([{CYR}A-Za-z])", r"\1 \2", s)

    # Normalize intra-line whitespace and strip blank lines
    lines = []
    for ln in s.splitlines():
        ln = re.sub(r"[ \t]+", " ", ln).strip()
        if ln:
            lines.append(ln)

    if prepend_header and (not lines or not lines[0].startswith(prepend_header[:12])):
        lines.insert(0, prepend_header)

    out = "\n".join(lines) + "\n"
    return unicodedata.normalize("NFC", out)


def stage(pdf_path: pathlib.Path, out_dir: pathlib.Path) -> dict[str, Any]:
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    reader = pypdf.PdfReader(str(pdf_path))

    records: list[dict[str, Any]] = []
    for page_id, sermon_no, folio, img_pn, p0, p1, era, title_note, prepend_hdr in PLATES:
        # 1. Extract unmodified embedded JPEG plate bytes
        img_page = reader.pages[img_pn - 1]
        if len(img_page.images) != 1:
            raise ValueError(f"Expected 1 image on PDF p.{img_pn}, got {len(img_page.images)}")
        img_obj = img_page.images[0]
        img_bytes = img_obj.data
        img_ext = pathlib.Path(img_obj.name).suffix.lower() or ".jpg"
        if img_ext not in (".jpg", ".jpeg", ".png"):
            img_ext = ".jpg"

        img_path = pages_dir / f"{SOURCE}__{page_id}{img_ext}"
        img_path.write_bytes(img_bytes)
        with Image.open(img_path) as im:
            w, h = im.size

        # 2. Extract exact folio transcription between the '//' preceding [[FOL:<folio>]] and next '//'
        buf = "\n".join(
            extract_body_only(reader, pn) for pn in range(p0, p1 + 1) if pn not in IMG_PDF_PAGES
        )
        m0 = re.search(rf"\[\[FOL:{re.escape(folio)}\]\]|(?<!\d){re.escape(folio)}(?!\d)", buf)
        if not m0:
            raise ValueError(f"Could not find start folio marker {folio!r} for {page_id}")
        # Find the preceding '/ /' (start of this folio's first line)
        before = buf[: m0.start()]
        prev_slashes = list(re.finditer(r"/\s*/", before))
        if prev_slashes:
            start_idx = prev_slashes[-1].end()
        else:
            start_idx = m0.end()
        # Find the closing '/ /' after the folio marker
        after = buf[m0.end():]
        m_end = re.search(r"/\s*/", after)
        if not m_end:
            raise ValueError(f"Could not find closing '//' marker for {page_id}")
        raw_chunk = (buf[start_idx : m0.start()] + buf[m0.end() : m0.end() + m_end.start()]).strip()
        txt = clean_folio_text(raw_chunk, prepend_header=prepend_hdr)
        txt_bytes = txt.encode("utf-8")
        txt_path = pages_dir / f"{SOURCE}__{page_id}.txt"
        txt_path.write_bytes(txt_bytes)

        rec = {
            "collection": "Russian State Historical Archive (RGIA), f. 834, op. 2, d. 1592 a/b/v",
            "contamination": "low",
            "convention": "diplomatic-cyrillic-yaremenko-2025",
            "edition_url": EDITION_URL,
            "era": era,
            "folio": folio,
            "gt_origin": "external-human-unreviewed",
            "height": h,
            "image_sha256": sha256_bytes(img_bytes),
            "image_url": EDITION_URL,
            "item_url": ITEM_URL,
            "kind": "late 17th-century Ukrainian/Ruthenian skoropys autograph sermon manuscript",
            "language": "Ukrainian",
            "licence": LICENCE,
            "licence_permits_images": True,
            "page_id": page_id,
            "publish_image": False,
            "reference_title": f"Stefan Javors'kyj's Sermons (1691-1698), {title_note}",
            "reference_url": EDITION_URL,
            "script": "Cyrl",
            "sermon_no": sermon_no,
            "source": SOURCE,
            "source_page": img_pn,
            "stratum": STRATUM,
            "truth_chars": len(txt),
            "truth_lines": len([l for l in txt.splitlines() if l.strip()]),
            "truth_sha256": sha256_bytes(txt_bytes),
            "width": w,
        }
        records.append(rec)

    sp_path = out_dir / "source-pairs.jsonl"
    sp_text = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records)
    sp_path.write_text(sp_text, encoding="utf-8")
    draw_digest = sha256_bytes(
        "".join(f"{r['page_id']}:{r['image_sha256']}:{r['truth_sha256']}\n" for r in records).encode(
            "utf-8"
        )
    )
    return {
        "stratum": STRATUM,
        "source": SOURCE,
        "pages": len(records),
        "total_chars": sum(r["truth_chars"] for r in records),
        "total_lines": sum(r["truth_lines"] for r in records),
        "source_pairs_sha256": sha256_file(sp_path),
        "draw_digest": draw_digest,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", type=pathlib.Path, default=PDF_DEFAULT)
    ap.add_argument("--out-dir", type=pathlib.Path, required=True)
    args = ap.parse_args()
    summary = stage(args.pdf, args.out_dir)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
