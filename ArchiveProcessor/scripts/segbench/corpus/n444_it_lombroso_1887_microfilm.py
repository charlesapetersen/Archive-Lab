#!/usr/bin/env python3
"""Deterministic builder for N444: Cesare Lombroso, Tre tribuni studiati da un alienista (1887) Gallica microfilm.

Scans: Wikimedia Commons DjVu of Tre_tribuni_studiati_da_un_alienista.djvu (Public Domain,
Fratelli Bocca, Roma/Torino/Firenze, 1887; scanned from microfilm by BnF Gallica
ark:/12148/bpt6k766920).
Reference: pinned Italian Wikisource ProofreadPage revisions, every page level 4
(Validated, two contributors), CC BY-SA 4.0.

The reference is extracted verbatim as pinned. No wording, spelling or punctuation is
amended against the scan. {{Nop}} / {{nop}} paragraph spacers are removed,
{{AutoreCitato|full|display}} renders its printed display text, and
{{Pt|printed|joined}} renders the printed fragment on that page (keeping split-word
fragments verbatim at page boundaries). Italics (''...'') are stripped to plain text.
Printed running page numbers and printer's signature lines live in <noinclude> and
are excluded.

Selected (12 unclipped q=4 Italian pages from BnF Gallica microfilm showing authentic
Cat 2 degradation: black reel-edge gutter bars, horizontal scan/microfilm lines,
severe serif dropout/ink washout especially on italics, speckling, and ink bleed):
  - DjVu pp. 25, 26 (printed pp. 10-11): introductory study on mattoidi & tribunes
  - DjVu pp. 35, 45, 55, 65 (printed pp. 20, 30, 40, 50): Cola di Rienzo study
  - DjVu pp. 85, 95, 105 (printed pp. 70, 80, 90): Pietro Coccapieller study
  - DjVu pp. 115, 135, 150 (printed pp. 100, 120, 135): Pietro Sbarbaro & synthesis

Stages pages/ and source-pairs.jsonl under:
  ~/Library/Caches/ArchiveSuiteRehearsal/staging/it-lombroso-1887-microfilm/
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

STRATUM = "N444"
SOURCE = "it-lombroso-1887-microfilm"
USER_AGENT = "ArchiveSuite-Bench/1.0 (https://github.com/charlesapetersen/Archive-Lab; archival research)"

COMMONS_FILE = "Tre tribuni studiati da un alienista.djvu"
COMMONS_URL = "https://upload.wikimedia.org/wikipedia/commons/8/81/Tre_tribuni_studiati_da_un_alienista.djvu"
INDEX_URL = "https://it.wikisource.org/wiki/Indice:" + urllib.parse.quote(COMMONS_FILE.replace(" ", "_"))
GALLICA_URL = "https://gallica.bnf.fr/ark:/12148/bpt6k766920"

EXPECTED_DJVU_BYTES = 4_634_594
EXPECTED_DJVU_SHA1 = "f2cba31a41a9dff671060cf425854fa75a1707cd"
EXPECTED_DJVU_SHA256 = "ff95e7e801b420f468ba591e1febb6fc06227a744a80ffed3ecae13f700eb703"

# (djvu_page, printed_page, Italian Wikisource revision ID)
PAGES: list[tuple[int, int, int]] = [
    (25, 10, 3124179),
    (26, 11, 2294548),
    (35, 20, 2228797),
    (45, 30, 2285653),
    (55, 40, 2318044),
    (65, 50, 2318338),
    (85, 70, 2351391),
    (95, 80, 2351401),
    (105, 90, 3098818),
    (115, 100, 2351442),
    (135, 120, 2351777),
    (150, 135, 2351986),
]

CACHE = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal"
DEFAULT_RAW_DIR = CACHE / "w52-acq4-lombroso-1887"
DEFAULT_STAGE_DIR = CACHE / "staging" / SOURCE

# Template name -> rendering in plain text. Any other template stops the build.
TEMPLATES = {
    "nop": lambda a: "",
    "autorecitato": lambda a: a[1] if len(a) > 1 and a[1] else a[0],
    "pt": lambda a: a[0],
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def extract_body_text(djvu_page: int, wikitext: str) -> str:
    """Convert pinned ProofreadPage wikitext to NFC plain text without changing its wording."""
    if 'pagequality level="4"' not in wikitext:
        raise ValueError(f"DjVu p.{djvu_page} is not a Validated (level 4) page")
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
    if re.search(r"[{}<>]|\[\[|\]\]", body):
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
            "action": "query",
            "prop": "revisions",
            "rvprop": "content|ids|timestamp",
            "rvslots": "main",
            "revids": "|".join(str(r) for _, _, r in PAGES),
            "format": "json",
        })
        path.write_bytes(fetch(f"https://it.wikisource.org/w/api.php?{query}"))
    out: dict[int, tuple[int, str]] = {}
    for page in json.loads(path.read_text(encoding="utf-8"))["query"]["pages"].values():
        rev = page["revisions"][0]
        n = int(page["title"].rsplit("/", 1)[1])
        if page["title"] != f"Pagina:{COMMONS_FILE}/{n}":
            raise ValueError(f"Unexpected page title {page['title']!r}")
        out[rev["revid"]] = (n, rev["slots"]["main"]["*"])
    for n, _, revid in PAGES:
        if out[revid][0] != n:
            raise ValueError(f"Revision {revid} is DjVu p.{out[revid][0]}, expected p.{n}")
    return {revid: text for revid, (_, text) in out.items()}


def ensure_djvu(raw_dir: pathlib.Path) -> pathlib.Path:
    djvu = raw_dir / "lombroso_1887.djvu"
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
        page_id = f"lombroso1887-p{djvu_page:03d}"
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
            "language": "Italian",
            "script": "Latn",
            "doc_type": "print",
            "acquisition_medium": "microfilm",
            "era": "1887",
            "collection": (
                "Cesare Lombroso, Tre tribuni studiati da un alienista "
                "(Roma, Torino, Firenze: Fratelli Bocca, 1887; "
                "BnF Gallica microfilm ark:/12148/bpt6k766920)"
            ),
            "kind": "Italian late-19c scholarly monograph from BnF Gallica microfilm (degraded letterpress)",
            "convention": (
                "Main body prose in reading order; printed running page numbers and printer's "
                "signature line in <noinclude> excluded. Lines are joined and line-end hyphens "
                "resolved, except words split across pages which keep only the printed part on "
                "this page (via {{Pt}}). Reference spelling (19c Italian orthography, e.g. perch\u00e8, "
                "n\u00e8, quistioni, cos\u00ec) and punctuation verbatim from the pinned Italian Wikisource "
                "q=4 Validated edition. Italics and small caps are not marked. NFC normalized; "
                "no amendment against the scan."
            ),
            "contamination": (
                "Not a CHURRO-DS upstream corpus; see N444-churro-audit.json. The transcription is public "
                "on Italian Wikisource, so general model exposure cannot be excluded."
            ),
            "licence": (
                "Scan: Public Domain (1887 publication, BnF Gallica microfilm ark:/12148/bpt6k766920 via "
                "Wikimedia Commons). Transcription: Italian Wikisource (CC BY-SA 4.0)."
            ),
            "licence_permits_images": True,
            "publish_image": False,
            "item_url": (
                "https://it.wikisource.org/wiki/Pagina:"
                f"{urllib.parse.quote(COMMONS_FILE.replace(' ', '_'))}/{djvu_page}"
            ),
            "image_url": COMMONS_URL,
            "reference_url": f"https://it.wikisource.org/w/index.php?oldid={revid}",
            "work_url": INDEX_URL,
            "gallica_url": GALLICA_URL,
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
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows),
        encoding="utf-8",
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
