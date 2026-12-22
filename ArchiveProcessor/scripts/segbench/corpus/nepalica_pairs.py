#!/usr/bin/env python3
"""Stage publisher-aligned Documenta Nepalica pages in a private directory.

The input TSV has columns catalogue, manifest, receipt, and page (the IIIF canvas suffix).
Path columns are relative to the TSV. The TSV selects witnesses after source
screening. HTML and scan files must match the background fetch receipt.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
import unicodedata
from urllib.parse import parse_qs, urlsplit
import xml.etree.ElementTree as ET

from bs4 import BeautifulSoup, Comment, NavigableString
from PIL import Image


DEVANAGARI_LETTER = re.compile(r"[\u0904-\u0939\u0958-\u0961]")
INCOMPLETE = (
    ".t-supplied, .t-in-supplied, .t-orig-supplied, .t-damage, "
    ".t-unclear, .tei-unclear, [class*='t-gap'], .t-zone-hc_TableZone"
)
APPARATUS = {
    "t-note-edt", "t-note-disp", "t-note-content", "t-anchor",
    "t-reg", "t-reg-hyph", "t-reg-punc", "t-reg-token", "t-corr",
}
ORIGINAL = {
    "tei-line", "tei-choice", "tei-foreign", "t-orig", "t-orig-punc", "t-orig-token",
    "t-sic", "t-space", "t-hspace", "t-w", "t-w-part", "t-add", "t-metamark",
    "t-pers", "t-place", "t-term",
}
OUTSIDE_LINE = {"t-head-edt", "t-vno", "t-vno2", "t-lno", "t-func"}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def line_text(node) -> str:
    if isinstance(node, Comment):
        return ""
    if isinstance(node, NavigableString):
        # The edition service indents the element tree. Original token
        # spacing is represented separately in its original-token branch.
        return re.sub(r"[^\S\n]*\n[^\S\n]*", "", str(node))
    classes = set(node.get("class", ()))
    if classes & APPARATUS:
        return ""
    if all(name.startswith(("t-ms-hc_", "t-anchor-hc_")) for name in classes) and classes:
        if node.get_text(strip=True):
            raise ValueError("unexpected text in semantic anchor")
        return ""
    if classes - ORIGINAL or node.name not in {"span", "div", "i", "b"}:
        raise ValueError("unrecognized publisher line markup")
    if "t-space" in classes:
        return " "
    if "t-metamark" in classes:
        if node.get("data-ana") != "hc:Hyphen hc:ProcessingContent":
            raise ValueError("ambiguous manuscript mark")
        return ""
    return "".join(line_text(child) for child in node.children)


def extract_reference(html: bytes, folio: str) -> str:
    doc = BeautifulSoup(html, "lxml")
    surfaces = doc.select(".textpart .t-surface")
    if len(surfaces) != 1 or surfaces[0].get("data-n") != folio:
        raise ValueError("expected one publisher surface with the canvas folio label")
    surface = surfaces[0]
    if surface.select_one(INCOMPLETE):
        raise ValueError("incomplete or tabular edition")
    zones = surface.select(".t-zone-hc_TextZone")
    if not zones or surface.select(".t-zone-hc_TextZone .t-zone-hc_TextZone, .tei-line .tei-line"):
        raise ValueError("nested or missing publisher zones")
    names = [zone.get("id", "") for zone in zones]
    if names.count("main_text") != 1 or any(
        name not in {"main_text", "invocatio", "addition", "seal"}
        and not re.fullmatch(r"space\d*", name) for name in names
    ):
        raise ValueError("ambiguous zones or missing body")
    for line in surface.select(".tei-line"):
        if not line.find_parent(class_="t-zone-hc_TextZone"):
            raise ValueError("line outside the publisher's text zones")
    for node in surface.find_all(string=True):
        if not node.strip() or isinstance(node, Comment):
            continue
        if not any(set(parent.get("class", ())) & (OUTSIDE_LINE | {"tei-line"})
                   for parent in node.parents if parent is not surface):
            raise ValueError("unclassified text outside a publisher line")
    for seal in surface.select(".t-zone-hc_TextZone#seal"):
        # The edition supplies a literal editorial placeholder for the
        # stamp. Keep the whole photograph and score manuscript writing.
        lines = seal.select(".tei-line")
        if len(lines) != 1 or lines[0].find(True) or lines[0].get_text(strip=True) != "[royal seal]":
            raise ValueError("seal has no recognized publisher placeholder")
        seal.decompose()
    text = [" ".join(line_text(line).split()) for line in surface.select(".tei-line")]
    if sum(bool(DEVANAGARI_LETTER.search(line)) for line in text) < 5:
        raise ValueError("too few original-script lines")
    if any(any("LATIN" in unicodedata.name(char, "") for char in line) for line in text):
        raise ValueError("Latin text in original-script layer")
    return unicodedata.normalize("NFC", "\n".join(line for line in text if line) + "\n")


def checked_file(receipt: Path, name: str) -> tuple[Path, dict]:
    files = json.loads(receipt.read_text(encoding="utf-8"))["files"]
    row, = [file for file in files if file["filename"] == name and file["status"] == "ok"]
    path = receipt.parent / name
    if sha256(path) != row["sha256"] or path.stat().st_size != row["bytes"]:
        raise ValueError(f"{name}: fetch receipt mismatch")
    return path, row


def catalogue_metadata(path: Path, witness: str) -> dict:
    item_url = f"https://digi.hadw-bw.de/view/{witness}"
    _, receipt_row = checked_file(path.parent / "fetch-result.json", path.name)
    endpoint = urlsplit(receipt_row["url"])
    query = parse_qs(endpoint.query, keep_blank_values=True, strict_parsing=True)
    first_page = {"verb": ["ListRecords"], "metadataPrefix": ["oai_dc"], "set": ["sammlung66"]}
    token = query.get("resumptionToken", [""])
    continuation = (query.keys() == {"verb", "resumptionToken"} and query["verb"] == ["ListRecords"]
                    and len(token) == 1 and re.fullmatch(r"metadataPrefix:oai_dc!set:sammlung66!start:[1-9]\d*", token[0]))
    if (endpoint.scheme, endpoint.netloc, endpoint.path, endpoint.fragment) != (
        "https", "digi.ub.uni-heidelberg.de", "/cgi-bin/digioai.cgi", ""
    ) or (query != first_page and not continuation):
        raise ValueError("unexpected Documenta Nepalica OAI endpoint")
    records = ET.parse(path).findall(".//{*}metadata/*")
    record, = [r for r in records
               if item_url in {node.text for node in r.findall("{*}identifier")}]
    languages = sorted({node.text for node in record.findall("{*}language")})
    if "ne" not in languages or set(languages) - {"ne", "sa"}:
        raise ValueError(f"{witness}: catalogue language is not Nepali with optional Sanskrit")
    if record.findtext("{*}type") != "Manuscript":
        raise ValueError(f"{witness}: catalogue type is not Manuscript")
    return {
        "item_url": item_url,
        "document_date": record.findtext("{*}issued"),
        "catalogue_languages": languages,
        "catalogue_sha256": receipt_row["sha256"],
        "catalogue_url": receipt_row["url"],
    }


def load_pair(tsv_dir: Path, selection: dict) -> tuple[Path, str, dict]:
    manifest = tsv_dir / selection["manifest"]
    receipt = tsv_dir / selection["receipt"]
    page = selection["page"]
    witness = manifest.stem
    metadata = catalogue_metadata(tsv_dir / selection["catalogue"], witness)
    _, manifest_row = checked_file(manifest.parent / "fetch-result.json", manifest.name)
    expected_base = f"https://digi.hadw-bw.de/view/iiif3/{witness}"
    document = json.loads(manifest.read_text(encoding="utf-8"))
    if document["id"] != expected_base + "/manifest" or manifest_row["url"] != document["id"]:
        raise ValueError(f"{witness}: unexpected IIIF manifest identifier")
    canvases = document["items"]
    canvas, = [item for item in canvases if item["id"] == expected_base + "/canvas/" + page]
    folio, = canvas["label"]["none"]
    if sum(folio in item["label"].get("none", []) for item in canvases) != 1:
        raise ValueError(f"{witness}: repeated folio across canvases")
    if not re.fullmatch(r"\d+[rv]", folio):
        raise ValueError(f"{witness}: canvas lacks an explicit folio side")
    annotations, = canvas["items"]
    painting, = annotations["items"]
    if painting["motivation"] != "painting" or painting["target"] != canvas["id"]:
        raise ValueError(f"{witness}: unexpected canvas annotation")
    service_url = painting["body"]["id"]
    image, image_row = checked_file(receipt, f"{witness}-{page}.jpg")
    raw, reference_row = checked_file(receipt, f"{witness}-{page}.html")
    if image_row["url"] not in {
        service_url, service_url.replace("/full/max/", "/full/!2400,2400/")
    }:
        raise ValueError(f"{witness}: image does not come from its IIIF canvas")
    endpoint = urlsplit(reference_row["url"])
    expected_target = f"diglit|sammlung66|{witness}|{page}|{folio}"
    if (endpoint.scheme, endpoint.netloc, endpoint.path) != (
        "https", "digi.ub.uni-heidelberg.de", "/editionService/text/page"
    ) or endpoint.fragment or parse_qs(endpoint.query, keep_blank_values=True, strict_parsing=True) != {
        "target": [expected_target], "format": ["text/html"], "lang": ["en"],
        "edition": ["nepalica"],
    }:
        raise ValueError(f"{witness}: wrong publisher edition request")
    reference = extract_reference(raw.read_bytes(), folio)
    with Image.open(image) as opened:
        opened.load()
        width, height = opened.size
    return image, reference, {
        **metadata,
        "source": witness,
        "page_id": f"{witness}-{folio}",
        "folio": folio,
        "canvas_url": canvas["id"],
        "image_url": image_row["url"],
        "reference_url": reference_row["url"],
        "manifest_sha256": sha256(manifest),
        "html_sha256": reference_row["sha256"],
        "image_sha256": image_row["sha256"],
        "truth_sha256": hashlib.sha256(reference.encode("utf-8")).hexdigest(),
        "width": width,
        "height": height,
    }


def stage(selection: Path, output: Path) -> None:
    with selection.open(newline="", encoding="utf-8") as source:
        pairs = [load_pair(selection.parent, row) for row in csv.DictReader(source, delimiter="\t")]
    if len(pairs) < 20:
        raise ValueError("the selection needs at least 20 independently paired pages")
    for field in ("page_id", "canvas_url", "image_sha256", "truth_sha256"):
        if len({row[field] for _, _, row in pairs}) != len(pairs):
            raise ValueError(f"duplicate {field}")
    if output.exists():
        raise FileExistsError(output)
    with TemporaryDirectory(dir=output.parent, prefix=".nepalica-") as temporary:
        pending = Path(temporary) / "draw"
        pending.mkdir(mode=0o700)
        pages = pending / "pages"
        pages.mkdir()
        for image, reference, row in pairs:
            stem = f"{row['source']}__{row['page_id']}"
            shutil.copyfile(image, pages / f"{stem}.jpg")
            (pages / f"{stem}.txt").write_text(reference, encoding="utf-8")
        with (pending / "source-pairs.jsonl").open("w", encoding="utf-8") as index:
            for _, _, row in pairs:
                index.write(json.dumps(row, ensure_ascii=False) + "\n")
        pending.rename(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("selection", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    stage(args.selection, args.output)


if __name__ == "__main__":
    main()
