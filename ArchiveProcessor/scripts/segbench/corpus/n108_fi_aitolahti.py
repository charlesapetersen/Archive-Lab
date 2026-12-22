#!/usr/bin/env python3
"""Stage handwritten Finnish legal prose from the SKS digital edition of Codex Aitolahti."""
from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import extension_manifest as ext

EDITION = "https://editiot.finlit.fi/exist/apps/codex-aitolahti/Aitolahti.xml"
TRANSCRIPT = "https://editiot.finlit.fi/exist/apps/codex-aitolahti/api/document/Aitolahti.xml"
IMAGE_ROOT = "https://editiot.finlit.fi/kuvat/"
TRANSCRIPT_SHA256 = "bc64d015806cb9d905d0e98f52c7d14e6bf3fdcbbe533adc0bf287090c5d305f"
PAGE_COUNT = 40


def diplomatic_body(page: ET.Element) -> str:
    """Read verified paragraph lines while omitting the edition's navigation and foliation."""
    namespace = "{http://www.tei-c.org/ns/1.0}"
    lines = []
    if (page.text or "").strip():
        raise ValueError("Unexpected direct text in a page division")
    for child in page:
        if (child.tail or "").strip():
            raise ValueError("Unexpected text after a page child")
        if child.tag == namespace + "p":
            if (child.text or "").strip() or any(
                line.tag != namespace + "l" or len(line) or not (line.text or "").strip()
                or (line.tail or "").strip() for line in child
            ):
                raise ValueError("Unexpected text or markup outside plain body lines")
            lines.extend(line.text.strip() for line in child)
        elif child.tag == namespace + "head" or (
            child.tag == namespace + "fw" and child.get("type") == "footer"
        ):
            if any(node.tag not in {namespace + "span", namespace + "del"} or len(node) for node in child):
                raise ValueError("Unexpected markup in navigation or running foliation")
        else:
            raise ValueError(f"Unexpected page child {child.tag}")
    if not 28 <= len(lines) <= 40:
        raise ValueError("Expected 28–40 plain body lines")
    return "\n".join(lines)


def selected_pages(transcript: Path) -> list[tuple[str, str, str]]:
    published = transcript.read_bytes()
    if sha256(published).hexdigest() != TRANSCRIPT_SHA256:
        raise ValueError("Unexpected bytes for SKS's Aitolahti TEI edition")

    body = ET.fromstring(published).find(".//{*}body")
    if body is None:
        raise ValueError("Expected a TEI text body")

    # Bind a page only to a marker in the same chapter. If the page ends the
    # chapter, a marker opening the next chapter proves the leaf ends there.
    eligible = []
    for i, chapter in enumerate(body):
        following = list(body[i + 1])[:1] if i + 1 < len(body) else []
        nodes = list(chapter) + following
        for marker, page, next_marker in zip(nodes, nodes[1:], nodes[2:]):
            folio = marker.get("n", "")
            filename = marker.get("facs", "")
            if not (
                marker.tag.endswith("}pb")
                and re.fullmatch(r"[0-9]+[rv]", folio)
                and re.fullmatch(r"2209_0082733_[0-9]{3}_f\.jpg", filename)
                and page.tag.endswith("}div")
                and page.get("type") == "page"
                and next_marker.tag.endswith("}pb")
            ):
                continue
            lines = page.findall(".//{*}l")
            if not 28 <= len(lines) <= 40:
                continue
            if any(len(line) or not (line.text or "").strip() or (line.tail or "").strip() for line in lines):
                continue
            if any(node.get("type") != "footer" for node in page.findall("./{*}fw")):
                continue
            eligible.append((folio, filename, page))

    if len(eligible) != 117 or any(len({row[i] for row in eligible}) != 117 for i in (0, 1)):
        raise ValueError("Expected 117 distinct numbered folio sides and scan names")
    last = len(eligible) - 1
    draw = [eligible[round(i * last / (PAGE_COUNT - 1))] for i in range(PAGE_COUNT)]
    return [(folio, filename, diplomatic_body(page)) for folio, filename, page in draw]


def stage(transcript: Path, scans: Path, output: Path) -> list[dict]:
    pages = [
        ext.StagedPage(
            f"f{folio}",
            (scans / filename).read_bytes(),
            text,
            {
                "source_page": folio,
                "image_url": IMAGE_ROOT + filename,
                "reference_url": TRANSCRIPT,
                "reference_edition_sha256": TRANSCRIPT_SHA256,
            },
        )
        for folio, filename, text in selected_pages(transcript)
    ]
    return ext.stage_stratum(output, pages, fields={
        "stratum": "N108",
        "source": "sks-codex-aitolahti",
        "collection": "Codex Aitolahti (SKS.82733), Finnish translation of Christopher's Land Law",
        "track": "breadth",
        "language": "Finnish",
        "script": "Latn",
        "era": "1640s",
        "document_date": "1640s",
        "document_type": "legal manuscript",
        "kind": "Early modern Finnish administrative book hand",
        "item_url": EDITION,
        "licence": "Finnish Literature Society digital edition, CC BY 4.0, images and transcription. Evaluation only.",
        "licence_permits_images": False,
        "convention": (
            "Harri Uusitalo's published diplomatic body lines in TEI order. "
            "Editorial headings, running foliation and other apparatus are outside the score target. "
            "Select pages whose lines have no inline markup. Trim line edges and apply NFC."
        ),
        "contamination": (
            "The SKS edition and Uusitalo's dissertation make this transcription public. "
            "Opaque pretraining exposure is unknown. Exclude any reader trained on the same facsimiles "
            "or diplomatic witness. Exclude the National Archives of Finland Multicentury PP-OCRv6 "
            "and Multicentury TrOCR models until title-level training inventories establish separation. "
            "The pinned CHURRO-DS audit is recorded alongside the draw."
        ),
    }, image_checks={"min_side": 800, "portrait": True})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("transcript", type=Path, help="Pinned Aitolahti TEI edition from SKS")
    parser.add_argument("scans", type=Path, help="Publisher JPEGs named by the edition")
    parser.add_argument("output", type=Path, help="Private staging directory")
    args = parser.parse_args()
    stage(args.transcript, args.scans, args.output)


if __name__ == "__main__":
    main()
