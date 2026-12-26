#!/usr/bin/env python3
"""Build N427: Athanasius Kircher, Turris Babel, sive Archontologia
(Amstelodami: Ex Officina Janssonio-Waesbergiana, 1679) — 17c Neo-Latin
scholarly, philosophical, architectural & philological treatise in two-column
folio with marginal sidenotes.

Slot: la-type-17c-18c-scholarly (Tier 1.a Latin; type, Latn, 1600–1795).
Source: Public Domain DjVu scan via Wikimedia Commons
(File:Athanasius Kircher - Turris Babel - 1679.djvu, 290 pp., 23,950,172 B,
SHA-1 a818fec7bfb673e5a991d9d60ef31d4d1f4ec68a), paired with human-proofread
la.wikisource.org ProofreadPage quality=3 revisions (12/12 q=3).

Selection: 12 visually inspected, unclipped ultra-high-res RGB folio PNGs
(2965-3069x5292-5324 px) spanning Lib. II (DjVu pp. 60, 70, 100, 102, 120,
130, 132, 160, 162, 175, 177, 192; printed pp. 36, 44, 62, 64, 78, 86, 88,
108, 110, 121, 123, 138).
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import subprocess
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image

STRATUM = "N427"
SOURCE = "wikisource-la-kircher-1679"
UA = "ArchiveOCRBench-Research/1.0 (https://github.com/archive-suite; scholarly benchmark)"

WIKI_FILE = "Athanasius Kircher - Turris Babel - 1679.djvu"
COMMONS_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/1/13/"
    "Athanasius_Kircher_-_Turris_Babel_-_1679.djvu"
)
COMMONS_PAGE = (
    "https://commons.wikimedia.org/wiki/"
    "File:Athanasius_Kircher_-_Turris_Babel_-_1679.djvu"
)
EXPECTED_DJVU_SHA1 = "a818fec7bfb673e5a991d9d60ef31d4d1f4ec68a"
WORK_TITLE = (
    "Athanasius Kircher, Turris Babel, sive Archontologia "
    "(Amstelodami: Ex Officina Janssonio-Waesbergiana, 1679)"
)
CLUSTER_ID = f"{STRATUM}:kircher-turris-babel-1679"

# (djvu_page, printed_page, section)
PAGES = [
    (60, 36, "Lib. II Sect. I Cap. III (Demonstratio)"),
    (70, 44, "Lib. II Sect. II Cap. I"),
    (100, 62, "Lib. II Sect. II Cap. VI"),
    (102, 64, "Lib. II Sect. II Cap. VI"),
    (120, 78, "Lib. II Sect. III Cap. IV (Labyrinthus Aegyptiacus)"),
    (130, 86, "Lib. II Sect. III Cap. VII"),
    (132, 88, "Lib. II Sect. III Cap. IX"),
    (160, 108, "Lib. II Sect. III Cap. XII"),
    (162, 110, "Lib. II Sect. III Cap. XII"),
    (175, 121, "Lib. II Sect. III Cap. XVI"),
    (177, 123, "Lib. II Sect. III Cap. XVII"),
    (192, 138, "Lib. II Cap. III"),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha1_bytes(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()


def fetch_wikitext_batch(djvu_pages: list[int]) -> dict[int, dict]:
    titles = [f"Pagina:{WIKI_FILE}/{p}" for p in djvu_pages]
    url = "https://la.wikisource.org/w/api.php?" + urllib.parse.urlencode(
        {
            "action": "query",
            "titles": "|".join(titles),
            "prop": "revisions",
            "rvprop": "content|ids|timestamp|user",
            "rvslots": "main",
            "format": "json",
        }
    )
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    data = json.loads(urllib.request.urlopen(req, timeout=30).read().decode("utf-8"))
    out: dict[int, dict] = {}
    for _, pd in data["query"]["pages"].items():
        if "revisions" not in pd:
            continue
        pnum = int(pd["title"].rsplit("/", 1)[1])
        rev = pd["revisions"][0]
        out[pnum] = {
            "pageid": pd.get("pageid"),
            "title": pd["title"],
            "revid": rev.get("revid"),
            "timestamp": rev.get("timestamp"),
            "user": rev.get("user"),
            "wikitext": rev["slots"]["main"].get("*", ""),
        }
    return out


def expand_templates(text: str) -> str:
    """Iteratively expand innermost {{...}} templates used in Kircher 1679."""
    pat = re.compile(r"\{\{([^{}]*)\}\}")

    def repl(m: re.Match[str]) -> str:
        inner = m.group(1)
        parts = inner.split("|")
        name = parts[0].strip()
        args = parts[1:]

        if name in ("Sidenotes begin", "Sidenotes end", "nop"):
            return ""
        if name in ("Rh", "rh"):
            vals = [a.strip() for a in args if a.strip()]
            return " ".join(vals)
        if name in ("sc", "Sc", "x-larger", "xx-larger", "xxx-larger", "larger", "smaller"):
            return args[0] if args else ""
        if name in ("Center", "center"):
            return "\n".join(a.strip() for a in args if a.strip())
        if name in ("Left sidenote", "Right sidenote"):
            val = args[0].strip() if args else ""
            return f" {val} " if val else ""
        if name == "Pt":
            # {{Pt|on_page_text|transcluded_override}}
            return args[0] if args else ""
        if name == "Indent":
            return args[0] if args else ""
        if name == "Ancora":
            # {{Ancora|anchor|label}} or {{Ancora|label}}
            return args[1] if len(args) >= 2 else (args[0] if args else "")
        raise ValueError(f"Unhandled template: {{{{{inner[:80]}}}}}")

    prev = None
    cur = text
    for _ in range(16):
        if cur == prev:
            break
        prev = cur
        cur = pat.sub(repl, cur)
    if "{{" in cur or "}}" in cur:
        raise ValueError(f"Unexpanded braces remain: {cur[:300]}")
    return cur


def flatten_wikitext(raw: str) -> str:
    # Remove HTML comments
    s = re.sub(r"<!--.*?-->", "", raw, flags=re.S)
    # Remove ProofreadPage wrapper tags
    s = re.sub(r"<pagequality\b[^>]*/?>", "", s)
    s = re.sub(r"<references\s*/?>", "", s)
    s = re.sub(r"<section\b[^>]*/?>", "", s)

    # Extract running head from first <noinclude> if present
    rh_line = ""
    first_seen = False

    def extract_noinc(m: re.Match[str]) -> str:
        nonlocal rh_line, first_seen
        inner = m.group(1).strip()
        if not first_seen:
            first_seen = True
            if inner and ("{{Rh|" in inner or "{{rh|" in inner):
                rh_line = expand_templates(inner).strip()
        return ""

    s = re.sub(r"<noinclude>(.*?)</noinclude>", extract_noinc, s, flags=re.S)

    # Unwrap wiki links [[target|label]] -> label
    s = re.sub(r"\[\[[^|\]]+\|([^\]]+)\]\]", r"\1", s)
    s = re.sub(r"\[\[([^\]]+)\]\]", r"\1", s)

    # Handle <poem>...</poem> line blocks
    s = re.sub(r"<poem\b[^>]*>", "\n", s)
    s = re.sub(r"</poem>", "\n", s)

    # Expand all templates deterministically
    s = expand_templates(s)

    # Strip remaining HTML tags
    s = re.sub(r"<br\s*/?>", "\n", s)
    s = re.sub(r"</?(?:div|span|p|small|big|center|i|b)\b[^>]*>", "", s)

    # Strip wiki bold/italic markup
    s = s.replace("'''", "").replace("''", "")

    # Decode HTML entities
    s = s.replace("&emsp;", " ").replace("&nbsp;", " ")
    s = html.unescape(s)

    # Normalize lines
    lines: list[str] = []
    if rh_line:
        rh_clean = re.sub(r"[ \t\u2003\u00a0]+", " ", rh_line).replace("'''", "").replace("''", "").strip()
        if rh_clean:
            lines.append(rh_clean)
    for line in s.splitlines():
        line = re.sub(r"^:+", "", line)
        line = re.sub(r"[ \t\u2003\u00a0]+", " ", line).strip()
        if line:
            lines.append(line)

    out = "\n".join(lines) + "\n"
    out = unicodedata.normalize("NFC", out)
    return out


def ensure_djvu(cache_dir: Path) -> Path:
    djvu_path = cache_dir / "kircher_turris_babel_1679.djvu"
    if djvu_path.exists():
        if sha1_bytes(djvu_path.read_bytes()) == EXPECTED_DJVU_SHA1:
            return djvu_path
    req = urllib.request.Request(COMMONS_URL, headers={"User-Agent": UA})
    data = urllib.request.urlopen(req, timeout=120).read()
    got_sha1 = sha1_bytes(data)
    if got_sha1 != EXPECTED_DJVU_SHA1:
        raise RuntimeError(f"DjVu SHA-1 mismatch: {got_sha1} != {EXPECTED_DJVU_SHA1}")
    djvu_path.write_bytes(data)
    return djvu_path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--cache-dir",
        type=Path,
        default=Path.home() / "Library/Caches/ArchiveSuiteRehearsal/n426-la-kircher-1679",
    )
    ap.add_argument(
        "--stage-dir",
        type=Path,
        default=Path.home() / "Library/Caches/ArchiveSuiteRehearsal/n427-la-kircher-1679/stage",
    )
    ap.add_argument("--use-cached-wiki", action="store_true")
    args = ap.parse_args()

    args.cache_dir.mkdir(parents=True, exist_ok=True)
    pages_dir = args.stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    djvu_path = ensure_djvu(args.cache_dir)
    djvu_sha = sha256_bytes(djvu_path.read_bytes())

    djvu_nums = [p[0] for p in PAGES]
    meta_cache = args.cache_dir / "cand_wiki.json"
    if args.use_cached_wiki and meta_cache.exists():
        raw_meta = json.loads(meta_cache.read_text(encoding="utf-8"))
        wiki_by_p = {int(k): v for k, v in raw_meta.items()}
    else:
        wiki_by_p = fetch_wikitext_batch(djvu_nums)
        meta_cache.write_text(json.dumps(wiki_by_p, ensure_ascii=False, indent=2), encoding="utf-8")

    script_sha = sha256_bytes(Path(__file__).read_bytes())
    pairs: list[dict] = []

    for djvu_p, printed_p, section in PAGES:
        pinfo = wiki_by_p[djvu_p]
        raw_wiki = pinfo["wikitext"]
        mq = re.search(r'<pagequality level="(\d)"', raw_wiki)
        ql = int(mq.group(1)) if mq else -1
        if ql not in (3, 4):
            raise RuntimeError(f"Page {djvu_p} has quality {ql}, expected 3 or 4")

        text = flatten_wikitext(raw_wiki)
        page_id = f"kircher1679-p{printed_p:03d}"
        img_name = f"{page_id}.png"
        txt_name = f"{page_id}.txt"
        img_path = pages_dir / img_name
        txt_path = pages_dir / txt_name

        cached_png = args.cache_dir / "pages" / f"p{djvu_p:03d}.png"
        if cached_png.exists() and not img_path.exists():
            img_path.write_bytes(cached_png.read_bytes())
        elif not img_path.exists():
            ppm = args.stage_dir / f"tmp_{djvu_p:03d}.ppm"
            subprocess.run(
                ["ddjvu", "-format=ppm", f"-page={djvu_p}", "-mode=color", str(djvu_path), str(ppm)],
                check=True,
            )
            subprocess.run(
                ["sips", "-s", "format", "png", str(ppm), "--out", str(img_path)],
                check=True,
                stdout=subprocess.DEVNULL,
            )
            ppm.unlink(missing_ok=True)

        txt_bytes = text.encode("utf-8")
        txt_path.write_bytes(txt_bytes)
        img_bytes = img_path.read_bytes()
        with Image.open(img_path) as im:
            w, h = im.size
            mode = im.mode

        revid = pinfo.get("revid")
        ref_url = (
            f"https://la.wikisource.org/wiki/Special:PermanentLink/{revid}"
            if revid
            else f"https://la.wikisource.org/wiki/Pagina:{urllib.parse.quote(WIKI_FILE)}/{djvu_p}"
        )

        pairs.append(
            {
                "collection": WORK_TITLE,
                "contamination": (
                    "Checked via churro_audit_stream.py against CHURRO-DS cbeaba69; "
                    f"see {STRATUM}-churro-audit.json for scope and results."
                ),
                "convention": (
                    "Read the running head and printed page number top left-to-right, then left "
                    "and right marginal sidenotes and both columns top-to-bottom in visual reading "
                    "order. Preserve ligatures (æ, œ), grave/circumflex diacritics, embedded Greek "
                    "quotes (e.g. ἀδυναμία on p. 36), and verse block quotes. Latin Wikisource "
                    "reference normalizes long-s (ſ) to modern s. Omit bottom catchwords and "
                    "page-signature marks (e.g. Q). Score with extension-v1."
                ),
                "doc_type": "print",
                "document_date": "1679",
                "edition_url": COMMONS_PAGE,
                "era": "17c Neo-Latin scholarly treatise (1679, Amsterdam, Janssonio-Waesbergiana)",
                "extraction_script_sha256": script_sha,
                "gt_origin": "external-human-unreviewed",
                "height": h,
                "image": f"pages/{img_name}",
                "image_sha256": sha256_bytes(img_bytes),
                "image_url": COMMONS_URL,
                "item_url": ref_url,
                "kind": f"17c Neo-Latin two-column scholarly treatise with marginal sidenotes — {section}",
                "language": "Latin",
                "licence": (
                    f"Scan: Public domain (Wikimedia Commons File:{WIKI_FILE}, 1679 Amsterdam edition). "
                    "Transcription: Latin Wikisource contributors, CC BY-SA 4.0."
                ),
                "licence_permits_images": True,
                "mode": mode,
                "page_id": page_id,
                "publication_country": "NL",
                "publish_image": False,
                "reference_url": ref_url,
                "script": "Latn",
                "source": SOURCE,
                "source_archive_sha256": djvu_sha,
                "source_cluster_id": CLUSTER_ID,
                "source_filename": img_name,
                "source_page": f"{WIKI_FILE} djvu p.{djvu_p} / printed p.{printed_p} ({section})",
                "source_work": WORK_TITLE,
                "stratum": STRATUM,
                "truth": f"pages/{txt_name}",
                "truth_chars": len(text),
                "truth_lines": sum(1 for ln in text.splitlines() if ln.strip()),
                "truth_sha256": sha256_bytes(txt_bytes),
                "width": w,
                "wikisource_pageid": pinfo.get("pageid"),
                "wikisource_quality": ql,
                "wikisource_revid": revid,
                "wikisource_timestamp": pinfo.get("timestamp"),
            }
        )

    pairs_path = args.stage_dir / "source-pairs.jsonl"
    pairs_bytes = (
        "\n".join(json.dumps(r, ensure_ascii=False) for r in pairs) + "\n"
    ).encode("utf-8")
    pairs_path.write_bytes(pairs_bytes)

    digest_items = []
    for r in pairs:
        digest_items.append(f"{r['image']}:{r['image_sha256']}")
        digest_items.append(f"{r['truth']}:{r['truth_sha256']}")
    draw_sha = sha256_bytes(("\n".join(digest_items) + "\n").encode("utf-8"))

    total_chars = sum(r["truth_chars"] for r in pairs)
    total_lines = sum(r["truth_lines"] for r in pairs)
    print(f"Built {len(pairs)} pages in {args.stage_dir}")
    print(f"Total chars: {total_chars:,} | Non-empty lines: {total_lines:,}")
    print(f"draw_sha256: {draw_sha}")
    print(f"script_sha256: {script_sha}")
    for r in pairs:
        print(
            f"  {r['page_id']}: {r['width']}x{r['height']} {r['mode']} | "
            f"q={r['wikisource_quality']} | {r['truth_chars']:5d} chars | {r['truth_lines']:3d} lines"
        )


if __name__ == "__main__":
    main()
