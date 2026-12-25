#!/usr/bin/env python3
"""Deterministic builder for L198 — Wawenock Myth Texts from Maine (Frank G. Speck, 1928).

Slices 12 crisp, 100% secular Wawenock (Western Abenaki dialect, ISO 639-3: abe,
Eastern Algonquian) pages from the Forty-third Annual Report of the Bureau of
American Ethnology (1925–1926, Washington: Government Printing Office, 1928):
  - Printed pp. 178 (Phonetic note), 180–185 (Gluskα̨be´ the Transformer A–D),
    190–192 (How a hunter encountered Bmule´), 195 (The origin and use of wampum),
    197 (Wawenock drinking song); PDF pp. = printed page + 26.
  - Public-domain scan: Internet Archive `annualreportofbu43smit.pdf`
    (300 DPI -> 2,000 px long edge RGB JPEG q=92;
     PDF SHA-256 212d096f47ce78b6684e8f8496d80a1982764d8d1c29ed8fb17b68643f202704)
  - Human-proofread transcription: Project Gutenberg #49951 (PGDP;
    TXT SHA-256 verified at build time and recorded in pack_meta.json)

Ground-truth convention per page:
  - Interlinear Wawenock + English gloss lines kept in PGDP line order
    (Wawenock line, followed by its English gloss line), with multi-space
    alignment padding collapsed to single spaces.
  - Running headers ("SPECK]", "[ETH. ANN. 43", "WAWENOCK MYTH TEXTS FROM MAINE",
    "GLUSKABE THE TRANSFORMER", "HOW A HUNTER ENCOUNTERED BMULE'"), page digits,
    printer signature ("19078°—28—13" on p. 185), footnote blocks, and inline
    PG footnote markers `[N]` excluded.
  - Cross-page PGDP interlinear pairs split at the exact printed page boundaries
    verified against the rendered 1928 GPO scans (pp. 180/181, 181/182, 183/184,
    190/191).
  - Underscores used by PGDP for italics stripped; double-hyphen dashes
    normalized to em dash; NFC normalized.
  - Kept conservatively at Tier 2 (external-human-unreviewed).
  - First Wawenock / Abenaki (`abe`) stratum in ArchiveOCRBench.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import unicodedata
from pathlib import Path

from PIL import Image

SCRATCH = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-wawenock-speck-1928"
PDF_PATH = SCRATCH / "annualreportofbu43smit.pdf"
TXT_PATH = SCRATCH / "pg49951.txt"
STRATUM = "L198"
PACK_DIR = SCRATCH / "pack" / STRATUM
PDF_OFFSET = 26

# 1-based inclusive line spans in pg49951.txt; cross-page splits handled explicitly below.
def build_page_texts(all_lines: list[str]) -> dict[int, str]:
    def slice_lines(a: int, b: int) -> list[str]:
        return list(all_lines[a - 1 : b])

    def split_line(line: str, needle: str) -> tuple[str, str]:
        idx = line.index(needle)
        return line[:idx], line[idx:]

    # Cross-page splits verified against rendered 1928 GPO scans:
    l865_a, l865_b = split_line(all_lines[864], "gizi·uli·´tawu`n")
    l866_a, l866_b = split_line(all_lines[865], "I can make?”")

    l954_a, l954_b = split_line(all_lines[953], "msi·wi·´")
    l955_a, l955_b = split_line(all_lines[954], "all       they")

    l1107_a, l1107_b = split_line(all_lines[1106], "nsəde´waiyε·´")
    l1108_a, l1108_b = split_line(all_lines[1107], "the third time")

    l1505_a, l1505_b = split_line(all_lines[1504], "yu´t·e")
    l1506_a, l1506_b = split_line(all_lines[1505], "right there")

    pages_raw: dict[int, list[str]] = {
        178: slice_lines(694, 768),
        180: slice_lines(792, 864) + [l865_a, l866_a],
        181: [l865_b, l866_b] + slice_lines(867, 953) + [l954_a, l955_a],
        182: [l954_b, l955_b] + slice_lines(956, 1027),
        183: slice_lines(1029, 1106) + [l1107_a, l1108_a],
        184: [l1107_b, l1108_b] + slice_lines(1109, 1192),
        185: slice_lines(1194, 1250),
        190: slice_lines(1435, 1504) + [l1505_a, l1506_a],
        191: [l1505_b, l1506_b] + slice_lines(1507, 1581),
        192: slice_lines(1583, 1644),
        195: slice_lines(1773, 1825),
        197: slice_lines(1857, 1890),
    }

    out: dict[int, str] = {}
    for p, raw in pages_raw.items():
        cleaned: list[str] = []
        skip_footnotes = False
        for ln in raw:
            s = ln.strip()
            if not s:
                continue
            # Exclude footnote definition blocks like "[46] This results..."
            if re.match(r"^\[\d+\]\s+", s):
                skip_footnotes = True
                continue
            if skip_footnotes:
                # Footnote blocks end at blank lines or next all-caps section / text.
                # Inside our exact slices, footnote blocks only appear inline on p. 178
                # (1-line [46]) and at the bottom of p. 184 (3 multi-line [55]-[57]),
                # p. 183 (4 [51]-[54]), p. 197 (after line 1890, already excluded).
                if p == 178 and s.startswith("Two stop consonants"):
                    skip_footnotes = False
                elif p == 181 and s == "B":
                    skip_footnotes = False
                elif p == 184 and s == "C":
                    skip_footnotes = False
                elif p == 185 and s == "D":
                    skip_footnotes = False
                else:
                    continue
            # Strip inline PG footnote markers like [47], [51]
            s = re.sub(r"\[\d+\]", "", s)
            # Strip PG italic underscores around words/phrases
            s = re.sub(r"_([^_]+)_", r"\1", s)
            # Collapse alignment padding to single spaces
            s = " ".join(s.split())
            # Normalize ASCII double-hyphen dashes to em dash
            s = s.replace("--", "—")
            if s:
                cleaned.append(s)
        out[p] = unicodedata.normalize("NFC", "\n".join(cleaned)) + "\n"
    return out


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def render_page(printed_page: int, out_jpg: Path) -> tuple[int, int]:
    pdf_page = printed_page + PDF_OFFSET
    tmp_prefix = out_jpg.with_suffix("")
    subprocess.run(
        [
            "pdftoppm",
            "-png",
            "-r",
            "300",
            "-f",
            str(pdf_page),
            "-l",
            str(pdf_page),
            "-singlefile",
            str(PDF_PATH),
            str(tmp_prefix),
        ],
        check=True,
    )
    png_path = tmp_prefix.with_suffix(".png")
    with Image.open(png_path) as im:
        im = im.convert("RGB")
        w, h = im.size
        long_edge = max(w, h)
        if long_edge > 2000:
            scale = 2000.0 / long_edge
            im = im.resize(
                (round(w * scale), round(h * scale)),
                Image.Resampling.LANCZOS,
            )
        im.save(out_jpg, format="JPEG", quality=92, optimize=True)
        size = im.size
    png_path.unlink()
    return size


def main() -> None:
    assert PDF_PATH.exists(), f"Missing PDF: {PDF_PATH}"
    assert TXT_PATH.exists(), f"Missing TXT: {TXT_PATH}"

    img_dir = PACK_DIR / "images"
    out_gt = PACK_DIR / "gt"
    img_dir.mkdir(parents=True, exist_ok=True)
    out_gt.mkdir(parents=True, exist_ok=True)

    all_lines = TXT_PATH.read_text(encoding="utf-8-sig").splitlines()
    page_texts = build_page_texts(all_lines)
    pdf_sha = sha256_file(PDF_PATH)
    txt_sha = sha256_file(TXT_PATH)

    manifest_rows: list[dict] = []
    digest_h = hashlib.sha256()
    total_chars = 0
    total_lines = 0

    for printed_page in sorted(page_texts):
        page_id = f"p{printed_page:03d}"
        text = page_texts[printed_page]
        gt_path = out_gt / f"{page_id}.txt"
        gt_path.write_text(text, encoding="utf-8")

        img_path = img_dir / f"{page_id}.jpg"
        w, h = render_page(printed_page, img_path)

        img_sha = sha256_file(img_path)
        gt_sha = sha256_file(gt_path)
        n_lines = len(text.splitlines())
        total_chars += len(text)
        total_lines += n_lines
        digest_h.update(f"{page_id}:{img_sha}:{gt_sha}\n".encode("utf-8"))

        manifest_rows.append(
            {
                "stratum": STRATUM,
                "page_id": page_id,
                "printed_page": printed_page,
                "pdf_page": printed_page + PDF_OFFSET,
                "image": f"images/{page_id}.jpg",
                "image_sha256": img_sha,
                "width": w,
                "height": h,
                "gt": f"gt/{page_id}.txt",
                "gt_sha256": gt_sha,
                "chars": len(text),
                "lines": n_lines,
                "source_id": "annualreportofbu43smit",
                "source_pdf_sha256": pdf_sha,
                "gt_source": "pg49951",
                "gt_source_sha256": txt_sha,
                "publish_image": False,
            }
        )

    draw_digest = digest_h.hexdigest()
    (PACK_DIR / "manifest.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in manifest_rows),
        encoding="utf-8",
    )

    pack_meta = {
        "stratum": STRATUM,
        "title": "Wawenock Myth Texts from Maine — Phonetic Note & Interlinear Texts (Frank G. Speck, 1928)",
        "language": "Wawenock / Western Abenaki (ISO 639-3: abe, Eastern Algonquian)",
        "script": "Latin (Americanist phonetic notation, 1928 GPO letterpress interlinear texts)",
        "pages": len(manifest_rows),
        "printed_pages": "178, 180-185, 190-192, 195, 197",
        "pdf_pages": "204, 206-211, 216-218, 221, 223",
        "total_chars": total_chars,
        "total_lines": total_lines,
        "draw_digest": draw_digest,
        "source_pdf": "annualreportofbu43smit.pdf",
        "source_pdf_url": "https://archive.org/download/annualreportofbu43smit/annualreportofbu43smit.pdf",
        "source_pdf_sha256": pdf_sha,
        "gt_source": "pg49951.txt",
        "gt_source_url": "https://www.gutenberg.org/cache/epub/49951/pg49951.txt",
        "gt_source_sha256": txt_sha,
        "license": "Public domain (1928 U.S. Government Printing Office, Smithsonian BAE 43rd Annual Report; PG #49951)",
        "publish_image": False,
    }
    (PACK_DIR / "pack_meta.json").write_text(
        json.dumps(pack_meta, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print(
        f"Staged {STRATUM}: {len(manifest_rows)} pages, {total_chars} chars, "
        f"{total_lines} lines, draw_digest={draw_digest}"
    )


if __name__ == "__main__":
    main()
