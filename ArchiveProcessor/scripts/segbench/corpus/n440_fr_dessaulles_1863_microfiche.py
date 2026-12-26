#!/usr/bin/env python3
"""Deterministic builder for N440: L. A. Dessaulles, Discours sur l'Institut canadien (Montréal, 1863) microfiche.

Scans: Wikimedia Commons DjVu of the CIHM 23091 microfiche (Public Domain, Bibliothèque et Archives Canada via IA).
Reference: pinned French Wikisource ProofreadPage revisions, every page level 4 (Validated, two contributors), CC BY-SA 4.0.

The reference is extracted exactly as pinned. No wording, spelling or punctuation is amended against the scan;
where editors marked a correction ({{corr|printed|corrected}}) or sic ({{sic2|printed|...}}) their recorded
printed form is taken. Pages with display titles, <ref> footnotes, <nowiki>, or {{brn}} markup are left out.

Page selection (25 DjVu pages total, 19 dense q=4 two-column prose pages p05-p23):
  1-4        cover, blank, title page, blank
  5          display title opening ("DISCOURS / L'INSTITUT CANADIEN")
  11, 15, 16, 22   contain <nowiki> tags (omitted for clean extraction)
  13         contains <ref> footnote
  23         contains {{brn}} template
  24-25      blank/endleaves
Selected (12 unclipped q=4 two-column prose pages with severe verso bleed-through, shadows & ink dropout):
  6, 7, 8, 9, 10, 12, 14, 17, 18, 19, 20, 21 (printed pp. 4-8, 10, 12, 15-19)

Stages pages/ and source-pairs.jsonl under:
  ~/Library/Caches/ArchiveSuiteRehearsal/staging/fr-dessaulles-1863-microfiche/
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

STRATUM = "N440"
SOURCE = "fr-dessaulles-1863-microfiche"
USER_AGENT = "ArchiveSuite-Bench/1.0 (https://github.com/charlesapetersen/Archive-Lab; archival research)"

COMMONS_FILE = "Dessaulles - Discours sur l'Institut canadien, 1863.djvu"
COMMONS_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/f/fc/"
    + urllib.parse.quote(COMMONS_FILE.replace(" ", "_"))
)
INDEX_URL = "https://fr.wikisource.org/wiki/Livre:" + urllib.parse.quote(COMMONS_FILE.replace(" ", "_"))

EXPECTED_DJVU_BYTES = 4_426_173
EXPECTED_DJVU_SHA1 = "82c031c748243e6611c9ed76ca487510ee8a15fa"
EXPECTED_DJVU_SHA256 = "e450074664452f7737d7a48bcb31bdbf346bce4f1f241781065407adc069b4fe"

# (djvu_page, printed_page, French Wikisource revision ID)
PAGES: list[tuple[int, int, int]] = [
    (6, 4, 13081250),
    (7, 5, 13081251),
    (8, 6, 13081261),
    (9, 7, 13081262),
    (10, 8, 13081267),
    (12, 10, 13081269),
    (14, 12, 13081285),
    (17, 15, 13081258),
    (18, 16, 13081257),
    (19, 17, 13081256),
    (20, 18, 14164126),
    (21, 19, 13081254),
]

CACHE = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal"
DEFAULT_RAW_DIR = CACHE / "w52-acq2-dessaulles-1863"
DEFAULT_STAGE_DIR = CACHE / "staging" / SOURCE

# Template name -> rendering in the page view. Any other template stops the build.
TEMPLATES = {
    "sic2": lambda a: a[0],
    "corr": lambda a: a[0],
    "sc": lambda a: a[0],
    "c": lambda a: a[0],
    "t4": lambda a: a[0],
    "o": lambda a: "º",
    "ème": lambda a: "ème",
    "tiret": lambda a: a[0].rstrip("-") + "-",
    "tiret2": lambda a: a[1].lstrip("-"),
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def extract_body_text(djvu_page: int, wikitext: str) -> str:
    """Convert pinned ProofreadPage wikitext to NFC plain text without changing its wording."""
    if 'pagequality level="4"' not in wikitext:
        raise ValueError(f"DjVu p.{djvu_page} is not a Validated page")
    body = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.DOTALL)

    def render(m: re.Match) -> str:
        name, *args = m.group(1).split("|")
        key = name.strip().lower()
        if key not in TEMPLATES:
            raise ValueError(f"Unexpected template on DjVu p.{djvu_page}: {m.group(0)!r}")
        return TEMPLATES[key](args)

    while re.search(r"\{\{([^{}]*)\}\}", body):
        body = re.sub(r"\{\{([^{}]*)\}\}", render, body)
    body = re.sub(r"'{2,}", "", body)
    if re.search(r"[{}<>\[\]]", body):
        raise ValueError(f"Unresolved markup on DjVu p.{djvu_page}")
    paras = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n+", body.strip())]
    return unicodedata.normalize("NFC", "\n\n".join(p for p in paras if p))


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def load_revisions(raw_dir: pathlib.Path) -> dict[int, str]:
    path = raw_dir / "revisions.json"
    if not path.exists():
        raw_dir.mkdir(parents=True, exist_ok=True)
        query = urllib.parse.urlencode({
            "action": "query", "prop": "revisions", "rvprop": "content|ids|timestamp",
            "rvslots": "main", "revids": "|".join(str(r) for _, _, r in PAGES), "format": "json",
        })
        path.write_bytes(fetch(f"https://fr.wikisource.org/w/api.php?{query}"))
    out = {}
    for page in json.loads(path.read_text(encoding="utf-8"))["query"]["pages"].values():
        rev = page["revisions"][0]
        n = int(page["title"].rsplit("/", 1)[1])
        if page["title"] != f"Page:{COMMONS_FILE}/{n}":
            raise ValueError(f"Unexpected page title {page['title']!r}")
        out[rev["revid"]] = (n, rev["slots"]["main"]["*"])
    for n, _, revid in PAGES:
        if out[revid][0] != n:
            raise ValueError(f"Revision {revid} is DjVu p.{out[revid][0]}, expected p.{n}")
    return {revid: text for revid, (_, text) in out.items()}


def ensure_djvu(raw_dir: pathlib.Path) -> pathlib.Path:
    djvu = raw_dir / "dessaulles_1863_cihm_23091.djvu"
    if not djvu.exists():
        raw_dir.mkdir(parents=True, exist_ok=True)
        djvu.write_bytes(fetch(COMMONS_URL))
    blob = djvu.read_bytes()
    found = (len(blob), hashlib.sha1(blob).hexdigest(), sha256_bytes(blob))
    if found != (EXPECTED_DJVU_BYTES, EXPECTED_DJVU_SHA1, EXPECTED_DJVU_SHA256):
        raise ValueError(f"DjVu fingerprint mismatch: {found}")
    return djvu


def build(raw_dir: pathlib.Path, stage_dir: pathlib.Path) -> None:
    djvu = ensure_djvu(raw_dir)
    revisions = load_revisions(raw_dir)
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    for djvu_page, printed_page, revid in PAGES:
        page_id = f"dessaulles1863-p{djvu_page:03d}"
        stem = f"{SOURCE}__{page_id}"
        png_path = pages_dir / f"{stem}.png"
        ppm_path = stage_dir / f"{stem}.ppm"
        subprocess.run(
            ["ddjvu", "-format=ppm", f"-page={djvu_page}", str(djvu), str(ppm_path)],
            check=True,
        )
        with Image.open(ppm_path) as im:
            rgb = im.convert("RGB")
            width, height = rgb.size
            rgb.save(png_path, format="PNG", optimize=False, compress_level=6)
        ppm_path.unlink()

        wikitext = revisions[revid]
        truth = extract_body_text(djvu_page, wikitext)
        (pages_dir / f"{stem}.txt").write_text(truth, encoding="utf-8")

        rows.append({
            "stratum": STRATUM,
            "page_id": page_id,
            "source": SOURCE,
            "source_page": f"djvu:{djvu_page} (printed p. {printed_page})",
            "language": "French",
            "script": "Latn",
            "doc_type": "print",
            "acquisition_medium": "microfiche",
            "era": "1863",
            "collection": (
                "Louis-Antoine Dessaulles, Discours sur l'Institut canadien prononcé à l'Institut canadien "
                "de Montréal le 23 décembre 1862 (Montréal: Senécal, 1863; CIHM 23091 microfiche)"
            ),
            "kind": "Degraded 19th-century two-column microfiche print with verso bleed-through (French Canadian lecture)",
            "convention": (
                "Main body two-column prose in reading order; printed running page numbers excluded. "
                "Lines are joined and line-end hyphens resolved, except a word split across pages, which "
                "keeps only the part on this page. Reference spelling and punctuation exactly as in the "
                "pinned French Wikisource edition, which uses typographic apostrophes and quotes and marks "
                "original typos with {{corr|printed|corrected}} or {{sic2|printed}}. Italics and small capitals "
                "are not marked. NFC normalized; no amendment against the scan."
            ),
            "contamination": (
                "Not a CHURRO-DS upstream corpus; see N440-churro-audit.json. The transcription is public "
                "on French Wikisource, so general model exposure cannot be excluded."
            ),
            "licence": (
                "Scan: Public Domain (1863 print, CIHM 23091 microfiche via Bibliothèque et Archives Canada / IA / Commons). "
                "Transcription: French Wikisource (CC BY-SA 4.0)."
            ),
            "licence_permits_images": True,
            "publish_image": False,
            "item_url": (
                "https://fr.wikisource.org/wiki/Page:"
                f"{urllib.parse.quote(COMMONS_FILE.replace(' ', '_'))}/{djvu_page}"
            ),
            "image_url": COMMONS_URL,
            "reference_url": f"https://fr.wikisource.org/w/index.php?oldid={revid}",
            "work_url": INDEX_URL,
            "source_raw_sha256": EXPECTED_DJVU_SHA256,
            "source_raw_sha1": EXPECTED_DJVU_SHA1,
            "reference_sha256": sha256_bytes(wikitext.encode("utf-8")),
            "width": width,
            "height": height,
            "image_file": f"pages/{stem}.png",
            "truth_file": f"pages/{stem}.txt",
            "image_sha256": sha256_bytes(png_path.read_bytes()),
            "truth_chars": len(truth),
            "truth_sha256": sha256_bytes(truth.encode("utf-8")),
            "gt_origin": "external-human-verified",
        })

    out = stage_dir / "source-pairs.jsonl"
    out.write_text(
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8"
    )
    print(
        f"Staged {STRATUM} ({len(rows)}p, {sum(r['truth_chars'] for r in rows)} chars) -> {stage_dir}\n"
        f"  source-pairs.jsonl SHA-256: {sha256_bytes(out.read_bytes())}"
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", type=pathlib.Path, default=DEFAULT_RAW_DIR)
    ap.add_argument("--stage-dir", type=pathlib.Path, default=DEFAULT_STAGE_DIR)
    args = ap.parse_args()
    build(args.raw_dir, args.stage_dir)


if __name__ == "__main__":
    main()
