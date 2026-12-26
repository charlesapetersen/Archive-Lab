#!/usr/bin/env python3
"""Build N424: Otto Ribbeck (ed.), Scaenicae Romanorum Poesis Fragmenta, Vol. I
(B. G. Teubner, Lipsiae, 1897, 3rd ed.) — 19c Latin critical edition with dense
apparatus criticus.

Slot: la-type-19c-20c-critical-edition (Tier 1.a Latin; type, Latn, 19c–20c).
Source: Public Domain DjVu scan from Internet Archive (fragscaenicaeromr01ribbuoft)
via Wikimedia Commons, paired with human-proofread la.wikisource.org ProofreadPage
quality=3/4 pages (2x q=4 + 10x q=3).

Selection: 12 visually inspected, unclipped pages spanning the entire volume
(Livius Andronicus, Q. Ennius, M. Pacuvius, L. Accius; DjVu pp. 15, 30, 42, 60,
80, 100, 120, 140, 169, 185, 220, 250; printed pp. 3, 18, 30, 48, 68, 88, 108,
128, 157, 173, 208, 238).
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

STRATUM = "N424"
SOURCE = "wikisource-la-ribbeck-1897-teubner"
UA = "ArchiveOCRBench-Research/1.0 (https://github.com/archive-suite; scholarly benchmark)"

WIKI_FILE = "Ribbeck - Scaenicae Romanorum Poesis Fragmenta, Vol 1, 1897.djvu"
COMMONS_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/e/ef/"
    "Ribbeck_-_Scaenicae_Romanorum_Poesis_Fragmenta%2C_Vol_1%2C_1897.djvu"
)
COMMONS_PAGE = (
    "https://commons.wikimedia.org/wiki/"
    "File:Ribbeck_-_Scaenicae_Romanorum_Poesis_Fragmenta,_Vol_1,_1897.djvu"
)
EXPECTED_DJVU_SHA1 = "54dbbeded44f4f0b27ae44a303540191dee86b09"
WORK_TITLE = (
    "Otto Ribbeck (ed.), Scaenicae Romanorum Poesis Fragmenta, Vol. I: "
    "Tragicorum Romanorum Fragmenta (B. G. Teubner, Lipsiae, 1897, 3rd ed.)"
)
CLUSTER_ID = f"{STRATUM}:ribbeck-srpf-vol1-1897"

# (djvu_page, printed_page, author_section)
PAGES = [
    (15, 3, "Livius Andronicus"),
    (30, 18, "Q. Ennius (Achilles)"),
    (42, 30, "Q. Ennius (Andromeda)"),
    (60, 48, "Q. Ennius (Iphigenia)"),
    (80, 68, "Q. Ennius (Thyestes / Incerti Nominis Reliquiae)"),
    (100, 88, "M. Pacuvius (Antiopa)"),
    (120, 108, "M. Pacuvius (Dulorestes)"),
    (140, 128, "M. Pacuvius (Periboea)"),
    (169, 157, "M. Pacuvius / L. Accius (Achilles)"),
    (185, 173, "L. Accius (Andromeda)"),
    (220, 208, "L. Accius (Clytaemestra / Aegisthus)"),
    (250, 238, "L. Accius (Philocteta)"),
]

SUP_MAP = {"a": "ᵃ", "b": "ᵇ", "1": "¹", "2": "²", "3": "³"}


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
    """Iteratively expand innermost {{...}} templates used in Ribbeck 1897."""
    # Pattern matches templates with no nested braces inside
    pat = re.compile(r"\{\{([^{}]*)\}\}")

    def repl(m: re.Match[str]) -> str:
        inner = m.group(1)
        parts = inner.split("|")
        name = parts[0].strip()
        args = parts[1:]

        if name == "nop":
            return ""
        if name == "rh":
            vals = [a.strip() for a in args if a.strip()]
            return " ".join(vals)
        if name == "Center":
            return "\n".join(a.strip() for a in args) if args else ""
        if name == "Graeca":
            return args[0] if args else ""
        if name == "Sc":
            return args[0] if args else ""
        if name == "Minor":
            return args[0] if args else ""
        if name == "sup":
            val = args[0].strip() if args else ""
            return "".join(SUP_MAP.get(ch, ch) for ch in val)
        if name == "Spatio":
            # Either {{Spatio|0.1em|text}} or {{Spatio|text|0.1}}
            pos = [a for a in args if "=" not in a]
            if len(pos) >= 2:
                if re.fullmatch(r"\d+(\.\d+)?(em)?", pos[0].strip()):
                    return pos[1]
                return pos[0]
            return pos[0] if pos else ""
        if name == "ancora+":
            # {{ancora+|anchor|label}}
            return args[1] if len(args) >= 2 else (args[0] if args else "")
        if name == "Marginalia sinistra":
            val = args[0].strip() if args else ""
            val = val.replace("<br>", " ").replace("<br/>", " ")
            return f" {val}" if val else ""
        if name == "font-size":
            pos = [a for a in args if "=" not in a]
            return pos[1] if len(pos) >= 2 else (pos[0] if pos else "")
        if name == "outdent":
            pos = [a for a in args if "=" not in a]
            return pos[0] if pos else ""
        if name == "fbloc":
            # {{fbloc|align=...|style=...|CONTENT||-0.7}}
            pos = [a for a in args if "=" not in a]
            return pos[0] if pos else ""
        if name == "Style":
            # Interlinear corrections: {{Style|...|o<br>are}} -> keep 'a' + combining o, etc.
            pos = [a for a in args if "=" not in a]
            val = pos[1] if len(pos) >= 2 else (pos[0] if pos else "")
            if val == "o<br>are":
                return "a\u0366re"
            if val == "u<br>oloreste":
                return "o\u036eloreste"
            if "<br>" in val:
                return val.split("<br>", 1)[1]
            return val
        raise ValueError(f"Unhandled template: {{{{{inner[:80]}}}}}")

    prev = None
    cur = text
    for _ in range(12):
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
    # Remove <pagequality .../>
    s = re.sub(r"<pagequality\b[^>]*/?>", "", s)
    # Remove <references .../>
    s = re.sub(r"<references\s*/?>", "", s)
    # Remove <section .../>
    s = re.sub(r"<section\b[^>]*/?>", "", s)

    # Extract running head from first <noinclude> if present
    rh_line = ""
    def extract_noinc(m: re.Match[str]) -> str:
        nonlocal rh_line
        inner = m.group(1).strip()
        if inner and "{{rh|" in inner:
            rh_line = expand_templates(inner).strip()
        return ""

    s = re.sub(r"<noinclude>(.*?)</noinclude>", extract_noinc, s, flags=re.S)

    # Unwrap wiki links [[target|label]] -> label
    s = re.sub(r"\[\[[^|\]]+\|([^\]]+)\]\]", r"\1", s)
    s = re.sub(r"\[\[([^\]]+)\]\]", r"\1", s)

    # Handle <poem ...>...</poem> and <p ...>...</p> as block separators
    s = re.sub(r"<poem\b[^>]*>", "\n", s)
    s = re.sub(r"</poem>", "\n", s)
    s = re.sub(r"<p\b[^>]*>", "\n", s)
    s = re.sub(r"</p>", "\n", s)

    # Expand all templates
    s = expand_templates(s)

    # Replace remaining <br> / <br/> if any
    s = re.sub(r"<br\s*/?>", "\n", s)

    # Strip wiki bold/italic markup
    s = s.replace("'''", "").replace("''", "")

    # Decode HTML entities (&emsp; etc.)
    s = s.replace("&emsp;", " ").replace("&nbsp;", " ")
    s = html.unescape(s)

    # Normalize lines: strip leading poem colons ':', collapse inner spaces
    lines: list[str] = []
    if rh_line:
        lines.append(re.sub(r"[ \t]+", " ", rh_line).strip())
    for line in s.splitlines():
        line = re.sub(r"^:+", "", line)
        line = re.sub(r"[ \t\u2003\u00a0]+", " ", line).strip()
        if line:
            lines.append(line)

    out = "\n".join(lines) + "\n"
    out = unicodedata.normalize("NFC", out)
    # Note: editorial angle brackets like <non>, <iám>, <si> are real content in Ribbeck.
    return out


def ensure_djvu(cache_dir: Path) -> Path:
    djvu_path = cache_dir / "ribbeck_vol1_1897.djvu"
    if djvu_path.exists():
        data = djvu_path.read_bytes()
        if sha1_bytes(data) == EXPECTED_DJVU_SHA1:
            return djvu_path
    req = urllib.request.Request(COMMONS_URL, headers={"User-Agent": UA})
    data = urllib.request.urlopen(req, timeout=60).read()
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
        default=Path.home() / "Library/Caches/ArchiveSuiteRehearsal/n420-la-ribbeck-1897",
    )
    ap.add_argument(
        "--stage-dir",
        type=Path,
        default=Path.home() / "Library/Caches/ArchiveSuiteRehearsal/n424-la-ribbeck-1897/stage",
    )
    ap.add_argument("--use-cached-wiki", action="store_true")
    args = ap.parse_args()

    args.cache_dir.mkdir(parents=True, exist_ok=True)
    pages_dir = args.stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    djvu_path = ensure_djvu(args.cache_dir)
    djvu_sha = sha256_bytes(djvu_path.read_bytes())

    djvu_nums = [p[0] for p in PAGES]
    meta_cache = args.cache_dir / "wikitext_meta.json"
    if args.use_cached_wiki and meta_cache.exists():
        raw_meta = json.loads(meta_cache.read_text(encoding="utf-8"))
        wiki_by_p = {int(k): v for k, v in raw_meta.items()}
    else:
        wiki_by_p = fetch_wikitext_batch(djvu_nums)
        meta_cache.write_text(json.dumps(wiki_by_p, ensure_ascii=False, indent=2), encoding="utf-8")

    script_sha = sha256_bytes(Path(__file__).read_bytes())
    pairs: list[dict] = []

    for djvu_p, printed_p, author in PAGES:
        pinfo = wiki_by_p[djvu_p]
        raw_wiki = pinfo["wikitext"]
        mq = re.search(r'<pagequality level="(\d)"', raw_wiki)
        ql = int(mq.group(1)) if mq else -1
        if ql not in (3, 4):
            raise RuntimeError(f"Page {djvu_p} has quality {ql}, expected 3 or 4")

        text = flatten_wikitext(raw_wiki)
        page_id = f"ribbeck1897-p{printed_p:03d}"
        img_name = f"{page_id}.png"
        txt_name = f"{page_id}.txt"
        img_path = pages_dir / img_name
        txt_path = pages_dir / txt_name

        # Reuse pre-rendered PNG if available in cache_dir/pages/pNNN.png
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
                    "Read the running head and printed page number top left-to-right, then each "
                    "numbered fragment, verse text, testimonia, and apparatus criticus in visual "
                    "reading order. Preserve metrical ictus accents, editorial brackets ([ ], < >), "
                    "Greek manuscript sigla (ω, φ, ψ, χ), superscript hand indices, and marginal "
                    "line numbers. Omit page-signature marks (e.g. 1*). Note: Ribbeck's 1897 "
                    "Teubner house style prints u/v inconsistently across quotes vs commentary; "
                    "transcribe as on the page. Score with extension-v1."
                ),
                "doc_type": "print",
                "document_date": "1897",
                "edition_url": COMMONS_PAGE,
                "era": "19c critical edition (1897, Leipzig, B. G. Teubner 3rd ed.)",
                "extraction_script_sha256": script_sha,
                "gt_origin": "external-human-unreviewed",
                "height": h,
                "image": f"pages/{img_name}",
                "image_sha256": sha256_bytes(img_bytes),
                "image_url": COMMONS_URL,
                "item_url": ref_url,
                "kind": f"19c Latin critical edition with dense apparatus criticus — {author}",
                "language": "Latin",
                "licence": (
                    "Scan: Public domain (Internet Archive fragscaenicaeromr01ribbuoft via "
                    f"Wikimedia Commons File:{WIKI_FILE}). Transcription: Latin Wikisource "
                    "contributors, CC BY-SA 4.0."
                ),
                "licence_permits_images": True,
                "mode": mode,
                "page_id": page_id,
                "publication_country": "DE",
                "publish_image": False,
                "reference_url": ref_url,
                "script": "Latn",
                "source": SOURCE,
                "source_archive_sha256": djvu_sha,
                "source_cluster_id": CLUSTER_ID,
                "source_filename": img_name,
                "source_page": f"{WIKI_FILE} djvu p.{djvu_p} / printed p.{printed_p} ({author})",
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
