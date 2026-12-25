#!/usr/bin/env python3
"""Stage N298: Syair Singapura Terbakar / Syair Kampung Gelam Terbakar (Leiden Or. 3346, 1847).

Source:
  Abdullah bin Abdul Kadir Munsyi (1796-1854), *Syair Singapura Terbakar* /
  *Syair Kampung Gelam Terbakar* (composed after the great Singapore fire of
  12 February 1847 / 27 Safar 1263 AH, with a companion poem on the Kampung
  Tengah fire), handwritten Jawi manuscript held at Leiden University Libraries,
  Cod. Or. 3346 (H. N. van der Tuuk bequest; http://hdl.handle.net/1887.1/item:2058230,
  CC BY 4.0). Wikimedia Commons PDF:
  `File:Collective_volume_with_texts_in_Malay,_Or._3346.pdf`.

Language:
  Malay in handwritten Jawi (Perso-Arabic) script (ISO 639-3 `zlm`/`msa`,
  BCP-47 `ms-Arab`, coverage slot `id-ms-hw-jawi-ms`). Distinct handwritten
  literary manuscript medium and poetic genre (*syair*) from N54 (1837
  lithographed/calligraphed Jawi book) and E16 (degraded Latin-script newspaper).

Truth:
  Malay Wikisource (`ms.wikisource.org`) ProofreadPage transcriptions pinned to
  exact revision IDs and SHA-256 digests: PDF p. 3 (quality 4, validated by
  Hadithfajri) and PDF pp. 5-13 (quality 3, proofread by PeaceSeekers /
  Hakimi97 / Hadithfajri). PDF p. 4 is skipped as the blank verso of folio 1r.
  Kept conservatively at Tier 2 (`external-human-unreviewed`).

Mechanical transforms:
  - Strip `<noinclude>...</noinclude>` wrappers and `{{rule}}` ornaments.
  - Unwrap `{{rangkap|...}}` stanza blocks and convert `\\\\` column dividers
    between right and left hemistichs to two ASCII spaces (`  `), preserving
    right-to-left horizontal manuscript reading order.
  - Unwrap `{{Center|...}}`, `{{X-larger|...}}`, and `{{Xx-larger|...}}`
    heading/colophon wrappers.
  - Normalize horizontal whitespace, collapse 3+ newlines to 2, NFC-normalize.
  - Assert zero leftover `{`, `}`, `<`, `>`, or `\\\\` markup artifacts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import unicodedata
import urllib.parse
import urllib.request
from typing import Any

STRATUM = "N298"
SOURCE = "leiden-or3346-syair-kampung-gelam-1847"
COMMONS_FILE = "Collective volume with texts in Malay, Or. 3346.pdf"
COMMONS_URL = "https://commons.wikimedia.org/wiki/File:Collective_volume_with_texts_in_Malay,_Or._3346.pdf"
PDF_URL = "https://upload.wikimedia.org/wikipedia/commons/6/6f/Collective_volume_with_texts_in_Malay%2C_Or._3346.pdf"
EXPECTED_PDF_SHA256 = "f0a0a592a8958e7763de5a5cbabd00a087948de4149c91b67e1fb586c5cae9e9"
LEIDEN_HANDLE = "http://hdl.handle.net/1887.1/item:2058230"
USER_AGENT = "ArchiveOCRBench/1.0 (https://github.com/charlesapetersen/Archive-Lab; research)"

# (pdf_page, revid, expected_wikitext_sha256, quality_level)
PAGES: list[tuple[int, int, str, int]] = [
    (3, 22087, "4fbc6f38cba9653de2ae021f20ffb0f9ecb71047205378edd702e5613dd5a641", 4),
    (5, 21897, "5623d1ed3b594498360b14566632f9d1173b392d0819c97863e4057683ff3eda", 3),
    (6, 10848, "c5b437b31e2eb53aa174a297cef483292a2c3ace199f2019b4bc5a2effc1e4f3", 3),
    (7, 22057, "48ac7a5af9221af1375cf11a784960179fa9f4871062eca58f223ad56b61c1a7", 3),
    (8, 22059, "0fcbb8ef60f62802ad4b97bc4c904e9a40ff78728fdcf49479a578ca0751622e", 3),
    (9, 11321, "51257d846f8d41923392eaaa2f35d6c3d00c089001d7a955422aca2a9cda1ab4", 3),
    (10, 22046, "ca1c67b0dfc4b734de6ac2e4c837578c621767d8b3206cac63b1d53cb9fdadff", 3),
    (11, 21900, "7b98d3e9b5d96dc1c5ea02bcbd19923ef844ea99b30cb47775cb13a694a0bef3", 3),
    (12, 22047, "05fe04e17c45b79b87b8df54097f11480410b4a0c0effc701d30a0cd24b93fb4", 3),
    (13, 11332, "a0a040eb480eef4e03d687d0752fb61474a3b2df8db53d2622984b3512811611", 3),
]

RENDER_DPI = 180


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_pdf(dest: pathlib.Path) -> None:
    if dest.exists() and sha256_file(dest) == EXPECTED_PDF_SHA256:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(PDF_URL, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = resp.read()
    digest = sha256_bytes(data)
    if digest != EXPECTED_PDF_SHA256:
        raise ValueError(f"PDF SHA-256 mismatch: {digest} != {EXPECTED_PDF_SHA256}")
    dest.write_bytes(data)


def fetch_wikitext(dest: pathlib.Path, revid: int, expected_sha256: str) -> str:
    if dest.exists():
        raw = dest.read_bytes()
        if sha256_bytes(raw) == expected_sha256:
            return raw.decode("utf-8")
    dest.parent.mkdir(parents=True, exist_ok=True)
    params = urllib.parse.urlencode(
        {
            "action": "query",
            "revids": revid,
            "prop": "revisions",
            "rvprop": "content",
            "rvslots": "main",
            "format": "json",
        }
    )
    url = f"https://ms.wikisource.org/w/api.php?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    pages = payload["query"]["pages"]
    pg = next(iter(pages.values()))
    txt = pg["revisions"][0]["slots"]["main"]["*"]
    raw = txt.encode("utf-8")
    digest = sha256_bytes(raw)
    if digest != expected_sha256:
        raise ValueError(f"revid {revid} SHA-256 mismatch: {digest} != {expected_sha256}")
    dest.write_bytes(raw)
    return txt


def _unwrap_template(text: str, name_pat: str) -> str:
    """Recursively unwrap simple single-argument {{Name|...}} templates."""
    pat = re.compile(r"\{\{\s*(?:" + name_pat + r")\s*\|([^{}]*)\}\}", flags=re.I | re.S)
    while True:
        new_text, n = pat.subn(lambda m: m.group(1), text)
        if n == 0:
            return new_text
        text = new_text


def clean_wikitext(wikitext: str) -> str:
    t = wikitext
    t = re.sub(r"<noinclude>.*?</noinclude>", "", t, flags=re.S)
    t = re.sub(r"<pagequality[^>]*/>", "", t)
    t = re.sub(r"\{\{\s*rule\s*\}\}", "", t, flags=re.I)
    # Unwrap nested heading/colophon/stanza templates from inside out.
    for _ in range(5):
        prev = t
        t = _unwrap_template(t, r"X-larger|Xx-larger|Center|rangkap")
        if t == prev:
            break
    # Replace syair column divider `\\` with two spaces, normalizing each side.
    out_lines: list[str] = []
    for raw_line in t.splitlines():
        line = raw_line.replace("\u00a0", " ")
        if "\\\\" in line:
            parts = [re.sub(r"[ \t]+", " ", part).strip() for part in line.split("\\\\")]
            line = "  ".join(p for p in parts if p)
        else:
            line = re.sub(r"[ \t]+", " ", line).strip()
        out_lines.append(line)

    cleaned = "\n".join(out_lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    cleaned = unicodedata.normalize("NFC", cleaned)

    for bad in ("{", "}", "<", ">", "\\"):
        if bad in cleaned:
            raise AssertionError(f"Leftover markup artifact {bad!r} in cleaned text: {cleaned[:200]}")
    if not cleaned:
        raise AssertionError("Cleaned page text is empty")
    return cleaned


def render_page_png(pdf_path: pathlib.Path, pdf_page: int, out_png: pathlib.Path) -> None:
    stem = str(out_png.with_suffix(""))
    subprocess.run(
        [
            "pdftoppm",
            "-png",
            "-r",
            str(RENDER_DPI),
            "-singlefile",
            "-f",
            str(pdf_page),
            "-l",
            str(pdf_page),
            str(pdf_path),
            stem,
        ],
        check=True,
    )


def png_dimensions(path: pathlib.Path) -> tuple[int, int]:
    out = subprocess.check_output(
        ["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(path)], text=True
    )
    w = int(re.search(r"pixelWidth:\s*(\d+)", out).group(1))
    h = int(re.search(r"pixelHeight:\s*(\d+)", out).group(1))
    return w, h


def stage(work_dir: pathlib.Path, out_dir: pathlib.Path) -> dict[str, Any]:
    src_dir = work_dir / "source"
    wt_dir = src_dir / "wikitext"
    pdf_path = src_dir / "or3346.pdf"
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    fetch_pdf(pdf_path)
    pdf_sha = sha256_file(pdf_path)
    assert pdf_sha == EXPECTED_PDF_SHA256

    collection = (
        "Abdullah bin Abdul Kadir Munsyi, Syair Singapura Terbakar / Syair Kampung "
        "Gelam Terbakar (Leiden University Libraries Cod. Or. 3346, H. N. van der "
        "Tuuk bequest, 1847; http://hdl.handle.net/1887.1/item:2058230)"
    )
    convention = (
        "Malay Wikisource (ms.wikisource.org) ProofreadPage wikitext pinned by "
        "revision ID and SHA-256 (PDF p. 3 quality 4; PDF pp. 5-13 quality 3). "
        "Mechanical stripping only: noinclude/pagequality tags and rule ornaments "
        "removed; rangkap, Center, X-larger, and Xx-larger templates unwrapped; "
        "column divider \\\\ between right and left syair hemistichs replaced by "
        "two ASCII spaces (right-to-left horizontal reading order); NFC-normalized."
    )
    licence = (
        "Leiden University Libraries Cod. Or. 3346 digital scan under CC BY 4.0 "
        "(http://hdl.handle.net/1887.1/item:2058230); Malay Wikisource contributor "
        "transcription under CC BY-SA 4.0."
    )
    contamination = (
        "Public Leiden University Libraries / Wikimedia Commons manuscript scan "
        "and Malay Wikisource ProofreadPage transcription. See N298-churro-audit.json."
    )

    records: list[dict[str, Any]] = []
    for pdf_page, revid, expected_wt_sha, qlevel in PAGES:
        page_id = f"p{pdf_page:03d}"
        png_path = pages_dir / f"{page_id}.png"
        txt_path = pages_dir / f"{page_id}.txt"
        wt_path = wt_dir / f"{page_id}.wiki"

        render_page_png(pdf_path, pdf_page, png_path)
        w, h = png_dimensions(png_path)

        raw_wt = fetch_wikitext(wt_path, revid, expected_wt_sha)
        txt = clean_wikitext(raw_wt)
        txt_bytes = txt.encode("utf-8")
        txt_path.write_bytes(txt_bytes)

        rec = {
            "collection": collection,
            "contamination": contamination,
            "convention": convention,
            "edition_url": LEIDEN_HANDLE,
            "era": "1847",
            "gt_origin": "external-human-unreviewed",
            "height": h,
            "image_sha256": sha256_file(png_path),
            "image_url": f"{COMMONS_URL}#page={pdf_page}",
            "item_url": f"{COMMONS_URL}#page={pdf_page}",
            "kind": "19th-century handwritten Malay Jawi syair literary manuscript",
            "language": "Malay",
            "licence": licence,
            "licence_permits_images": True,
            "page_id": page_id,
            "printed_page": pdf_page,
            "publish_image": False,
            "reference_quality": qlevel,
            "reference_revision": revid,
            "reference_url": f"https://ms.wikisource.org/wiki/Special:PermanentLink/{revid}",
            "reference_wikitext_sha256": expected_wt_sha,
            "script": "Arab",
            "source": SOURCE,
            "source_page": pdf_page,
            "source_pdf_sha256": pdf_sha,
            "stratum": STRATUM,
            "truth_chars": len(txt),
            "truth_lines": len(txt.splitlines()),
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
    ap.add_argument(
        "--work-dir",
        type=pathlib.Path,
        default=pathlib.Path.home()
        / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-3-or3346",
    )
    ap.add_argument("--out-dir", type=pathlib.Path, required=True)
    args = ap.parse_args()
    summary = stage(args.work_dir, args.out_dir)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
