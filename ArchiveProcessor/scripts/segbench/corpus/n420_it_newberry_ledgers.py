#!/usr/bin/env python3
"""Deterministic builder for N420: 14c–17c Italian merchant ledgers, ricordanze & account books.

Stages 11 complete, scholarly-transcribed manuscript pages (228 lines, 12,447 chars)
spanning 1340–1651 from the Newberry Library's Italian Paleography portal
(https://italian.newberry.t-pen.org), delivered via University of Toronto Libraries IIIF:

  - 001 (Newberry VAULT Case MS 27 .1): Memorial Book of Pepo degli Albizzi (Florence, 1340–1387)
      * f.1r  (IP_001_001) — opening invocation & ledger structure
      * f.35v (IP_001_003) — 1350 partnership agreement, 1349 note & 1348 Black Death mortality list
  - 017 (Newberry VAULT Case MS 5A 32): Orsucci Family Contracts & Purchases Register (Lucca, 1497–1567)
      * f.10v (IP_017_002) — property register entries
  - 025 (Newberry VAULT folio Case MS 110): Works Administration of Santa Maria degli Alberighi (Florence, 1501–1529)
      * f.1r  (IP_025_001) — opening invocation & title
      * f.2r  (IP_025_002) — 1501 debit/credit ledger entries
  - 028 (Newberry VAULT Case MS 6A 75): Mantiga Family Account Book (Venzone/Florence, 1522–1587)
      * f.1v  (IP_028_001) — 1522 property purchase/livello record
      * f.26v (IP_028_003) — rental & lease ledger entries
  - 031 (Newberry VAULT Case MS 5A 46): Angelio Family Memorial & Account Book (Barga, 1547–1580)
      * f.1r  (IP_031_001) — opening invocation & ledger scope
  - 062 (Newberry VAULT Case MS 6A 54): Angelio Family Affairs & Properties Register (Barga, 1651)
      * f.1r  (IP_062_001) — campione title & index of estates/rents
  - 313 (Univ. of Chicago Library MS 1083): Account Book of a Landed Estate (Umbria, 1455–1519, mercantesca)
      * f.25r (IP_313_002) — 1516 expenditure ledger
  - 321 (UC Berkeley BANC MS UCB 54): Account Book of Santa Maria degli Alberighi (Florence, 1501–1542)
      * f.1r  (IP_321_001) — opening invocation & journal/ricordanze structure

Excluded:
  - 001 f.11r (partial excerpt — only first entry transcribed on portal)
  - 017 f.10r, 028 f.1r, 313 f.3r (contain bracketed/uncertain readings or editorial marks)
  - 067 (unclear canvas mapping for Note: page)

Licence: Italian Paleography website CC BY-NC-ND 4.0; facsimiles delivered by University
of Toronto Libraries IIIF. Raw images and references retained privately (publish_image=False).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import unicodedata

from bs4 import BeautifulSoup
from PIL import Image

STRATUM = "N420"
SOURCE = "it-newberry-ledgers-1340-1651"
PORTAL = "https://italian.newberry.t-pen.org"
DEFAULT_SRC_DIR = (
    pathlib.Path.home()
    / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-3-it-ledgers/src"
)
DEFAULT_STAGE_DIR = (
    pathlib.Path.home()
    / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-3-it-ledgers/staged"
)

# Tuple: (record_id, scan_id, heading_label, page_slug, shelfmark, city, date_str, doc_desc)
PAGES = [
    (
        "001", "IP_001_001", "f.1r:", "001-f1r",
        "Newberry Library VAULT Case MS 27 .1", "Florence", "1340–1387",
        "Memorial Book of Pepo degli Albizzi (opening invocation & ledger index, f.1r)",
    ),
    (
        "001", "IP_001_003", "f.35v:", "001-f35v",
        "Newberry Library VAULT Case MS 27 .1", "Florence", "1348–1350",
        "Memorial Book of Pepo degli Albizzi (1350 partnership copy, 1349 memo & 1348 Black Death mortality list, f.35v)",
    ),
    (
        "017", "IP_017_002", "f. 10v:", "017-f10v",
        "Newberry Library VAULT Case MS 5A 32", "Lucca", "1497–1567",
        "Register for Contracts and Purchases of the Orsucci Family (property entries, f.10v)",
    ),
    (
        "025", "IP_025_001", "f.1r:", "025-f1r",
        "Newberry Library VAULT folio Case MS 110", "Florence", "1501–1529",
        "Works Administration of Santa Maria degli Alberighi (opening invocation & title, f.1r)",
    ),
    (
        "025", "IP_025_002", "f.2r:", "025-f2r",
        "Newberry Library VAULT folio Case MS 110", "Florence", "1501",
        "Works Administration of Santa Maria degli Alberighi (debit/credit ledger entries, f.2r)",
    ),
    (
        "028", "IP_028_001", "f.1v:", "028-f1v",
        "Newberry Library VAULT Case MS 6A 75", "Venzone", "1522",
        "Mantiga Family Account Book (1522 property purchase/livello entry, f.1v)",
    ),
    (
        "028", "IP_028_003", "f.26v:", "028-f26v",
        "Newberry Library VAULT Case MS 6A 75", "Venzone", "1522–1587",
        "Mantiga Family Account Book (rental & lease ledger entries, f.26v)",
    ),
    (
        "031", "IP_031_001", "f. 1r:", "031-f1r",
        "Newberry Library VAULT Case MS 5A 46", "Barga", "1547–1580",
        "Memorial and Account Book of the Angelio Family (opening invocation & scope, f.1r)",
    ),
    (
        "062", "IP_062_001", "f. 1r:", "062-f1r",
        "Newberry Library VAULT Case MS 6A 54", "Barga", "1651",
        "Register of the Angelio Family's Affairs and Properties (campione title & index, f.1r)",
    ),
    (
        "313", "IP_313_002", "f. 25r:", "313-f25r",
        "University of Chicago Library MS 1083", "Umbria", "1516",
        "Account Book on the Management of a Landed Estate (1516 expenditure ledger, mercantesca, f.25r)",
    ),
    (
        "321", "IP_321_001", "f.1r:", "321-f1r",
        "UC Berkeley BANC MS UCB 54", "Florence", "1501–1542",
        "Account Book of Santa Maria degli Alberighi in Florence (opening invocation & structure, f.1r)",
    ),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    return sha256_bytes(path.read_bytes())


def extract_section(html_bytes: bytes, heading_label: str) -> str:
    """Extract clean, normalized plain text under an exact <h5> heading."""
    body = BeautifulSoup(html_bytes, "html.parser").select_one("div.markdown-body")
    if body is None:
        raise ValueError("Missing div.markdown-body in transcription HTML")
    matches = [h for h in body.find_all("h5", recursive=False) if h.get_text(strip=True) == heading_label]
    if len(matches) != 1:
        raise ValueError(f"Expected 1 heading {heading_label!r}, found {len(matches)}")
    heading = matches[0]
    lines: list[str] = []
    for sib in heading.next_siblings:
        if getattr(sib, "name", None) in ("h5", "hr", "div"):
            break
        if getattr(sib, "name", None) is None:
            continue
        for br in sib.find_all("br"):
            br.replace_with("\n")
        for raw_line in sib.get_text().splitlines():
            line = " ".join(raw_line.split())
            if line:
                lines.append(line)
    text = unicodedata.normalize("NFC", "\n".join(lines))
    if len(text) < 400:
        raise ValueError(f"Section {heading_label!r} unexpectedly short ({len(text)} chars)")
    for bad in ("[", "]", "?", "\ufffd"):
        if bad in text:
            raise ValueError(f"Unexpected uncertain/editorial marker {bad!r} in {heading_label!r}")
    return text


def build_stage(src_dir: pathlib.Path, stage_dir: pathlib.Path) -> dict:
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    source_pairs: list[dict] = []
    manifest_rows: list[dict] = []
    total_chars = 0
    total_lines = 0

    for rec, scan_id, heading, slug, shelfmark, city, date_str, desc in PAGES:
        t_bytes = (src_dir / f"{rec}-transcription.html").read_bytes()
        text = extract_section(t_bytes, heading)
        manifest = json.loads((src_dir / f"{rec}-iiif.json").read_text(encoding="utf-8"))
        canvases = {c["label"]: c for c in manifest["sequences"][0]["canvases"]}
        resource = canvases[scan_id]["images"][0]["resource"]
        service = resource["service"]["@id"]
        if service.rsplit(":", 1)[-1] != scan_id:
            raise ValueError(f"Unexpected IIIF image service for {scan_id}: {service}")
        width_req = min(resource["width"], 1600)
        image_url = f"{service}/full/{width_req},/0/default.jpg"

        img_src = src_dir / f"{scan_id}.jpg"
        img_bytes = img_src.read_bytes()
        with Image.open(img_src) as im:
            width, height = im.size

        img_rel = f"pages/{SOURCE}__{slug}.jpg"
        txt_rel = f"pages/{SOURCE}__{slug}.txt"
        (stage_dir / img_rel).write_bytes(img_bytes)
        txt_bytes = (text + "\n").encode("utf-8")
        (stage_dir / txt_rel).write_bytes(txt_bytes)

        n_lines = len(text.splitlines())
        n_chars = len(text)
        total_lines += n_lines
        total_chars += n_chars

        img_sha = sha256_bytes(img_bytes)
        txt_sha = sha256_bytes(txt_bytes)
        ref_sha = sha256_bytes(t_bytes)

        source_pairs.append({
            "stratum": STRATUM,
            "source": SOURCE,
            "page_id": slug,
            "image_file": img_rel,
            "truth_file": txt_rel,
            "image_sha256": img_sha,
            "truth_sha256": txt_sha,
            "width": width,
            "height": height,
            "truth_chars": n_chars,
            "truth_lines": n_lines,
            "image_url": image_url,
            "reference_url": f"{PORTAL}/transcription/{rec}",
            "reference_source_sha256": ref_sha,
            "source_scan_id": scan_id,
            "source_shelfmark": shelfmark,
            "work_id": f"newberry-italian-paleography-{rec}",
        })

        manifest_rows.append({
            "stratum": STRATUM,
            "source": SOURCE,
            "page_id": slug,
            "image_file": img_rel,
            "truth_file": txt_rel,
            "image_sha256": img_sha,
            "truth_sha256": txt_sha,
            "width": width,
            "height": height,
            "truth_chars": n_chars,
            "truth_lines": n_lines,
            "image_url": image_url,
            "item_url": f"{PORTAL}/essay/{rec}",
            "reference_url": f"{PORTAL}/transcription/{rec}",
            "language": "Italian",
            "script": "Latn",
            "document_date": date_str,
            "era": "1340–1651 (late medieval & early modern Italian merchant ledgers, ricordanze & account books)",
            "era_bucket": "1500_1750",
            "kind": "14c–17c Italian merchant ricordanze, property registers & account books (mercantesca & mercantile cursive)",
            "document_type": desc,
            "publication_city": "Florence, Lucca, Venzone, Barga & Umbria",
            "publication_country": "Italy",
            "collection": "Newberry Library Italian Paleography (Newberry Library, Univ. of Chicago, UC Berkeley Bancroft)",
            "contamination": "Audited against CHURRO-DS cbeaba69; see N420-churro-audit.json.",
            "licence": "Italian Paleography website CC BY-NC-ND 4.0; facsimiles via University of Toronto Libraries IIIF. Raw images and references retained privately.",
            "licence_permits_images": False,
            "publish_image": False,
            "convention": (
                "Scholarly published diplomatic transcription from Newberry Library Italian Paleography "
                "(Unicode NFC), retaining original orthography, abbreviation expansions in parentheses, "
                "and line breaks. HTML styling and navigation omitted; only complete zero-uncertainty pages retained."
            ),
            "data_source": f"{PORTAL}/transcription/{rec} ({heading.rstrip(':')}) paired with {scan_id} ({shelfmark}).",
        })

    pairs_path = stage_dir / "source-pairs.jsonl"
    pairs_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in source_pairs) + "\n",
        encoding="utf-8",
    )
    mrows_path = stage_dir / "manifest_rows.jsonl"
    mrows_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in manifest_rows) + "\n",
        encoding="utf-8",
    )

    draw_sha = sha256_bytes(
        "\n".join(f"{r['page_id']}:{r['image_sha256']}:{r['truth_sha256']}" for r in source_pairs).encode("utf-8")
    )
    summary = {
        "stratum": STRATUM,
        "source": SOURCE,
        "pages": len(source_pairs),
        "total_chars": total_chars,
        "total_lines": total_lines,
        "draw_sha256": draw_sha,
        "source_pairs_sha256": sha256_file(pairs_path),
    }
    (stage_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return summary


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-dir", type=pathlib.Path, default=DEFAULT_SRC_DIR)
    ap.add_argument("--stage-dir", type=pathlib.Path, default=DEFAULT_STAGE_DIR)
    args = ap.parse_args()
    print(json.dumps(build_stage(args.src_dir, args.stage_dir), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
