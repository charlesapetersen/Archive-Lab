#!/usr/bin/env python3
"""Deterministic builder for N438: Jacob Mair Hirschfelder, A Wife to Her Sister (1878) microfiche.

Freezes 12 visually inspected, unclipped, q=4 validated degraded CIHM 05634
microfiche pages (1878 Toronto pamphlet on marriage law and Mosaic jurisprudence)
from:
  Jacob Mair Hirschfelder, "A Wife to Her Sister: Being a treatise in which the
  question, so long and warmly discussed, whether marriage with a deceased wife's
  sister is prohibited under the Mosaic law, is, in a clear and precise manner,
  placed before the English reader" (Toronto: Rowsell & Hutchison, 1878;
  CIHM 05634 microfiche; Public Domain Wikimedia Commons DjVu, 2,052,896 B,
  SHA-1 4640fe896c730bfe4b33bd22df317b10f35310db,
  SHA-256 ac2e2ad533ed8b8f4bea59a37fae8b1e32d3a294cf509743040f3fb9cc866174).

Paired with pinned English Wikisource ProofreadPage q=4 (validated) revisions
(CC BY-SA 4.0). Acquires ArchiveOCR-Index Cat 2 / tier4:degraded-microfilm
material: thick black outer microfiche frame borders, spine shadow, binding
stitch marks, heavy edge mottling/staining, dust specks, broken 19th-century
serifs, and genuine local microfiche dropout/washout (notably p. 14 / DjVu p. 20
and p. 38 / DjVu p. 44). Eight of the 12 pages also carry inline RTL Hebrew
citations (plus inline polytonic Greek on p. 9 / DjVu p. 15 and Latin on
p. 36 / DjVu p. 42).

Stages pages/ and source-pairs.jsonl under:
  ~/Library/Caches/ArchiveSuiteRehearsal/staging/en-hirschfelder-1878-microfiche/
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

from PIL import Image

STRATUM = "N438"
SOURCE = "en-hirschfelder-1878-microfiche"
USER_AGENT = "ArchiveSuite-Bench/1.0 (https://github.com/charlesapetersen/Archive-Lab; archival research)"

COMMONS_FILE = "Cihm 05634.djvu"
COMMONS_URL = "https://upload.wikimedia.org/wikipedia/commons/3/36/Cihm_05634.djvu"
INDEX_URL = "https://en.wikisource.org/wiki/Index:Cihm_05634.djvu"
IA_URL = "https://archive.org/details/cihm_05634"

EXPECTED_DJVU_BYTES = 2_052_896
EXPECTED_DJVU_SHA1 = "4640fe896c730bfe4b33bd22df317b10f35310db"
EXPECTED_DJVU_SHA256 = "ac2e2ad533ed8b8f4bea59a37fae8b1e32d3a294cf509743040f3fb9cc866174"

DEFAULT_RAW_DIR = (
    pathlib.Path.home()
    / "Library/Caches/ArchiveSuiteRehearsal/staging"
    / SOURCE
    / "raw"
)
DEFAULT_STAGE_DIR = (
    pathlib.Path.home()
    / "Library/Caches/ArchiveSuiteRehearsal/staging"
    / SOURCE
)

# 12 visually inspected, unclipped, q=4 validated single-column prose pages
# (book pp. = djvu - 6). DjVu p. 10 (book p. 4) is excluded because the final
# character on the bottom line ('tells u[s]') is clipped on the microfiche scan.
PAGES: list[tuple[int, int, int]] = [
    # (djvu_page, book_page, ws_revid)
    (11, 5, 6978185),
    (12, 6, 9071234),
    (13, 7, 9071235),
    (15, 9, 9071237),
    (19, 13, 9071247),
    (20, 14, 9071249),
    (25, 19, 9182443),
    (28, 22, 9182445),
    (38, 32, 9182448),
    (40, 34, 7336505),
    (42, 36, 9071255),
    (44, 38, 6978212),
]

# Pixel-verified micro-fixes for minor typos remaining in Wikisource q=4 wikitext.
MICRO_FIXES: dict[int, list[tuple[str, str]]] = {
    12: [
        ("xx. 111-21;", "xx. 11-21;"),
        ("Deut xxvii.", "Deut. xxvii."),
        ("seen, what", "seen what"),
    ],
    13: [
        ("beehay-yeha", "bechay-yeha"),
        ("Berkley Divinity School", "Berkeley Divinity School"),
    ],
    15: [
        ("\u1f05\u03c4\u03b5\u03ba\u03bd\u03bf\u03c2", "\u1f04\u03c4\u03b5\u03ba\u03bd\u03bf\u03c2"),  # ἅτεκνος -> ἄτεκνος
    ],
    28: [
        ("dreamer Cometh.", "dreamer cometh."),
        ("Exodus xvi. 15)", "Exodus xvi. 15,"),
        ("\u05d0\u05d9\u05e9\u05c1 \u05d0\u05dc \u05d0\u05d7\u05d9\u05d5", "\u05d0\u05d9\u05e9 \u05d0\u05dc \u05d0\u05d7\u05d9\u05d5"),  # remove unprinted shin dot
        ("\u05d0\u05e9\u05c1\u05d4 \u05d0\u05dc \u05d0\u05d7\u05ea\u05d4", "\u05d0\u05e9\u05d4 \u05d0\u05dc \u05d0\u05d7\u05ea\u05d4"),  # remove unprinted shin dot
    ],
    42: [
        ("to be her rivals and", "to be her rival, and"),
        ("added, I. As to", "added, 1. As to"),
    ],
}


def sha1_bytes(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def ensure_djvu(raw_dir: pathlib.Path) -> pathlib.Path:
    djvu = raw_dir / "Cihm_05634.djvu"
    if not djvu.exists():
        djvu.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(COMMONS_URL, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=60) as r:
            djvu.write_bytes(r.read())
    blob = djvu.read_bytes()
    if len(blob) != EXPECTED_DJVU_BYTES:
        raise ValueError(f"DjVu size mismatch: {len(blob)} != {EXPECTED_DJVU_BYTES}")
    if sha1_bytes(blob) != EXPECTED_DJVU_SHA1:
        raise ValueError(f"DjVu SHA-1 mismatch: {sha1_bytes(blob)} != {EXPECTED_DJVU_SHA1}")
    if sha256_bytes(blob) != EXPECTED_DJVU_SHA256:
        raise ValueError(f"DjVu SHA-256 mismatch: {sha256_bytes(blob)} != {EXPECTED_DJVU_SHA256}")
    return djvu


def load_or_fetch_wikitext(raw_dir: pathlib.Path, djvu_page: int, revid: int) -> dict:
    cache_path = raw_dir / f"ws_p{djvu_page:03d}.json"
    if cache_path.exists():
        obj = json.loads(cache_path.read_text(encoding="utf-8"))
        if obj.get("revid") != revid:
            raise ValueError(f"p{djvu_page}: cached revid {obj.get('revid')} != pinned {revid}")
        return obj
    url = "https://en.wikisource.org/w/api.php?" + urllib.parse.urlencode(
        {
            "action": "query",
            "prop": "revisions",
            "rvprop": "ids|timestamp|user|content",
            "rvslots": "main",
            "revids": str(revid),
            "format": "json",
        }
    )
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.loads(r.read().decode("utf-8"))
    pages = data.get("query", {}).get("pages", {})
    pinfo = next(iter(pages.values()))
    rev = pinfo["revisions"][0]
    txt = rev.get("slots", {}).get("main", {}).get("*", "")
    obj = {
        "page": djvu_page,
        "title": pinfo["title"],
        "revid": rev["revid"],
        "timestamp": rev["timestamp"],
        "last_user": rev["user"],
        "wikitext": txt,
    }
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    return obj


def _clean_inline_wiki(text: str) -> str:
    # Unwrap {{hebrew|...}} and {{polytonic|...}}
    text = re.sub(r"\{\{\s*(?:hebrew|polytonic)\s*\|\s*([^}]+?)\s*\}\}", r"\1", text, flags=re.I)
    # Unwrap {{SIC|printed|corrected}} -> printed
    text = re.sub(r"\{\{\s*SIC\s*\|\s*([^|}]+?)\s*(?:\|[^}]*)?\}\}", r"\1", text, flags=re.I)
    # Drop remaining layout templates
    text = re.sub(r"\{\{\s*(?:nop|rule|smallrefs|rh\|[^}]*)\s*\}\}", "", text, flags=re.I)
    # Strip wiki italics / bold markup
    text = re.sub(r"'{2,5}", "", text)
    # Collapse horizontal whitespace while keeping paragraph breaks
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def extract_body_text(djvu_page: int, wikitext: str) -> str:
    # Strip <noinclude>...</noinclude> headers/footers (pagequality, running header, smallrefs)
    body = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S | re.I)

    # Extract <ref>...</ref> footnotes in order and replace inline ref tags with '*'
    footnotes: list[str] = []

    def _ref_sub(m: re.Match[str]) -> str:
        note = _clean_inline_wiki(m.group(1))
        if note:
            footnotes.append(f"* {note}")
        return "*"

    body = re.sub(r"<ref[^>]*>(.*?)</ref>", _ref_sub, body, flags=re.S | re.I)

    # Clean inline templates and formatting
    body = _clean_inline_wiki(body)

    # Normalize paragraph breaks
    paras = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", body)]
    paras = [p for p in paras if p]
    if footnotes:
        paras.extend(footnotes)

    out = "\n\n".join(paras)

    # Apply pixel-verified micro-fixes
    for old, new in MICRO_FIXES.get(djvu_page, []):
        if old not in out:
            raise ValueError(f"p{djvu_page}: expected micro-fix target not found: {old!r}")
        out = out.replace(old, new, 1)

    # Fail closed on leftover wiki/HTML artifacts
    for pat, label in [
        (r"\{\{|\}\}", "template braces"),
        (r"\[\[|\]\]", "wikilink"),
        (r"<[^>]+>", "HTML tag"),
    ]:
        if re.search(pat, out):
            raise ValueError(f"p{djvu_page}: leftover {label} in cleaned text")

    return unicodedata.normalize("NFC", out.strip()) + "\n"


def build(raw_dir: pathlib.Path, stage_dir: pathlib.Path) -> None:
    djvu = ensure_djvu(raw_dir)
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    total_chars = 0
    total_he = 0
    total_gr = 0

    for djvu_page, book_page, revid in PAGES:
        page_id = f"hirschfelder1878-p{djvu_page:03d}"
        stem = f"{SOURCE}__{page_id}"
        png_path = pages_dir / f"{stem}.png"
        txt_path = pages_dir / f"{stem}.txt"
        ppm_path = pages_dir / f"{stem}.ppm"

        subprocess.run(
            ["ddjvu", "-format=ppm", f"-page={djvu_page}", "-size=1800x2200", str(djvu), str(ppm_path)],
            check=True,
        )
        with Image.open(ppm_path) as im:
            rgb = im.convert("RGB")
            width, height = rgb.size
            rgb.save(png_path, format="PNG", optimize=False, compress_level=6)
        ppm_path.unlink()

        img_sha = sha256_bytes(png_path.read_bytes())

        ws_obj = load_or_fetch_wikitext(raw_dir, djvu_page, revid)
        truth = extract_body_text(djvu_page, ws_obj["wikitext"])
        txt_path.write_text(truth, encoding="utf-8")
        truth_sha = sha256_bytes(truth.encode("utf-8"))
        ws_raw_sha = sha256_bytes(ws_obj["wikitext"].encode("utf-8"))

        total_chars += len(truth)
        total_he += sum(1 for ch in truth if "\u0590" <= ch <= "\u05ff")
        total_gr += sum(1 for ch in truth if ("\u0370" <= ch <= "\u03ff") or ("\u1f00" <= ch <= "\u1fff"))

        row = {
            "stratum": STRATUM,
            "page_id": page_id,
            "source": SOURCE,
            "source_page": f"djvu:{djvu_page} (book p. {book_page})",
            "language": "English",
            "script": "Latn",
            "secondary_scripts": ["Hebr"] if any("\u0590" <= ch <= "\u05ff" for ch in truth) else [],
            "doc_type": "print",
            "acquisition_medium": "microfiche",
            "era": "1878",
            "collection": (
                "Jacob Mair Hirschfelder, A Wife to Her Sister "
                "(Toronto: Rowsell & Hutchison, 1878; CIHM 05634 microfiche)"
            ),
            "kind": "Degraded 19th-century microfiche print (legal/scholarly treatise with inline Hebrew/Greek/Latin)",
            "convention": (
                "Main body prose plus bottom footnotes (in reading order with '*' marker); running headers, "
                "printed page numbers, footnote rule lines, and bottom signature mark excluded. Inline Hebrew "
                "and polytonic Greek preserved in NFC Unicode; wiki italics/bold stripped. Pixel-verified "
                "micro-fixes applied for minor q=4 proofread typos."
            ),
            "contamination": (
                "Not a CHURRO-DS upstream corpus. Verified via pinned CHURRO-DS cbeaba69 audit "
                "(N438-churro-audit.json). Public-domain CIHM 05634 microfiche scan with pinned English "
                "Wikisource q=4 revisions. Images kept outside git (publish_image=false conservatively)."
            ),
            "licence": (
                "Scan: Public Domain (1878 print / CIHM 05634 microfiche via Wikimedia Commons). "
                "Transcription: English Wikisource ProofreadPage q=4 (CC BY-SA 4.0)."
            ),
            "licence_permits_images": True,
            "publish_image": False,
            "item_url": f"https://en.wikisource.org/wiki/Page:{urllib.parse.quote(COMMONS_FILE)}/{djvu_page}",
            "image_url": COMMONS_URL,
            "reference_url": f"https://en.wikisource.org/wiki/Special:PermanentLink/{revid}",
            "work_url": IA_URL,
            "source_raw_sha256": EXPECTED_DJVU_SHA256,
            "source_raw_sha1": EXPECTED_DJVU_SHA1,
            "reference_sha256": ws_raw_sha,
            "width": width,
            "height": height,
            "image_file": f"pages/{stem}.png",
            "truth_file": f"pages/{stem}.txt",
            "image_sha256": img_sha,
            "truth_chars": len(truth),
            "truth_sha256": truth_sha,
            "gt_origin": "external-human-verified",
        }
        rows.append(row)

    out_jsonl = stage_dir / "source-pairs.jsonl"
    out_jsonl.write_text(
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows),
        encoding="utf-8",
    )
    print(
        f"Staged {STRATUM} ({len(rows)}p, {total_chars} chars, {total_he} he-chars, {total_gr} gr-chars) -> {stage_dir}\n"
        f"  source-pairs.jsonl SHA-256: {sha256_bytes(out_jsonl.read_bytes())}"
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", type=pathlib.Path, default=DEFAULT_RAW_DIR)
    ap.add_argument("--stage-dir", type=pathlib.Path, default=DEFAULT_STAGE_DIR)
    args = ap.parse_args()
    build(args.raw_dir, args.stage_dir)


if __name__ == "__main__":
    main()
