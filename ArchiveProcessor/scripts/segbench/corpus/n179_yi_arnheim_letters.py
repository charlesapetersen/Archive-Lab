"""Stage N179: 17th-century Western Yiddish cursive letters (1666 & 1678), Arnheim & Turniansky (2020).

Source PDFs (private library cache; in copyright, private evaluation only):
  - transcription-pp83-135.pdf
    SHA-256: 9205217d4b34e5f9ca8d5861f65ba123082b26b2c0709ff6ddd040eb2ec254fa
  - facsimiles-pp136-182.pdf
    SHA-256: dbbc29c8edf5b3f5d4e83b0922c08c14deeba0f642b9f4a5b8a377eaed5261a9

Edition:
  Arthur Arnheim and Chava Turniansky (eds.), *Yiddish Letters: From the
  Seventeenth-Century World of Glikl Hamel*, The Hebrew University Magnes Press, 2020.

Selection:
  11 gap-free, marginalia-free, single-page manuscript letter sides (Letters C, D, E
  from the First Collection [1666], and Letters III, V, VI, IX, X, XII, XV, XVII from
  the Second Collection [1678]). Multi-page letters (A, B, IV, XI), the combined
  two-letter plate (VIIIa-VIIIb), marginalia-bearing Letter VII, and letters with
  illegible dashed lacunae (I, II, XIII, XIV, XVI, XVIII) are excluded.

Extraction & normalization:
  - Manuscript images: lossless embedded PNGs extracted via `pdfimages -png` from
    `facsimiles-pp136-182.pdf` (1 image per letter; Letter XII uses image 0 on p. 35,
    omitting the address image).
  - Ground-truth text: extracted in logical RTL order via `pdftotext` from
    `transcription-pp83-135.pdf`.
  - FontBit Frank Ruhl broken ToUnicode CMap repair: `/PGPUFZ+FbFrankReal` maps
    precomposed Yiddish pe-with-rafe glyphs `<0158>` and `<0159>` to ASCII SUB
    (`0x1A`) and blank glyphs `<0031>`/`<0033>` to `0x04`. Every single one of the
    169 occurrences of `0x1A` (72 unique words) is unambiguously non-final `פֿ`
    (U+05E4 U+05BF); `0x1A` is mapped to `פֿ` and `0x04` to space.
  - Presentation forms normalized: `U+FB4E` -> `פֿ`, `U+FB4C` -> `בֿ`,
    `U+FB4A` -> `תּ`, `U+FB2E` -> `אַ`, `U+FB3B` -> `כּ`, output NFC.
  - Editorial headers (`איגרת X`, `מאת:`, `אל:`, address/date metadata), running
    headers, bottom footnotes, and EBSCO watermarks are excluded.
  - Explicit per-letter inline footnote reference numbers are stripped (verified
    against each page's footnote list; never a blind digit regex).
  - Editorial bracketed interventions `[...]` (completions, corrections, readings)
    are stripped per the edition's note on p. 83; original round parentheses `(...)`
    are preserved.
  - Note for scoring: editors added tentative punctuation and abbreviation marks
    without special marking (p. 83), so evaluation should also inspect
    punctuation-stripped / diacritic-normalized CER.
  - Never visually checked or altered against the facsimile images.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import unicodedata
from pathlib import Path
from PIL import Image

STRATUM = "N179"
SOURCE = "yi-arnheim-turniansky-1666-1678"
DEFAULT_CACHE = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/clickthroughs/yiddish-arnheim-turniansky"

TRANS_PDF = "transcription-pp83-135.pdf"
TRANS_SHA256 = "9205217d4b34e5f9ca8d5861f65ba123082b26b2c0709ff6ddd040eb2ec254fa"
FAC_PDF = "facsimiles-pp136-182.pdf"
FAC_SHA256 = "dbbc29c8edf5b3f5d4e83b0922c08c14deeba0f642b9f4a5b8a377eaed5261a9"

COLLECTION = (
    "Seventeenth-century Western Yiddish cursive letters (1666 & 1678), facsimiles and "
    "diplomatic Hebrew-script transcriptions in Arthur Arnheim and Chava Turniansky (eds.), "
    "Yiddish Letters: From the Seventeenth-Century World of Glikl Hamel "
    "(Jerusalem: The Hebrew University Magnes Press, 2020)"
)
WORK_URL = "https://searchworks.stanford.edu/view/in00000905941"
LICENCE = (
    "Arthur Arnheim and Chava Turniansky (eds.), Yiddish Letters: From the Seventeenth-Century "
    "World of Glikl Hamel (Magnes Press, 2020). In copyright, licensed via Stanford Libraries "
    "EBSCO eBook Collection. Private evaluation only; do not publish images or full text."
)
CONTAMINATION = (
    "In-copyright 2020 library ebook (EBSCO / Stanford); kept strictly in private cache. "
    "Checked against CHURRO-DS, OmniDocBench, and baseline/extension manifests."
)
CONVENTION = (
    "Diplomatic Western Yiddish manuscript body text in logical RTL order (Hebrew script), "
    "extracted from transcription-pp83-135.pdf via pdftotext. Repaired /PGPUFZ+FbFrankReal "
    "broken ToUnicode mappings (0x1A -> U+05E4 U+05BF pe-rafe, verified 169/169 occurrences; "
    "0x04 -> space). Presentation forms normalized (U+FB4E, U+FB4C, U+FB4A, U+FB2E, U+FB3B). "
    "Editorial headers, footnotes, inline footnote reference digits, EBSCO watermarks, and "
    "bracketed editorial interventions [...] removed per edition rules (p. 83); original round "
    "parentheses preserved. Zero U+FFFD or control chars. Editors added tentative punctuation "
    "and abbreviation marks without marking them (p. 83): report punctuation-stripped CER "
    "alongside raw CER."
)

# Each entry defines one clean, gap-free, marginalia-free single-page letter:
#   letter_id: short label
#   era: "1666" or "1678"
#   fac_pdf_page: 1-based page in facsimiles-pp136-182.pdf
#   fac_img_idx: 0-based image index on that page
#   fac_book_page: printed book page of the facsimile
#   trans_segments: list of (1-based pdf_page, start_prefix, end_prefix_exclusive)
#     - start_prefix: first line of the letter body on that PDF page (None = after header/metadata)
#     - end_prefix_exclusive: line prefix that begins footnotes (or None = until EBSCO watermark)
#   fn_nums: explicit inline footnote anchor numbers to strip inside this letter's body
LETTERS: list[dict] = [
    {
        "id": "letter-c",
        "label": "Letter C (1666)",
        "era": "1666",
        "fac_pdf_page": 7,
        "fac_img_idx": 0,
        "fac_book_page": "142",
        "trans_segments": [
            (7, "למי האיש אשר אני חפיץ", "ראו לעיל"),
        ],
        "trans_book_pages": "89",
        "fn_nums": ["10", "11"],
    },
    {
        "id": "letter-d",
        "label": "Letter D (1666)",
        "era": "1666",
        "fac_pdf_page": 8,
        "fac_img_idx": 0,
        "fac_book_page": "143",
        "trans_segments": [
            (8, "בין המצרים יצלך", "12"),
            (9, "צו רעכט קומין", None),
        ],
        "trans_book_pages": "90-91",
        "fn_nums": ["14", "15", "16", "17"],
    },
    {
        "id": "letter-e",
        "label": "Letter E (1666)",
        "era": "1666",
        "fac_pdf_page": 10,
        "fac_img_idx": 0,
        "fac_book_page": "145",
        "trans_segments": [
            (10, "אזו גיקומן דש מיר זיין", None),
            (11, "ווערין איין גרושה מתנה", None),
        ],
        "trans_book_pages": "92-93",
        "fn_nums": [],
    },
    {
        "id": "letter-iii",
        "label": "Letter III (1678)",
        "era": "1678",
        "fac_pdf_page": 17,
        "fac_img_idx": 0,
        "fac_book_page": "152",
        "trans_segments": [
            (16, "של״ש לאהו׳", "29ראו לעיל"),
        ],
        "trans_book_pages": "98",
        "fn_nums": ["30", "31"],
    },
    {
        "id": "letter-v",
        "label": "Letter V (1678)",
        "era": "1678",
        "fac_pdf_page": 23,
        "fac_img_idx": 0,
        "fac_book_page": "158",
        "trans_segments": [
            (19, "דיין בריב מקבל", "35ראו לעיל"),
        ],
        "trans_book_pages": "101",
        "fn_nums": [],
    },
    {
        "id": "letter-vi",
        "label": "Letter VI (1678)",
        "era": "1678",
        "fac_pdf_page": 24,
        "fac_img_idx": 0,
        "fac_book_page": "159",
        "trans_segments": [
            (20, "אזו קן איך ניט אונטר לאזן", "36ראה לעיל"),
        ],
        "trans_book_pages": "102",
        "fn_nums": [],
    },
    {
        "id": "letter-ix",
        "label": "Letter IX (1678)",
        "era": "1678",
        "fac_pdf_page": 29,
        "fac_img_idx": 0,
        "fac_book_page": "164",
        "trans_segments": [
            (26, "עמ״י", None),
            (27, "לילה קריאת שמע", "48אשה"),
        ],
        "trans_book_pages": "108-109",
        "fn_nums": ["46", "47", "48"],
    },
    {
        "id": "letter-x",
        "label": "Letter X (1678)",
        "era": "1678",
        "fac_pdf_page": 31,
        "fac_img_idx": 0,
        "fac_book_page": "166",
        "trans_segments": [
            (28, "הערץ ליב קינד", "49ראו לעיל"),
        ],
        "trans_book_pages": "110",
        "fn_nums": [],
    },
    {
        "id": "letter-xii",
        "label": "Letter XII (1678)",
        "era": "1678",
        "fac_pdf_page": 35,
        "fac_img_idx": 0,
        "fac_book_page": "170",
        "trans_segments": [
            (31, "הערץ ליב קינט", "53ראו לעיל"),
        ],
        "trans_book_pages": "113",
        "fn_nums": [],
    },
    {
        "id": "letter-xv",
        "label": "Letter XV (1678)",
        "era": "1678",
        "fac_pdf_page": 40,
        "fac_img_idx": 0,
        "fac_book_page": "175",
        "trans_segments": [
            (36, "צו הנט מיין ליבה מעם", "60ראו לעיל"),
        ],
        "trans_book_pages": "118",
        "fn_nums": [],
    },
    {
        "id": "letter-xvii",
        "label": "Letter XVII (1678)",
        "era": "1678",
        "fac_pdf_page": 44,
        "fac_img_idx": 0,
        "fac_book_page": "179",
        "trans_segments": [
            (38, "אליך החיים והשלום", "64ראו לעיל"),
            (39, "פעשר גישיקט", None),
        ],
        "trans_book_pages": "120-121",
        "fn_nums": ["65"],
    },
]

PRESENTATION_MAP = {
    "\ufb4e": "פֿ",  # pe with rafe
    "\ufb4c": "בֿ",  # bet with rafe
    "\ufb4a": "תּ",  # tav with dagesh
    "\ufb2e": "אַ",  # alef with patah
    "\ufb3b": "כּ",  # kaf with dagesh
}

# Verified intra-word spaces inserted by pdftotext after Hebrew combining niqqud
# marks in the pinned transcription PDF (checked individually so genuine word
# boundaries after niqqud marks are never merged).
NIQQUD_SPACE_FIXES = (
    ("זֶ ע ", "זֶע "),
    ("לֵ יגן ", "לֵיגן "),
    ("שטֵ ין", "שטֵין"),
    ("מֵ ילך", "מֵילך"),
    ("מֵ לך", "מֵלך"),
    ("מאַ ין", "מאַין"),
    ("נֵ יטיג", "נֵיטיג"),
    ("גילֵ יגט", "גילֵיגט"),
    ("מֵ ער", "מֵער"),
    ("נעֶ רשין", "נעֶרשין"),
    ("פָ אסן", "פָאסן"),
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def normalize_chars(s: str) -> str:
    # Strip bidi directional formatting controls emitted by pdftotext
    s = re.sub(r"[\u202a-\u202e\u2066-\u2069\u200e\u200f]", "", s)
    # Repair FontBit Frank Ruhl broken ToUnicode entries
    s = s.replace("\x1a", "פֿ").replace("\x04", " ")
    for src, dst in PRESENTATION_MAP.items():
        s = s.replace(src, dst)
    return unicodedata.normalize("NFC", s)


def extract_segment(
    page_text: str,
    start_prefix: str,
    end_prefix: str | None,
    *,
    letter_id: str,
    pdf_page: int,
) -> str:
    lines = [normalize_chars(l).strip() for l in page_text.splitlines()]
    start_idx = None
    for i, l in enumerate(lines):
        if l.startswith(start_prefix):
            start_idx = i
            break
    if start_idx is None:
        raise ValueError(f"{letter_id} pdf p.{pdf_page}: start prefix not found: {start_prefix!r}")
    out = []
    found_end = end_prefix is None
    for l in lines[start_idx:]:
        if not l:
            continue
        if end_prefix is not None and l.startswith(end_prefix):
            found_end = True
            break
        if "EBSCOhost" in l or "ebsco.com" in l or "Magnes Press" in l:
            break
        # Stop at obvious footnote starter lines just in case
        if re.match(r"^\d+\s*(ראו לעיל|ראה לעיל|ראו שם)", l):
            break
        out.append(l)
    if not found_end:
        raise ValueError(f"{letter_id} pdf p.{pdf_page}: end prefix not found: {end_prefix!r}")
    return "\n".join(out)


def clean_body(raw_body: str, fn_nums: list[str]) -> str:
    text = raw_body
    # Remove explicit inline footnote reference digits for this letter only
    for num in fn_nums:
        # Match standalone superscript digits (may touch Hebrew punctuation or word)
        text = re.sub(rf"(?<![0-9]){re.escape(num)}(?![0-9])", " ", text)
    # Strip editorial bracketed completions/corrections [...]
    text = re.sub(r"\[[^\]]*\]", "", text)
    # Strip marginal braces {...} (none expected in selected 11 letters)
    if "{" in text or "}" in text:
        raise ValueError(f"Unexpected brace in selected gap-free letter: {text[:120]!r}")
    if "--" in text:
        raise ValueError(f"Unexpected lacuna dash in selected gap-free letter: {text[:120]!r}")
    if "//" in text:
        raise ValueError(f"Unexpected page-turn // in single-page letter: {text[:120]!r}")
    # Repair verified pdftotext intra-word spaces inserted after Hebrew combining niqqud marks
    for bad, good in NIQQUD_SPACE_FIXES:
        text = text.replace(bad, good)
    # Repair pdftotext RTL spacing before/after punctuation per line
    cleaned_lines = []
    for line in text.splitlines():
        line = re.sub(r"[ \t\u00a0]+", " ", line).strip()
        line = re.sub(r" +([.,;:!?])", r"\1", line)
        line = re.sub(r"\.{2,}", ".", line)
        line = re.sub(r"([.,;:!?])(?=[א-ת\u0590-\u05ff])", r"\1 ", line)
        line = re.sub(r"\( +", "(", line)
        line = re.sub(r" +\)", ")", line)
        line = re.sub(r" +", " ", line).strip()
        if line:
            cleaned_lines.append(line)
    result = "\n".join(cleaned_lines)
    # Final safety checks (explicit raises so python -O / PYTHONOPTIMIZE cannot skip them)
    if "\ufffd" in result:
        raise ValueError("U+FFFD found in cleaned output")
    if any(ord(c) < 0x20 and c != "\n" for c in result):
        raise ValueError("Control character found in cleaned output")
    residual_digits = re.findall(r".{0,8}[0-9]+.{0,8}", result)
    if residual_digits:
        raise ValueError(f"Residual digit found: {residual_digits}")
    if "[" in result or "]" in result:
        raise ValueError("Residual bracket found in cleaned output")
    return unicodedata.normalize("NFC", result)


def stage(cache_dir: Path, stage_dir: Path) -> None:
    if stage_dir.exists():
        raise FileExistsError(f"Refusing to overwrite existing --stage-dir: {stage_dir}")
    trans_pdf = cache_dir / TRANS_PDF
    fac_pdf = cache_dir / FAC_PDF
    if not trans_pdf.is_file():
        raise FileNotFoundError(f"Missing {trans_pdf}")
    if not fac_pdf.is_file():
        raise FileNotFoundError(f"Missing {fac_pdf}")
    if sha256_file(trans_pdf) != TRANS_SHA256:
        raise ValueError("transcription PDF SHA-256 mismatch")
    if sha256_file(fac_pdf) != FAC_SHA256:
        raise ValueError("facsimiles PDF SHA-256 mismatch")

    raw_text = subprocess.check_output(["pdftotext", str(trans_pdf), "-"]).decode("utf-8", "replace")
    pdf_pages = raw_text.split("\f")

    stage_dir.parent.mkdir(parents=True, exist_ok=True)
    build_dir = Path(tempfile.mkdtemp(prefix=f".{stage_dir.name}.tmp-", dir=str(stage_dir.parent)))
    try:
        pages_dir = build_dir / "pages"
        tmp_imgs = build_dir / "_tmp_imgs"
        pages_dir.mkdir(parents=True, exist_ok=True)
        tmp_imgs.mkdir(parents=True, exist_ok=True)

        rows = []
        seen_img_shas = set()
        for spec in LETTERS:
            lid = spec["id"]
            # Extract text
            segs = [
                extract_segment(
                    pdf_pages[pno - 1],
                    start_p,
                    end_p,
                    letter_id=lid,
                    pdf_page=pno,
                )
                for pno, start_p, end_p in spec["trans_segments"]
            ]
            truth = clean_body("\n".join(segs), spec["fn_nums"])
            if len(truth) < 200:
                raise ValueError(f"{lid} suspiciously short: {len(truth)}")

            # Extract lossless embedded PNG image
            sub = tmp_imgs / lid
            sub.mkdir(parents=True, exist_ok=True)
            subprocess.check_call(
                ["pdfimages", "-f", str(spec["fac_pdf_page"]), "-l", str(spec["fac_pdf_page"]), "-png", str(fac_pdf), str(sub / "img")]
            )
            imgs = sorted(sub.glob("*.png"))
            if len(imgs) <= spec["fac_img_idx"]:
                raise ValueError(f"{lid}: expected img idx {spec['fac_img_idx']}, found {len(imgs)}")
            src_img = imgs[spec["fac_img_idx"]]
            with Image.open(src_img) as im:
                width, height = im.size

            dst_img = pages_dir / f"{SOURCE}__{lid}.png"
            dst_txt = pages_dir / f"{SOURCE}__{lid}.txt"
            shutil.copy2(src_img, dst_img)
            dst_txt.write_text(truth, encoding="utf-8")

            img_sha = sha256_file(dst_img)
            if img_sha in seen_img_shas:
                raise ValueError(f"Duplicate image SHA for {lid}")
            seen_img_shas.add(img_sha)
            txt_sha = sha256_file(dst_txt)

            rows.append({
                "stratum": STRATUM,
                "source": SOURCE,
                "page_id": lid,
                "image": f"pages/{dst_img.name}",
                "truth": f"pages/{dst_txt.name}",
                "image_sha256": img_sha,
                "truth_sha256": txt_sha,
                "truth_chars": len(truth),
                "width": width,
                "height": height,
                "language": "Yiddish",
                "script": "Hebr",
                "doc_type": "handwriting",
                "era": "1666-1678",
                "kind": "17th-century Western Yiddish cursive correspondence (11 single-page letter sides, Hamburg/Altona/Copenhagen)",
                "collection": COLLECTION,
                "gt_origin": "external-human-verified",
                "licence": LICENCE,
                "licence_permits_images": False,
                "publish_image": False,
                "contamination": CONTAMINATION,
                "convention": CONVENTION,
                "source_page": f"{spec['label']}, facs. p. {spec['fac_book_page']}, trans. pp. {spec['trans_book_pages']}",
                "pdf_page": str(spec["fac_pdf_page"]),
                "text_pdf_page": spec["trans_book_pages"],
                "source_pdf_sha256": FAC_SHA256,
                "reference_sha256": TRANS_SHA256,
                "work_url": WORK_URL,
                "edition_url": WORK_URL,
                "item_url": WORK_URL,
                "reference_url": WORK_URL,
                "over_cap": False,
            })
            print(f"  {lid:12s} | {width:4d}x{height:4d} | {len(truth):4d} chars | {img_sha[:12]}")

        shutil.rmtree(tmp_imgs)
        manifest_path = build_dir / "source-pairs.jsonl"
        manifest_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
        build_dir.rename(stage_dir)
    except Exception:
        shutil.rmtree(build_dir, ignore_errors=True)
        raise
    total_chars = sum(r["truth_chars"] for r in rows)
    print(f"Staged {len(rows)} pages, {total_chars:,} chars -> {stage_dir}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE)
    ap.add_argument("--stage-dir", type=Path, required=True)
    args = ap.parse_args()
    stage(args.cache_dir, args.stage_dir)


if __name__ == "__main__":
    main()
