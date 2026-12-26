#!/usr/bin/env python3
"""Deterministic builder for N442: Jac. Berzelius Bref VIII (Uppsala, 1921) Gallica microfilm.

Scans: Wikimedia Commons DjVu of Berzelius_Bref_8.djvu (Public Domain, Kungliga Svenska
Vetenskapsakademien, 1921; scanned from microfilm by BnF Gallica ark:/12148/bpt6k90108v).
Reference: pinned Swedish Wikisource ProofreadPage revisions, every page level 4
(Validated, two contributors), CC BY-SA 4.0.

The reference is extracted exactly as pinned. No wording, spelling or punctuation is
amended against the scan. Small-caps ({{sc}}), italics (''...'' / <i>...</i>), horizontal
rules ({{linje}}), blank-line spacers ({{tomrad}}), section transclusion markers
(<section .../>), and right-alignment wrappers ({{ph|text|offset}}) are stripped to plain
text. Printed running page numbers live in <noinclude> and are excluded.

Selected (12 unclipped q=4 Swedish pages from Gallica microfilm with reel-edge gutter
bars, bitonal binarization specks, and light-to-moderate ink spread):
  - DjVu pp. 4, 5, 6, 8, 9 (printed pp. 3-5, 7-8): Söderbaum's 1921 editor's preface
  - DjVu p. 29 (printed p. 28): early 19th-century Berzelius letter to Hisinger
  - DjVu pp. 86, 87, 88, 89, 90, 92 (printed pp. 85-89, 91): Anmärkningar (scholarly
    bibliographic notes mixing Swedish with German, French, English, and Latin titles)

Stages pages/ and source-pairs.jsonl under:
  ~/Library/Caches/ArchiveSuiteRehearsal/staging/sv-berzelius-bref-8-microfilm/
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

STRATUM = "N442"
SOURCE = "sv-berzelius-bref-8-microfilm"
USER_AGENT = "ArchiveSuite-Bench/1.0 (https://github.com/charlesapetersen/Archive-Lab; archival research)"

COMMONS_FILE = "Berzelius Bref 8.djvu"
COMMONS_URL = "https://upload.wikimedia.org/wikipedia/commons/2/2e/Berzelius_Bref_8.djvu"
INDEX_URL = "https://sv.wikisource.org/wiki/Index:" + urllib.parse.quote(COMMONS_FILE.replace(" ", "_"))
GALLICA_URL = "https://gallica.bnf.fr/ark:/12148/bpt6k90108v"

EXPECTED_DJVU_BYTES = 5_461_260
EXPECTED_DJVU_SHA1 = "1887fc6ab51d1898c2ce845b5196fb6408bb8a70"
EXPECTED_DJVU_SHA256 = "1aff73cf6d56d8bfeac30fcd9ad30d44b35c32295326ed51c608131bf1c08187"

# (djvu_page, printed_page, Swedish Wikisource revision ID)
PAGES: list[tuple[int, int, int]] = [
    (4, 3, 335978),
    (5, 4, 335955),
    (6, 5, 335711),
    (8, 7, 335705),
    (9, 8, 335706),
    (29, 28, 335744),
    (86, 85, 335877),
    (87, 86, 335921),
    (88, 87, 519589),
    (89, 88, 335975),
    (90, 89, 335948),
    (92, 91, 335884),
]

CACHE = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal"
DEFAULT_RAW_DIR = CACHE / "w52-acq5-berzelius-bref-8"
DEFAULT_STAGE_DIR = CACHE / "staging" / SOURCE

# Template name -> rendering in plain text. Any other template stops the build.
TEMPLATES = {
    "sc": lambda a: a[0],
    "ph": lambda a: a[0],
    "linje": lambda a: "",
    "tomrad": lambda a: "",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def extract_body_text(djvu_page: int, wikitext: str) -> str:
    """Convert pinned ProofreadPage wikitext to NFC plain text without changing its wording."""
    if 'pagequality level="4"' not in wikitext:
        raise ValueError(f"DjVu p.{djvu_page} is not a Validated (level 4) page")
    body = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.DOTALL)
    # Remove ProofreadPage section transclusion markers
    body = re.sub(r"<section\s+(?:begin|end)=[^/>]+/>", "", body)
    # Unwrap simple HTML heading and italic tags
    body = re.sub(r"<h2[^>]*>(.*?)</h2>", r"\n\n\1\n\n", body, flags=re.DOTALL)
    body = re.sub(r"</?i>", "", body)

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
        path.write_bytes(fetch(f"https://sv.wikisource.org/w/api.php?{query}"))
    out: dict[int, tuple[int, str]] = {}
    for page in json.loads(path.read_text(encoding="utf-8"))["query"]["pages"].values():
        rev = page["revisions"][0]
        n = int(page["title"].rsplit("/", 1)[1])
        if page["title"] != f"Sida:{COMMONS_FILE}/{n}":
            raise ValueError(f"Unexpected page title {page['title']!r}")
        out[rev["revid"]] = (n, rev["slots"]["main"]["*"])
    for n, _, revid in PAGES:
        if out[revid][0] != n:
            raise ValueError(f"Revision {revid} is DjVu p.{out[revid][0]}, expected p.{n}")
    return {revid: text for revid, (_, text) in out.items()}


def ensure_djvu(raw_dir: pathlib.Path) -> pathlib.Path:
    djvu = raw_dir / "Berzelius_Bref_8.djvu"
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
        page_id = f"berzelius8-p{djvu_page:03d}"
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
            "language": "Swedish",
            "script": "Latn",
            "doc_type": "print",
            "acquisition_medium": "microfilm",
            "era": "1921",
            "collection": (
                "Jöns Jacob Berzelius & Wilhelm Hisinger, Brevväxling mellan Berzelius och "
                "Wilhelm Hisinger (1804–1842), ed. Henrik Gustaf Söderbaum (Jac. Berzelius Bref VIII; "
                "Uppsala: Kungliga Svenska Vetenskapsakademien, 1921; BnF Gallica microfilm ark:/12148/bpt6k90108v)"
            ),
            "kind": "Swedish early-20c scholarly edition from BnF Gallica microfilm (correspondence & notes)",
            "convention": (
                "Main body prose and numbered bibliographic annotations in reading order; printed running "
                "page numbers in <noinclude> excluded. Lines are joined and line-end hyphens resolved, "
                "except words split across pages which keep only the part on this page. Reference spelling "
                "(including 19c Swedish orthography in Berzelius's letter, e.g. at, qvantitet, förliten) "
                "and punctuation exactly as in the pinned Swedish Wikisource q=4 Validated edition. "
                "Small capitals, italics, rules, and section transclusion markers are not marked. "
                "NFC normalized; no amendment against the scan."
            ),
            "contamination": (
                "Not a CHURRO-DS upstream corpus; see N442-churro-audit.json. The transcription is public "
                "on Swedish Wikisource, so general model exposure cannot be excluded."
            ),
            "licence": (
                "Scan: Public Domain (1921 publication, BnF Gallica microfilm ark:/12148/bpt6k90108v via "
                "Wikimedia Commons). Transcription: Swedish Wikisource (CC BY-SA 4.0)."
            ),
            "licence_permits_images": True,
            "publish_image": False,
            "item_url": (
                "https://sv.wikisource.org/wiki/Sida:"
                f"{urllib.parse.quote(COMMONS_FILE.replace(' ', '_'))}/{djvu_page}"
            ),
            "image_url": COMMONS_URL,
            "reference_url": f"https://sv.wikisource.org/w/index.php?oldid={revid}",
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
