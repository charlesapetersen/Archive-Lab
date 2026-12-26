#!/usr/bin/env python3
"""Deterministic builder for N423: Manifeste adressé au peuple du Canada (Québec, 1847) microfiche.

Scans: Wikimedia Commons DjVu of the CIHM 34127 microfiche (Public Domain). Reference: pinned French
Wikisource ProofreadPage revisions, every page level 4 (Validated, two contributors), CC BY-SA 4.0.

The reference is extracted exactly as pinned. No wording, spelling or punctuation is amended against
the scan; where the editors marked a correction ({{corr|printed|corrected}}) their recorded printed
form is taken. Pages that cannot be used as they stand are left out, never repaired.

Page selection (28 DjVu pages): continuous prose only. Left out are
  1-3        title page, officers' table and display-type opening
  4, 5, 8, 10, 11, 13, 14   long quotations whose printed line-initial quote marks the edition drops
  12, 24, 26 right-hand line ends lost at the microfiche frame
  23         a printed word is absent from the pinned reference
  28         table and display matter

Stages pages/ and source-pairs.jsonl under:
  ~/Library/Caches/ArchiveSuiteRehearsal/staging/fr-manifeste-1847-microfiche/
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

STRATUM = "N423"
SOURCE = "fr-manifeste-1847-microfiche"
USER_AGENT = "ArchiveSuite-Bench/1.0 (https://github.com/charlesapetersen/Archive-Lab; archival research)"

COMMONS_FILE = (
    "Manifeste adressé au peuple du Canada par le Comité constitutionnel "
    "de la réforme et du progrès, 1847.djvu"
)
COMMONS_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/e/e9/"
    + urllib.parse.quote(COMMONS_FILE.replace(" ", "_"))
)
INDEX_URL = "https://fr.wikisource.org/wiki/Livre:" + urllib.parse.quote(COMMONS_FILE.replace(" ", "_"))

EXPECTED_DJVU_BYTES = 1_188_164
EXPECTED_DJVU_SHA1 = "d461d5de918846fa683b694a32e1a81948356875"
EXPECTED_DJVU_SHA256 = "52005df6832d8d66494ea958f3aeb2ac6f58a12c2bfe2e1b7661733355b5026d"

# (djvu_page, printed_page, French Wikisource revision ID)
PAGES: list[tuple[int, int, int]] = [
    (6, 4, 12578496),
    (7, 5, 11020391),
    (9, 7, 11020396),
    (15, 13, 11020431),
    (16, 14, 11020432),
    (17, 15, 11020434),
    (18, 16, 11020437),
    (19, 17, 11020439),
    (20, 18, 11020441),
    (21, 19, 12765286),
    (22, 20, 11369580),
    (25, 23, 11020447),
    (27, 25, 11020449),
]

CACHE = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal"
DEFAULT_RAW_DIR = CACHE / "W52.bench-expand-acquire-1-cihm/raw"
DEFAULT_STAGE_DIR = CACHE / "staging" / SOURCE

# Template name -> rendering in the page view. Any other template stops the build.
TEMPLATES = {
    "sic2": lambda a: a[0],
    "corr": lambda a: a[0],
    "sc": lambda a: a[0],
    "o": lambda a: "º",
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
        if name.strip().lower() not in TEMPLATES:
            raise ValueError(f"Unexpected template on DjVu p.{djvu_page}: {m.group(0)!r}")
        return TEMPLATES[name.strip().lower()](args)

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
    djvu = raw_dir / "cihm_34127.djvu"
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
        page_id = f"manifeste1847-p{djvu_page:03d}"
        stem = f"{SOURCE}__{page_id}"
        png_path = pages_dir / f"{stem}.png"
        ppm_path = stage_dir / f"{stem}.ppm"
        subprocess.run(
            ["ddjvu", "-format=ppm", f"-page={djvu_page}", "-size=1864x3216", str(djvu), str(ppm_path)],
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
            "era": "1847",
            "collection": (
                "Manifeste adressé au peuple du Canada par le Comité constitutionnel de la réforme et du "
                "progrès (Québec: Fréchette & Frère, 1847; CIHM 34127 microfiche)"
            ),
            "kind": "Degraded 19th-century microfiche print (French Canadian political pamphlet)",
            "convention": (
                "Main body prose; printed page numbers excluded. Lines are joined and line-end hyphens "
                "resolved, except a word split across pages, which keeps only the part on this page. "
                "Reference spelling and punctuation exactly as in the pinned edition, which spaces "
                "punctuation in the French manner, uses typographic apostrophes and guillemets, and "
                "silently modernizes some period spellings. Italics and small capitals are not marked. "
                "NFC normalized; no amendment against the scan."
            ),
            "contamination": (
                "Not a CHURRO-DS upstream corpus; see N423-churro-audit.json. The transcription is public "
                "on French Wikisource, so general model exposure cannot be excluded."
            ),
            "licence": (
                "Scan: Public Domain (1847 print, CIHM 34127 microfiche via Wikimedia Commons). "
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
