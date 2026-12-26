#!/usr/bin/env python3
"""Deterministic builder for N416: James Colnett, Voyage to the South Seas (1798) microfiche.

Freezes 12 visually inspected degraded CIHM microfiche pages (1798 London quarto)
from:
  James Colnett, "A Voyage to the South Atlantic and round Cape Horn into the
  Pacific Ocean, for the purpose of extending the spermaceti whale fisheries,
  and other objects of commerce" (London: W. Bennett, 1798; CIHM 33242 microfiche;
  Public Domain Wikimedia Commons DjVu, 9,379,869 B,
  SHA-1 66ece20cd225cf8e40663183e4e75e6a018678fb,
  SHA-256 6764181f286575de2a840c1cd9af55752f965b894ddfcd329210965ef799bee7).

Paired with pinned English Wikisource ProofreadPage transcriptions (CC BY-SA 4.0)
preserving literal diplomatic long-s (ſ) via {{ls}} -> ſ. Acquires ArchiveOCR-Index
Cat 2 / tier4:degraded-microfilm material: thick black outer microfiche borders,
adjacent page edge bleed, spine shadow, dust specks, broken 18c serifs, and severe
local microfiche dropout/washout (notably DjVu p. 76 / book p. 46).

Stages pages/ and source-pairs.jsonl under:
  ~/Library/Caches/ArchiveSuiteRehearsal/staging/en-colnett-1798-microfiche/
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

STRATUM = "N416"
SOURCE = "en-colnett-1798-microfiche"
USER_AGENT = "ArchiveSuite-Bench/1.0 (https://github.com/charlesapetersen/Archive-Lab; archival research)"

COMMONS_FILE = "Colnett - Voyage to the South Pacific (IA cihm 33242).djvu"
COMMONS_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/e/ec/"
    "Colnett_-_Voyage_to_the_South_Pacific_%28IA_cihm_33242%29.djvu"
)
INDEX_URL = (
    "https://en.wikisource.org/wiki/"
    "Index:Colnett_-_Voyage_to_the_South_Pacific_(IA_cihm_33242).djvu"
)
IA_URL = "https://archive.org/details/cihm_33242"

EXPECTED_DJVU_BYTES = 9_379_869
EXPECTED_DJVU_SHA1 = "66ece20cd225cf8e40663183e4e75e6a018678fb"
EXPECTED_DJVU_SHA256 = "6764181f286575de2a840c1cd9af55752f965b894ddfcd329210965ef799bee7"

# 12 visually inspected, unclipped, single-column secular prose pages (book pp. = djvu - 30)
# pinned to exact English Wikisource revision IDs.
PAGES: list[tuple[int, int, int]] = [
    # (djvu_page, book_page, ws_revid)
    (36, 6, 14002891),
    (40, 10, 15771997),
    (68, 38, 14023639),
    (76, 46, 14023545),
    (80, 50, 14023793),
    (84, 54, 14023831),
    (106, 76, 14037628),
    (114, 84, 14040303),
    (120, 90, 14040732),
    (136, 106, 14048611),
    (144, 114, 14050539),
    (160, 130, 14092873),
]

# Pixel-verified micro-fixes against the 1800px rendered microfiche scans.
PIXEL_FIXES: dict[int, list[tuple[str, str]]] = {
    36: [("to inquire into", "to enquire into")],
    40: [("to fulfill the", "to fulfil the")],
    68: [
        (
            "Route of the Rattler from the Isles Saint Felix and Saint Ambrose, to the coast of Peru.",
            "ROUTE OF THE RATTLER FROM THE ISLES SAINT FELIX AND SAINT AMBROSE, TO THE COAST OF PERU.",
        ),
    ],
    76: [("cream-colored blubber", "cream-coloured blubber")],
    80: [
        ("South Weſt point. Weſt 33° South", "South Weſt point, Weſt 33° South"),
        ("increaſing or decreaſing as we", "increaſing or decreaſing, as we"),
    ],
    84: [
        ("There is no tree in this iſland", "There is no tree, in this iſland"),
        ("three feet in girth,", "three feet in the girth,"),
        ("unleſs it be that from which", "unleſs it be that, from which"),
        ("This great rock, bearing", "The great rock, bearing"),
    ],
    114: [
        ("Sir Francis Drake got a buſhel", "Sir Francis Drake, got a buſhel"),
        ("any harbor on the Spaniſh coaſt.", "any harbour on the Spaniſh coaſt."),
    ],
    120: [
        ("and Rocks Partida,", "and Rocka Partida,"),
        ("Northward of Socoro,", "Northward of Socoro."),
        ("too unfavorable for me", "too unfavourable for me"),
    ],
    136: [("got weſt up with the North end;", "got well up with the North end;")],
    144: [("two o'clock, in the morning,", "two o'clock in the morning,")],
}

DEFAULT_RAW_DIR = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-acq4-colnett/raw"
DEFAULT_STAGE_DIR = (
    pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/staging/en-colnett-1798-microfiche"
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha1_bytes(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()


def _strip_template_balanced(text: str, name_pattern: str) -> str:
    """Remove {{name...}} templates handling nested braces."""
    pat = re.compile(r"\{\{\s*(?:" + name_pattern + r")\b", re.IGNORECASE)
    while True:
        m = pat.search(text)
        if not m:
            return text
        start = m.start()
        depth = 0
        end = start
        while end < len(text):
            if text[end : end + 2] == "{{":
                depth += 1
                end += 2
            elif text[end : end + 2] == "}}":
                depth -= 1
                end += 2
                if depth == 0:
                    break
            else:
                end += 1
        text = text[:start] + text[end:]


def extract_body_text(djvu_page: int, wikitext: str) -> str:
    """Convert pinned Wikisource ProofreadPage wikitext to diplomatic NFC plain text."""
    # Drop <noinclude>...</noinclude> header/footer metadata
    body = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.DOTALL)
    # Drop HTML comments (e.g. <!--1793.-->)
    body = re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL)
    # Strip margin notes, layout helpers, rules, and nop markers
    body = _strip_template_balanced(
        body,
        r"MarginNote|Left margin/e|Left margin|Right margin|Nop|Rule|running header",
    )
    # Expand diplomatic long-s
    body = re.sub(r"\{\{\s*ls\s*\}\}", "\u017f", body, flags=re.IGNORECASE)
    # Unwrap simple formatting templates
    body = re.sub(r"\{\{\s*Nowrap\s*\|\s*([^{}]+?)\s*\}\}", r"\1", body, flags=re.IGNORECASE)
    body = re.sub(
        r"\{\{\s*Pseudoheading/(?:main|subheading)\s*\|\s*([^{}]+?)\s*\}\}",
        r"\1",
        body,
        flags=re.IGNORECASE,
    )
    body = re.sub(r"\{\{\s*Largeinitial\s*\|\s*([^{}]+?)\s*\}\}", r"\1", body, flags=re.IGNORECASE)
    body = re.sub(
        r"\{\{\s*uc\s*\|\s*([^{}]+?)\s*\}\}",
        lambda m: m.group(1).upper(),
        body,
        flags=re.IGNORECASE,
    )
    # Normalize any leftover wikilinks [[target|label]] or [[label]]
    body = re.sub(r"\[\[[^|\]]+\|([^\]]+)\]\]", r"\1", body)
    body = re.sub(r"\[\[([^\]]+)\]\]", r"\1", body)
    # Ensure no unresolved templates remain
    if "{{" in body or "}}" in body:
        raise ValueError(f"Unresolved template on DjVu p.{djvu_page}: {body[:200]!r}")
    # Collapse intra-paragraph whitespace, preserve paragraph breaks
    paras = []
    for chunk in re.split(r"\n\s*\n+", body.strip()):
        cleaned = re.sub(r"[ \t\r\n]+", " ", chunk).strip()
        if cleaned:
            paras.append(cleaned)
    text = "\n\n".join(paras)
    # Apply pixel-verified micro-fixes
    for old, new in PIXEL_FIXES.get(djvu_page, []):
        if old not in text:
            raise ValueError(f"Pixel-fix target not found on p.{djvu_page}: {old!r}")
        text = text.replace(old, new, 1)
    return unicodedata.normalize("NFC", text)


def load_or_fetch_wikitext(raw_dir: pathlib.Path, djvu_page: int, revid: int) -> dict:
    ws_path = raw_dir / "wikisource" / f"p{djvu_page:03d}.json"
    if ws_path.exists():
        obj = json.loads(ws_path.read_text(encoding="utf-8"))
        if obj.get("revid") == revid:
            return obj
    ws_path.parent.mkdir(parents=True, exist_ok=True)
    params = urllib.parse.urlencode(
        {
            "action": "query",
            "prop": "revisions",
            "rvprop": "content|ids|timestamp",
            "rvslots": "main",
            "revids": str(revid),
            "format": "json",
        }
    )
    req = urllib.request.Request(
        f"https://en.wikisource.org/w/api.php?{params}",
        headers={"User-Agent": USER_AGENT},
    )
    with urllib.request.urlopen(req, timeout=25) as r:
        data = json.loads(r.read().decode("utf-8"))
    pg = next(iter(data["query"]["pages"].values()))
    rev = pg["revisions"][0]
    obj = {
        "page": djvu_page,
        "title": pg["title"],
        "revid": rev["revid"],
        "timestamp": rev["timestamp"],
        "wikitext": rev["slots"]["main"]["*"],
    }
    ws_path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    return obj


def ensure_djvu(raw_dir: pathlib.Path) -> pathlib.Path:
    djvu = raw_dir / "colnett_cihm_33242.djvu"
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


def build(raw_dir: pathlib.Path, stage_dir: pathlib.Path) -> None:
    djvu = ensure_djvu(raw_dir)
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    total_chars = 0
    total_ls = 0

    for djvu_page, book_page, revid in PAGES:
        page_id = f"colnett1798-p{djvu_page:03d}"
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
        total_ls += truth.count("\u017f")

        row = {
            "stratum": STRATUM,
            "page_id": page_id,
            "source": SOURCE,
            "source_page": f"djvu:{djvu_page} (book p. {book_page})",
            "language": "English",
            "script": "Latn",
            "doc_type": "print",
            "acquisition_medium": "microfiche",
            "era": "1798 (voyage 1793–1794)",
            "collection": "James Colnett, A Voyage to the South Atlantic and round Cape Horn into the Pacific Ocean (London: W. Bennett, 1798; CIHM 33242 microfiche)",
            "kind": "Degraded 18th-century microfiche print (long-s, maritime voyage narrative)",
            "convention": (
                "Main body prose only; running headers, printed page numbers, marginal year/date notes, "
                "and bottom catchwords excluded. Literal diplomatic long-s (ſ) preserved from Wikisource "
                "{{ls}} markup; original 18th-century spelling, punctuation, degree (°) and prime (′) marks "
                "retained; NFC normalized. Pixel-verified micro-fixes applied for q3 proofread typos."
            ),
            "contamination": (
                "Not a CHURRO-DS upstream corpus. Verified via pinned CHURRO-DS cbeaba69 audit "
                "(N416-churro-audit.json). Public-domain CIHM 33242 microfiche scan with pinned English "
                "Wikisource revisions. Images kept outside git (publish_image=false conservatively)."
            ),
            "licence": (
                "Scan: Public Domain (1798 print / CIHM 33242 microfiche via Wikimedia Commons). "
                "Transcription: English Wikisource ProofreadPage (CC BY-SA 4.0)."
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
        f"Staged {STRATUM} ({len(rows)}p, {total_chars} chars, {total_ls} long-s) -> {stage_dir}\n"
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
