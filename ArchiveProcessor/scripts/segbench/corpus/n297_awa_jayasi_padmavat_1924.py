#!/usr/bin/env python3
"""Deterministic builder for N297 — Jayasi Granthavali (Padmavat), Awadhi (1924).

Slices 12 consecutive, human-proofread (Hindi Wikisource quality level 3)
literary verse pages with concise lexical footnotes (printed pp. 108–119 /
DjVu pp. 290–301) from:
  - Public-domain scan: Wikimedia Commons
    `File:जायसी ग्रंथावली.djvu` (Malik Muhammad Jayasi, *Jayasi Granthavali*,
    ed. Ramchandra Shukla, Nagari Pracharini Sabha, Benares, 1924; 498 pp.,
    SHA-1 fa0cd6170f429584dc62db1740c5755b4211c259; served at 1200px wide
    RGB JPEG via Commons thumbnail API)
  - Human-proofread transcription: Hindi Wikisource
    `विषयसूची:जायसी ग्रंथावली.djvu` (quality level 3, proofread by
    बिपिन बिहारी साव २३ and शिखर तिवारी; offset DjVu page = printed page + 182)

Language & script:
  - Awadhi (`awa`, ISO 639-3; distinct pre-modern Indo-Aryan literary language
    of Awadh, Northern India, NOT Modern Standard Hindi) in Devanagari script
    (`Deva`, original-script Unicode).
  - First Awadhi stratum in ArchiveOCRBench.

Ground-truth convention per page:
  - Verse body (chaupai/doha stanzas) in top-to-bottom reading order, followed
    by the page's printed lexical gloss footnotes (below the horizontal rule).
  - Running headers (`१०८ पदमावत`, etc.), decorative horizontal rules, and
    `<noinclude>` ProofreadPage metadata are excluded.
  - Wikisource indentation colons (`:::`) and `<poem>`/`{{block center}}`
    layout wrappers are stripped.
  - NFC normalized with trailing newline.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path

from PIL import Image

SCRATCH = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/jayasi_granthavali_1924"
PAGES_DIR = SCRATCH / "pages"
PAGES_META_PATH = SCRATCH / "pages_meta.json"
PACK_DIR = SCRATCH / "pack" / "N297"
COMMONS_DJVU_SHA1 = "fa0cd6170f429584dc62db1740c5755b4211c259"
DJVU_OFFSET = 182  # printed p. 108 == DjVu p. 290

# 12 consecutive proofread (level 3) full-density Awadhi verse pages
# Printed pp. 108–119 == DjVu pp. 290–301
SCAN_PAGES: list[int] = list(range(290, 302))

# Verified visual Check 1 typo fixes against the 1924 Benares letterpress scans
CHECK1_FIXES: dict[int, list[tuple[str, str]]] = {
    290: [
        ("जोभहिं स्वाद भुगुति रस जाने॥", "जीभहिं स्वाद भुगुति रस जाने॥"),
        ("तव चारिहु कर होइ सँतोखा॥", "तब चारिहु कर होइ सँतोखा॥"),
        ("यदि भूख तो रूखा सूखा मानो अमृत है।", "यदि भूख है तो रूखा सूखा भी मानो अमृत है।"),
        ("नाद = शब्बनब्रह्म, अनाहत नाद।", "नाद = शब्दब्रह्म, अनाहत नाद।"),
    ],
}


def to_dev_digits(n: int) -> str:
    return str(n).translate(str.maketrans("0123456789", "०१२३४५६७८९"))


def clean_wikitext(wt: str, scan_p: int) -> str:
    # Strip ProofreadPage header/footer metadata
    s = re.sub(r"<noinclude>.*?</noinclude>", "", wt, flags=re.S)
    # Strip section markers and HTML comments
    s = re.sub(r"</?section[^>]*>", "", s)
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    # Normalize non-breaking spaces
    s = s.replace("&nbsp;", " ")
    # Remove poem tags
    s = re.sub(r"</?poem>", "", s)
    # Remove decorative rules / spacers / nop templates
    s = re.sub(r"\{\{(?:rule|dhr|nop)(?:\|[^{}]*)?\}\}", "\n", s)
    # Unwrap layout/formatting templates (possibly nested)
    for _ in range(6):
        prev = s
        s = re.sub(r"\{\{(?:[Bb]lock center|center|c|larger|small|sm|sc)\|([^{}]*)\}\}", r"\1", s)
        if s == prev:
            break
    # Strip MediaWiki bold/italic quotes
    s = s.replace("'''", "").replace("''", "")
    # Strip inline <ref> wrappers while keeping content if present
    s = re.sub(r"<ref[^>]*>(.*?)</ref>", r" [\1]", s, flags=re.S)
    s = re.sub(r"<references\s*/?>", "", s, flags=re.I)

    # Strip leading wiki verse-indentation colons, normalize horizontal spaces, drop blank lines
    lines: list[str] = []
    for line in s.splitlines():
        line = re.sub(r"^:+", "", line)
        line = re.sub(r"[ \t]+", " ", line).strip()
        if line:
            lines.append(line)

    text = unicodedata.normalize("NFC", "\n".join(lines))

    # Apply visually verified Check 1 typo fixes
    for old, new in CHECK1_FIXES.get(scan_p, []):
        assert old in text, f"p{scan_p:03d}: Check 1 target not found: {old!r}"
        text = text.replace(old, new)

    # Sanity check: no residual MediaWiki/HTML markers or invisible joiners
    for bad in ("{{", "}}", "{|", "|}", "<noinclude", "<section", "<ref", "<br", "[[", "]]", "<", ">", "&nbsp;", "\u00ad"):
        if bad in text:
            raise AssertionError(f"p{scan_p:03d}: residual markup {bad!r} in cleaned text")

    return text + "\n"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    PACK_DIR.mkdir(parents=True, exist_ok=True)
    meta = json.loads(PAGES_META_PATH.read_text(encoding="utf-8"))

    manifest_rows: list[dict] = []
    stage_pairs: list[dict] = []
    total_chars = 0

    for scan_p in SCAN_PAGES:
        printed_p = scan_p - DJVU_OFFSET
        page_id = f"p{printed_p:03d}"
        src_img = PAGES_DIR / f"p{scan_p:03d}.jpg"
        src_wt = PAGES_DIR / f"p{scan_p:03d}.wikitext"
        assert src_img.is_file(), f"missing scan image {src_img}"
        assert src_wt.is_file(), f"missing wikitext {src_wt}"

        wt = src_wt.read_text(encoding="utf-8")
        m_q = re.search(r'pagequality level="(\d)"', wt)
        q_lvl = int(m_q.group(1)) if m_q else 0
        assert q_lvl in (3, 4), f"p{scan_p:03d}: expected proofread level 3/4, got {q_lvl}"

        cleaned = clean_wikitext(wt, scan_p)
        dst_img = PACK_DIR / f"{page_id}.jpg"
        dst_txt = PACK_DIR / f"{page_id}.gt.txt"

        # Copy scan image bytes verbatim
        dst_img.write_bytes(src_img.read_bytes())
        dst_txt.write_text(cleaned, encoding="utf-8")

        with Image.open(dst_img) as im:
            width, height = im.size

        img_sha = sha256_file(dst_img)
        txt_sha = sha256_file(dst_txt)
        pmeta = meta[str(scan_p)]
        revid = pmeta["revid"]
        dev_num = to_dev_digits(scan_p)
        total_chars += len(cleaned)

        row = {
            "collection": "Malik Muhammad Jayasi, Jayasi Granthavali (Padmavat), ed. Ramchandra Shukla (Benares: Nagari Pracharini Sabha, 1924; Wikimedia Commons File:जायसी ग्रंथावली.djvu)",
            "contamination": "Public-domain 1924 Benares Nagari Pracharini Sabha letterpress scan (Wikimedia Commons DjVu) and Hindi Wikisource ProofreadPage transcription. See n297-awa-jayasi-padmavat-1924-churro-audit.json.",
            "convention": "Hindi Wikisource ProofreadPage quality-level-3 transcription (proofread by बिपिन बिहारी साव २३ and शिखर तिवारी) with mechanical layout stripping only (poem/block-center/rule/dhr wrappers and verse-indent colons stripped, NFC-normalized) and verified Check 1 typo fixes on p. 108 (DjVu p. 290). Verse body followed by printed lexical gloss footnotes; running headers excluded.",
            "edition_url": f"https://hi.wikisource.org/wiki/पृष्ठ:जायसी_ग्रंथावली.djvu/{dev_num}",
            "era": "1924",
            "gt_origin": "external-human-verified",
            "height": height,
            "image_sha256": img_sha,
            "image_url": f"https://commons.wikimedia.org/wiki/File:जायसी_ग्रंथावली.djvu#page={scan_p}",
            "item_url": "https://commons.wikimedia.org/wiki/File:जायसी_ग्रंथावली.djvu",
            "kind": "early-20c printed Awadhi literary verse (Padmavat) with concise Devanagari lexical gloss footnotes",
            "language": "Awadhi",
            "licence": "1924 Benares imprint, public domain via Wikimedia Commons; Hindi Wikisource transcription CC BY-SA 4.0",
            "licence_permits_images": True,
            "page_id": page_id,
            "printed_page": printed_p,
            "publish_image": False,
            "reference_url": f"https://hi.wikisource.org/wiki/Special:PermanentLink/{revid}",
            "script": "Deva",
            "source": "hi-wikisource-jayasi-1924",
            "source_djvu_sha1": COMMONS_DJVU_SHA1,
            "source_page": scan_p,
            "stratum": "N297",
            "truth_chars": len(cleaned),
            "truth_lines": len(cleaned.splitlines()),
            "truth_sha256": txt_sha,
            "width": width,
            "wikisource_quality": q_lvl,
            "wikisource_revid": revid,
        }
        manifest_rows.append(row)
        stage_pairs.append({
            "page_id": page_id,
            "image": str(dst_img),
            "gt": str(dst_txt),
            "truth_chars": len(cleaned),
            "truth_lines": len(cleaned.splitlines()),
            "image_sha256": img_sha,
            "truth_sha256": txt_sha,
        })

    manifest_path = SCRATCH / "manifest-N297.jsonl"
    with manifest_path.open("w", encoding="utf-8") as f:
        for r in manifest_rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")

    stage_pairs_path = SCRATCH / "source-pairs.jsonl"
    with stage_pairs_path.open("w", encoding="utf-8") as f:
        for p in stage_pairs:
            f.write(json.dumps(p, ensure_ascii=False, sort_keys=True) + "\n")

    # Compute canonical draw digest matching gt_integrity
    h = hashlib.sha256()
    for p in stage_pairs:
        h.update(f"{p['page_id']}:{p['image_sha256']}:{p['truth_sha256']}\n".encode("utf-8"))
    draw_digest = h.hexdigest()

    # Copy manifest into pack dir as manifest.jsonl
    (PACK_DIR / "manifest.jsonl").write_bytes(manifest_path.read_bytes())

    print(f"Built N297 pack at {PACK_DIR}: {len(manifest_rows)} pages, {total_chars} chars (mean {total_chars/len(manifest_rows):.1f}/p)")
    print(f"raw pairs digest (check gt_integrity.draw_digest next): {draw_digest}")


if __name__ == "__main__":
    main()
