#!/usr/bin/env python3
"""Stage 24 HaZefirah newspaper pages (Hebrew, 1874 and 1887) from the OmiLab PAGE deposit.

Source: github.com/omilab/historical_press, " hazfirahGT2htr+.zip". Truth is every non-empty PAGE line
in the published ReadingOrder. No text is changed beyond NFC. The four complete issues are drawn; the
two-page 8 July 1874 fragment and the unidentified Pg001_150-Pg008_150 pages are left out.
"""
import argparse
import io
from pathlib import Path
import re
import tempfile
import unicodedata
import zipfile

from PIL import Image

import common as corpus
from extract_pagexml import parse_xml_file

ZIP_SHA256 = "775e77227cbd46099487d3294d8cfd449ced7c8b6eeb7865ba41f053fe1b0ea8"
ZIP_URL = "https://raw.githubusercontent.com/omilab/historical_press/master/%20hazfirahGT2htr%2B.zip"
SOURCE = "omilab-hazefirah-gt"
ISSUES = ("1874-07-15", "1874-07-22", "1887-01-02", "1887-01-03")
PAGE_XML = re.compile(r"/page/021-HZF-(\d{4}-\d{2}-\d{2})-\d{3}-\d+-\d+\.xml$")
PAGES = 24


def stage(stratum: str, archive: Path, out_dir: Path) -> None:
    if corpus.sha256(archive) != ZIP_SHA256:
        raise ValueError("ZIP does not match the pinned SHA-256")
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    with zipfile.ZipFile(archive) as z, tempfile.TemporaryDirectory() as tmp:
        members = sorted(n for n in z.namelist()
                         if (m := PAGE_XML.search(n)) and m.group(1) in ISSUES and "__MACOSX" not in n)
        if len(members) != PAGES:
            raise ValueError(f"expected {PAGES} PAGE files, found {len(members)}")
        for idx, member in enumerate(members, 1):
            pid = Path(member).stem
            date = PAGE_XML.search(member).group(1)
            xml = Path(tmp) / f"{pid}.xml"
            xml.write_bytes(z.read(member))
            parsed = parse_xml_file(xml)
            truth = unicodedata.normalize("NFC", "\n".join(parsed["lines"]))
            data = z.read(f"{member.rsplit('/page/', 1)[0]}/{pid}.png")
            with Image.open(io.BytesIO(data)) as im:
                width, height = im.size
            if (width, height) != (parsed["width"], parsed["height"]):
                raise ValueError(f"{pid}: image size differs from the PAGE record")
            image = pages_dir / f"{SOURCE}__{pid}.png"
            image.write_bytes(data)
            text = pages_dir / f"{SOURCE}__{pid}.txt"
            text.write_bytes((truth + "\n").encode("utf-8"))
            rows.append({
                "stratum": stratum,
                "track": "depth",
                "source": SOURCE,
                "page_id": pid,
                "source_page": idx,
                "source_reference": f"{member} in zip sha256 {ZIP_SHA256}",
                "source_metadata_sha256": corpus.sha256(xml),
                "collection": "OmiLab Historical Press transcriptions of HaZefirah (National Library of Israel scans)",
                "language": "Hebrew",
                "script": "Hebr",
                "era": "1874-1887",
                "document_date": date,
                "document_type": "multi-column newspaper page",
                # One value per deposit: the manifest rejects differing places for one source work.
                "publication_city": "Berlin (1874); Warsaw (1887)",
                "publication_country": "Germany (1874); Russian Empire, now Poland (1887)",
                "kind": "Haskalah Hebrew newspaper page",
                "licence": "No licence stated by the deposit; the 1874 and 1887 newspaper itself is out of copyright.",
                "convention": "OmiLab PAGE transcription, printed lines in the published region reading order; "
                              "German and Polish lines, mastheads and no-break spaces kept as published. NFC.",
                "item_url": ZIP_URL,
                "image_url": ZIP_URL,
                "reference_url": ZIP_URL,
                "licence_permits_images": False,
                "publish_image": False,
                "contamination": "Public on GitHub since 2019. The deposit trained Transkribus historical Hebrew "
                                 "print models (OmiLab, DiJeSt), so exclude those from this stratum. HeOCR also "
                                 "uses HaZefirah pages for external evaluation. CHURRO-DS audit run at freeze.",
                "width": width,
                "height": height,
                "truth_lines": len(truth.splitlines()),
                "truth_chars": len(truth),
                "image_sha256": corpus.sha256(image),
                "truth_sha256": corpus.sha256(text),
            })
    corpus.write_jsonl(out_dir / "source-pairs.jsonl", rows)
    print(f"Staged {len(rows)} pages, {sum(r['truth_chars'] for r in rows)} chars -> {out_dir}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("stratum")
    ap.add_argument("archive", type=Path, help="the pinned hazfirahGT2htr+ ZIP")
    ap.add_argument("out_dir", type=Path)
    args = ap.parse_args()
    stage(args.stratum, args.archive, args.out_dir)


if __name__ == "__main__":
    main()
