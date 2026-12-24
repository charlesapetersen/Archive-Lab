#!/usr/bin/env python3
"""Stage N224: 16 pages of the Tamil weekly Dravida Nadu (Kanchipuram, 1944-1948),
short stories by C. N. Annadurai.

Truth is the Tamil Wikisource ProofreadPage text at pinned revisions, every page
at level 4 (validated by a second person), extracted by the fixed rules below;
nothing is authored, checked or corrected by an LLM or against the scans.

Selection: every level-4 page of the four issue files whose scan carries no
uploader-drawn mask over untranscribed columns and no untranscribed boxed text.
"""
from __future__ import annotations

import argparse
from html import unescape
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unicodedata
import urllib.parse

from PIL import Image

import common as corpus

STRATUM = "N224"
SOURCE = "ta-dravidanadu-1944-1948"
HOST = "https://ta.wikisource.org"

# file id -> (issue date, PDF sha256, {PDF page: pinned revision})
ISSUES = {
    "0006360": ("1944-04-16", "61658287cfc47a033304f81bef3b00b9bff2d0aeab5125c0a09dfac40fcc0b4b", {1: 1998924, 2: 1998934, 3: 1998306}),
    "0006365": ("1945-01-21", "a68d365dbb0a26fefc571da366b44bc2ae63ee57c9dc5c36babd79440bdac8a8", {1: 1998221, 2: 1998138, 3: 1998195}),
    "0003368": ("1946-11-17", "05380a3625836abaab64bcf88bb69b763491575243fb416406bf4f3bb802118f", {
        1: 1998590, 2: 1998591, 3: 1998597, 4: 1998599, 5: 2002151,
        8: 1999087, 9: 1999192, 10: 2002687, 15: 1998938}),
    "0003547": ("1948-12-26", "5987a484ae14e9547b6e04bb91b9cfb837baa63805aad9ba8209ad8846180077", {2: 2013912}),
}

LICENCE = (
    "Transcription CC BY-SA 4.0 (Tamil Wikisource contributors). Scans tagged CC0 "
    "on Wikimedia Commons by the uploader; the author died in 1969 and the "
    "underlying rights status is not independently verified. Sealed extension "
    "holdout (publish_image: false)."
)

CONVENTION = (
    "Cropped newspaper columns from a Tamil weekly, one scan per page. Main body "
    "text and story titles only: running heads, footer rules, headings on "
    "continuation pages and 'continued on page N' lines are not transcribed. "
    "Printed ornament separators are given as spaced asterism characters; "
    "decorative images are omitted. Line breaks follow the Wikisource text, "
    "which does not keep the printed line breaks. Spacing collapsed, NFC. "
    "Images are the PDF's embedded JPEGs, unaltered."
)

CONTAMINATION = (
    "Short stories by C. N. Annadurai. Typed texts of at least some of them are "
    "online (annavinpadaippugal.info lists three of the six titles with the same "
    "issue dates) and his works have been reprinted in collections; the Wikisource "
    "text itself is public. Model exposure to the text cannot be excluded."
)

DROPPED = {"border/s", "border/e", "dhr", "nop", "css image crop"}
SPACE = {"gap", "gap2", "gap+"}
SHOWN = {"center", "c", "x-larger", "xx-larger", "larger", "left", "box"}
NAMED = re.compile(r"^\s*[a-z0-9_-]+\s*=", re.I)


def _expand(match: re.Match[str]) -> str:
    parts = match.group(1).split("|")
    name = parts[0].strip().lower()
    args = [p for p in parts[1:] if not NAMED.match(p)]
    if name in DROPPED:
        return ""
    if name in SPACE:
        return " "
    if name == "***":
        named = dict(p.split("=", 1) for p in parts[1:] if NAMED.match(p))
        count = int(args[0]) if args else 3
        return "\n" + " ".join([named.get("char", "*").strip()] * count) + "\n"
    if name in SHOWN:
        if len(args) != 1:
            raise ValueError(f"unexpected arguments: {match.group(0)!r}")
        return args[0]
    raise ValueError(f"unreviewed template {name!r}")


def proofread_body(wikitext: str) -> str:
    level = re.search(r'<pagequality\s+level="(\d+)"', wikitext)
    if not level or level.group(1) != "4":
        raise ValueError("not validated (level 4)")
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    if re.search(r"<(ref|table|gallery|score)\b|\[\[|\{\||''", text, re.I):
        raise ValueError("unreviewed construct on page")
    while re.search(r"\{\{[^{}]*\}\}", text):
        text = re.sub(r"\{\{([^{}]*)\}\}", _expand, text)
    text = re.sub(r"<br\s*/?>|</?center>", "\n", text, flags=re.I)
    text = re.sub(r"</?b>", "", text, flags=re.I)
    text = unescape(text).replace("\xa0", " ")
    leftovers = re.findall(r".{0,15}[<>{}|=].{0,15}", text)
    if leftovers:
        raise ValueError(f"leftover markup: {leftovers[:3]}")
    text = unicodedata.normalize("NFC", text)
    text = "\n".join(re.sub(r"[ \t]{2,}", " ", line.strip()) for line in text.splitlines())
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) < 500:
        raise ValueError("under 500 characters")
    return text


def proofreaders(revisions: list[dict]) -> None:
    """Level 3 and level 4 must come from two different humans; oldest first."""
    raised, previous = {}, None
    for rev in revisions:
        found = re.search(r'<pagequality\s+level="(\d+)"\s+user="([^"]*)"', rev["content"])
        level = found.group(1) if found else None
        if level in ("3", "4") and level != previous:
            raised[level] = rev["user"]
        previous = level
    users = [raised.get("3"), raised.get("4")]
    if previous != "4" or None in users or users[0] == users[1] or any(u.lower().endswith("bot") for u in users):
        raise ValueError(f"no two-person proofreading history: {users}")


def pin(meta_dir: Path) -> Path:
    """Reduce the raw API history replies to the pinned revisions."""
    pages = []
    for path in sorted((meta_dir / "api").glob("hist*.json")):
        found = json.loads(path.read_text(encoding="utf-8"))["query"]["pages"]
        for page in found.values() if isinstance(found, dict) else found:
            match = re.search(r"PRL (\d{7}).*\.pdf/(\d+)$", page["title"])
            if not match or match[1] not in ISSUES:
                continue
            fid, number = match[1], int(match[2])
            revid = ISSUES[fid][2].get(number)
            if revid is None:
                continue
            revisions = [
                {"revid": r["revid"], "user": r.get("user", ""),
                 "content": r["slots"]["main"].get("content") or r["slots"]["main"].get("*", "")}
                for r in reversed(page["revisions"]) if r["revid"] <= revid
            ]
            if not revisions or revisions[-1]["revid"] != revid:
                raise ValueError(f"pinned revision missing: {page['title']}")
            pages.append({"file": fid, "page": number, "title": page["title"], "revisions": revisions})
    pages.sort(key=lambda p: (ISSUES[p["file"]][0], p["page"]))
    if len(pages) != sum(len(v[2]) for v in ISSUES.values()):
        raise ValueError(f"pinned {len(pages)} pages")
    out = meta_dir / "ta-pinned.json"
    out.write_text(json.dumps({"pages": pages}, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    return out


def extract(pdf: Path, number: int, out: Path) -> None:
    """Copy out the page's one embedded JPEG, byte for byte."""
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["pdfimages", "-f", str(number), "-l", str(number), "-j",
                        str(pdf), f"{tmp}/x"], check=True)
        found = list(Path(tmp).iterdir())
        if len(found) != 1 or found[0].suffix != ".jpg":
            raise ValueError(f"{pdf.name} p{number}: expected one JPEG, got {found}")
        shutil.copyfile(found[0], out)


def stage(meta_dir: Path, out_dir: Path) -> None:
    pinned = pin(meta_dir)
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    for fid, (_, digest, _) in ISSUES.items():
        if corpus.sha256(meta_dir / "pdf" / f"{fid}.pdf") != digest:
            raise ValueError(f"PDF hash changed: {fid}")
    rows = []
    for number, item in enumerate(json.loads(pinned.read_text(encoding="utf-8"))["pages"], 1):
        proofreaders(item["revisions"])
        truth = proofread_body(item["revisions"][-1]["content"])
        revid = item["revisions"][-1]["revid"]
        fid, page = item["file"], item["page"]
        date = ISSUES[fid][0]
        pid = f"{date}-p{page:02d}"
        image = pages_dir / f"{SOURCE}__{pid}.jpg"
        text = pages_dir / f"{SOURCE}__{pid}.txt"
        extract(meta_dir / "pdf" / f"{fid}.pdf", page, image)
        with Image.open(image) as im:
            width, height = im.size
            im.load()
        text.write_bytes((truth + "\n").encode("utf-8"))
        file_name = item["title"].split(":", 1)[1].rsplit("/", 1)[0]
        rows.append({
            "stratum": STRATUM,
            "track": "breadth",
            "source": SOURCE,
            "page_id": pid,
            "source_page": number,
            "source_reference": f"{item['title']}@{revid}",
            "source_metadata_sha256": corpus.sha256(pinned),
            "collection": "Dravida Nadu (weekly), Tamil Wikisource",
            "language": "Tamil",
            "script": "Taml",
            "era": "1944-1948 (20c Tamil political weekly)",
            "document_date": date,
            "document_type": "newspaper",
            "publication_city": "Kanchipuram",
            "publication_country": "India",
            "kind": "1940s Tamil political weekly, short-story columns",
            "item_url": f"{HOST}/wiki/" + urllib.parse.quote("Index:" + file_name),
            "image_url": "https://commons.wikimedia.org/wiki/" + urllib.parse.quote("File:" + file_name),
            "reference_url": f"{HOST}/wiki/Special:PermanentLink/{revid}",
            "licence": LICENCE,
            "licence_permits_images": True,
            "publish_image": False,
            "convention": CONVENTION,
            "contamination": CONTAMINATION,
            "width": width,
            "height": height,
            "truth_lines": len(truth.splitlines()),
            "truth_chars": len(truth),
            "image_sha256": corpus.sha256(image),
            "truth_sha256": corpus.sha256(text),
        })
    corpus.write_jsonl(out_dir / "source-pairs.jsonl", rows)
    print(f"Staged {len(rows)} pages, {sum(r['truth_chars'] for r in rows):,} chars -> {out_dir}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("meta_dir", type=Path)
    ap.add_argument("out_dir", type=Path)
    args = ap.parse_args()
    stage(args.meta_dir, args.out_dir)


if __name__ == "__main__":
    main()
