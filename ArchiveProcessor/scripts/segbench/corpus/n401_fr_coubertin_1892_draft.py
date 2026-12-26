#!/usr/bin/env python3
"""Deterministic extractor for N401: Pierre de Coubertin 1892 Sorbonne lecture autograph draft.

Closes Tier 1.a French slot `fr-hw-19c-literary-drafts` (19c-early 20c French literary
autograph drafts & corrected proofs) using all 14 human-proofread (q=3) pages of:
  Pierre de Coubertin, "Conférence faite à la Sorbonne au Jubilé de l'U.S.F.S.A.
  (Manuscrit de novembre 1892)" (autograph manuscript draft with interlinear insertions
  and strike-throughs, culminating in the first announcement of "le rétablissement des
  Jeux olympiques").

Sources:
- Scans: Wikimedia Commons Public domain PDF
  `File:Coubertin - Conférence faite à la Sorbonne au Jubilé de l’U.S.F.S.A. (Manuscrit de novembre 1892).pdf`
  (14 pages, 30,533,202 B, SHA-256 recorded in manifest)
- Transcriptions: French Wikisource ProofreadPage namespace (all 14/14 pages at q=3,
  CC BY-SA 4.0 / Public domain). Struck-through drafts (`{{raturer|...}}`) are omitted
  for clean reading-text alignment (matching N372's `<del>` convention).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import unicodedata

from PIL import Image

STRATUM = "N401"
SLOT_ID = "fr-hw-19c-literary-drafts"
SOURCE = "fr-wikisource-coubertin-1892-ms"
COMMONS_FILE = (
    "Coubertin - Conférence faite à la Sorbonne au Jubilé de l’U.S.F.S.A. "
    "(Manuscrit de novembre 1892).pdf"
)
COMMONS_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/3/3e/"
    "Coubertin_-_Conf%C3%A9rence_faite_%C3%A0_la_Sorbonne_au_Jubil%C3%A9_de_l%E2%80%99U.S.F.S.A."
    "_%28Manuscrit_de_novembre_1892%29.pdf"
)
WS_PREFIX = (
    "Coubertin - Conférence faite à la Sorbonne au Jubilé de l’U.S.F.S.A. "
    "(Manuscrit de novembre 1892).pdf/"
)
LICENCE = "Public domain (Wikimedia Commons PDF); CC BY-SA 4.0 (fr.wikisource ProofreadPage q=3)"
PAGES = list(range(1, 15))


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _find_matching_brace(text: str, start: int) -> int:
    """Given text[start:start+2] == '{{', return index just past matching '}}'."""
    depth = 0
    i = start
    n = len(text)
    while i < n - 1:
        if text[i : i + 2] == "{{":
            depth += 1
            i += 2
        elif text[i : i + 2] == "}}":
            depth -= 1
            i += 2
            if depth == 0:
                return i
        else:
            i += 1
    return n


def _split_top_level_pipes(inner: str) -> list[str]:
    parts: list[str] = []
    cur: list[str] = []
    depth = 0
    i = 0
    n = len(inner)
    while i < n:
        if i < n - 1 and inner[i : i + 2] == "{{":
            depth += 1
            cur.append("{{")
            i += 2
        elif i < n - 1 and inner[i : i + 2] == "}}":
            depth = max(0, depth - 1)
            cur.append("}}")
            i += 2
        elif inner[i] == "|" and depth == 0:
            parts.append("".join(cur))
            cur = []
            i += 1
        else:
            cur.append(inner[i])
            i += 1
    parts.append("".join(cur))
    return parts


def expand_templates(text: str) -> str:
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        if i < n - 1 and text[i : i + 2] == "{{":
            end = _find_matching_brace(text, i)
            inner = text[i + 2 : end - 2]
            parts = _split_top_level_pipes(inner)
            name = parts[0].strip()
            if name == "raturer":
                pass
            elif name == "corr":
                # Keep diplomatic original manuscript text (arg 1).
                orig = parts[1] if len(parts) > 1 else ""
                out.append(expand_templates(orig))
            elif name in ("souligner", "Centré", "T2", "Nec"):
                arg = parts[1] if len(parts) > 1 else ""
                out.append(expand_templates(arg))
            elif name == "M.":
                arg = parts[1] if len(parts) > 1 else ""
                out.append("M. " + expand_templates(arg))
            elif name.startswith("formatnum:"):
                out.append(name.split(":", 1)[1])
            elif name == "ème":
                out.append("ème")
            elif name == "lié":
                out.append(" ")
            elif name in ("Interligne", "brn", "Séparateur"):
                out.append("\n")
            else:
                # Fallback: keep first arg if present, else empty.
                if len(parts) > 1:
                    out.append(expand_templates(parts[1]))
            i = end
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def clean_wikitext(raw: str) -> str:
    # Strip ProofreadPage <noinclude> header/footer blocks.
    text = re.sub(r"<noinclude>.*?</noinclude>", "", raw, flags=re.S | re.I)
    text = expand_templates(text)
    # Strip HTML / XML formatting tags, turning <br/> into newline.
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"<nowiki\s*/?>", "", text, flags=re.I)
    text = re.sub(r"</?(?:big|small|i|b|u|em|strong|sup|sub|span|div|center|p)[^>]*>", "", text, flags=re.I)
    # Normalize typography/whitespace per line without altering authentic spelling.
    lines = []
    for line in text.splitlines():
        line = re.sub(r"[ \t\u00a0]+", " ", line).strip()
        # Normalize punctuation spacing artifact left by deleted {{raturer|...}}.
        line = re.sub(r" +([,.;:!?])", lambda m: " " + m.group(1) if m.group(1) in ";:!?" else m.group(1), line)
        if line:
            lines.append(line)
    out = unicodedata.normalize("NFC", "\n".join(lines))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scratch", required=True, help="Scratch dir with coubertin_1892.pdf, pages/, wikitext.json")
    ap.add_argument("--stage", required=True, help="Output stage directory")
    ap.add_argument("--stratum", default=STRATUM)
    args = ap.parse_args()

    scratch = pathlib.Path(args.scratch)
    stage = pathlib.Path(args.stage)
    pages_out = stage / "pages"
    pages_out.mkdir(parents=True, exist_ok=True)

    pdf_path = scratch / "coubertin_1892.pdf"
    pdf_sha = sha256_file(pdf_path)
    wt_data = json.loads((scratch / "wikitext.json").read_text(encoding="utf-8"))

    by_page: dict[int, tuple[str, str]] = {}
    for _pid, pinfo in wt_data["query"]["pages"].items():
        title = pinfo["title"]
        pgno = int(title.rsplit("/", 1)[1])
        rev = pinfo["revisions"][0]
        raw = rev["slots"]["main"]["*"]
        by_page[pgno] = (title, raw)

    rows = []
    total_lines = 0
    total_chars = 0
    for pgno in PAGES:
        page_id = f"coubertin_1892_p{pgno:02d}"
        stem = f"{SOURCE}__{page_id}"
        src_img = scratch / "pages" / f"p-{pgno:02d}.png"
        dst_img = pages_out / f"{stem}.jpg"
        with Image.open(src_img) as im:
            im.convert("RGB").save(dst_img, "JPEG", quality=92, optimize=True)
            w, h = im.size
        img_sha = sha256_file(dst_img)

        ws_title, raw_wt = by_page[pgno]
        q_match = re.search(r'<pagequality level="(\d)"', raw_wt)
        q_level = int(q_match.group(1)) if q_match else -1
        if q_level < 3:
            raise SystemExit(f"Page {pgno} has pagequality={q_level} (<3)")

        text = clean_wikitext(raw_wt)
        if "{{" in text or "}}" in text or "<" in text or ">" in text:
            raise SystemExit(f"Page {pgno} has leftover markup:\n{text}")
        txt_path = pages_out / f"{stem}.txt"
        txt_path.write_text(text + "\n", encoding="utf-8")

        nlines = len(text.splitlines())
        nchars = len(text)
        total_lines += nlines
        total_chars += nchars

        ws_url = f"https://fr.wikisource.org/wiki/{ws_title.replace(' ', '_')}"
        rows.append(
            {
                "stratum": args.stratum,
                "source": SOURCE,
                "page_id": page_id,
                "image_file": f"pages/{dst_img.name}",
                "truth_file": f"pages/{txt_path.name}",
                "image_sha256": img_sha,
                "truth_sha256": sha256_file(txt_path),
                "width": w,
                "height": h,
                "truth_chars": nchars,
                "truth_lines": nlines,
                "image_url": f"{COMMONS_URL}#page={pgno}",
                "item_url": f"https://commons.wikimedia.org/wiki/File:{COMMONS_FILE.replace(' ', '_')}",
                "reference_url": ws_url,
                "language": "French",
                "script": "Latn",
                "document_date": "1892-11",
                "era": "1892 (fin-de-siècle French autograph literary/oratorical draft manuscript)",
                "era_bucket": "1850_1914",
                "kind": "19th-century French autograph lecture draft manuscript with interlinear insertions and strike-throughs",
                "document_type": "Autograph literary/oratorical draft manuscript (Pierre de Coubertin Sorbonne lecture, November 1892)",
                "publication_city": "Paris",
                "publication_country": "France",
                "collection": "Wikimedia Commons (Public domain scan) / French Wikisource ProofreadPage q=3",
                "contamination": f"Audit pending — see {args.stratum}-churro-audit.json.",
                "licence": LICENCE,
                "licence_permits_images": True,
                "publish_image": False,
                "convention": (
                    "Diplomatic reading-text transcription from fr.wikisource ProofreadPage (14/14 pages at q=3), "
                    "NFC-normalized; struck-through draft text ({{raturer|...}}) omitted for reading-text alignment "
                    "(matching N372 <del> convention); {{corr|orig|corr}} keeps original manuscript reading."
                ),
                "data_source": (
                    f"Wikimedia Commons PDF ({COMMONS_FILE}, sha256={pdf_sha}) + "
                    f"fr.wikisource ProofreadPage ({ws_url})."
                ),
                "access_notes": (
                    "14/14 pages proofread at fr.wikisource q=3. "
                    "Struck-through drafts ({{raturer|...}}) omitted for clean reading-text alignment "
                    "(matching N372 <del> convention); {{corr|orig|corr}} keeps original manuscript reading."
                ),
            }
        )

    pairs_path = stage / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(
        f"Staged {len(rows)} pages, {total_lines} lines, {total_chars} chars "
        f"(pdf_sha={pdf_sha[:16]}...) -> {stage}"
    )


if __name__ == "__main__":
    main()
