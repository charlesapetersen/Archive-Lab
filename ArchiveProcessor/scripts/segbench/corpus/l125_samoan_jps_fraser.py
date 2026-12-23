#!/usr/bin/env python3
"""Stage L125: Samoan narrative and solo pages from John Fraser's JPS series, 1892-1900."""
import argparse
import re
import tempfile
import unicodedata
from pathlib import Path

from bs4 import BeautifulSoup

import common
from l99_rarotonga_jps_iro import extract_part_pages, render_pdf_page, sha256_bytes, sha256_file

STRATUM = "L125"
SOURCE = "jps-samoa-fraser"
WAYBACK = "https://web.archive.org/web/"
JPS = "http://www.jps.auckland.ac.nz/document//"
# name: (HTML sha256, Wayback URL, volume, year, PDF page minus printed page, printed pages)
PARTS = {
    "art-1-p164": ("34acd93a86b32990bc4d079e5a642532c5a69f94c9eb6c022134554d6f476caa",
                   WAYBACK + "20180210172438id_/" + JPS + "Volume_1_1892/Volume_1%2C_No._3%2C_1892/The_Samoan_story_of_creation%3A_a_tala%2C_p164-189/p1",
                   1, 1892, 0, [171, 172, 173, 174]),
    "art-6-p19": ("beac0f69f8dad0bc03dc2d3101d48cb9f878b60d4220ef0fbcf80a2620291140",
                  WAYBACK + "20120610153010id_/http://www.jps.auckland.ac.nz/document/Volume_6_1897/Volume_6,_No._1/Folk-songs_and_myths_from_Samoa,_by_John_Fraser,_p_19-36/p1",
                  6, 1897, 0, [20, 22, 24]),
    "art-6-p107": ("1c0a44bb5fb3967a546a29f2c95ac3ea67ebd0b81097de80eb9bbfb30b060a82",
                   WAYBACK + "20141104034400id_/http://www.jps.auckland.ac.nz:80/document/Volume_6_1897/Volume_6,_No._3/Folk-songs_and_myths_from_Samoa,_by_John_Fraser,_p_107-122/p1",
                   6, 1897, 2, [109]),
    "art-7-p15": ("492ac512743abdee576d7877cf10a00f230fce747239cd9a5b5eb4ff848a0752",
                  WAYBACK + "20160212142609id_/" + JPS + "Volume_7_1898/Volume_7%2C_No._1%2C_March_1898/Folk-songs_and_myths_from_Samoa%2C_by_John_Fraser%2C_p_15-29/p1",
                  7, 1898, 14, [26]),
    "art-9-p125": ("62034b37af54bba6a9c0703f6fe501f03c70364a88a71055559c6522ba5fbf4d",
                   WAYBACK + "20180209115359id_/" + JPS + "Volume_9_1900/Volume_9%2C_No._3%2C_September_1900/Folk-songs_and_myths_from_Samoa%2C_by_J._Fraser%2C_p_125-134/p1",
                   9, 1900, 14, [127, 129]),
}
PDF_SHA256 = {
    1: "573a0b3a3053dbbb11af4a4aff62868006d74f7ba4f5fc72ded557a319789fe1",
    6: "a2a564b3541bb80c022bc77649775ff6bf92bedafb6ce6895684edfad1c11da0",
    7: "3a22c365e194ba7374f0f3b620aa8c4aab6615dd6cdca6164f7ffde4e6c92b64",
    9: "aad83597bcdf37223dc5c860268af425f0e6dc1ef1873f74e3645ccc0c70a7d6",
}
NOTE_DIV = re.compile(r'<div id="(note\d+)" class="footnote">(.*?)</div>', re.S)
NOTE_REF = re.compile(r'<a id="note_ref\d+" href="#(note\d+)">.*?</a>', re.S)
PAGEBREAK = re.compile(r'<span class="pagebreak" id="n(\d+)">.*?</span>', re.S)


def plain(fragment: str) -> str:
    """Footnote body without its HTML-only numeric label."""
    soup = BeautifulSoup(fragment, "html.parser")
    label = soup.find("a")
    if label:
        label.decompose()
    text = unicodedata.normalize("NFC", soup.get_text()).replace(" ", " ")
    return re.sub(r"\s+", " ", text).strip()


def page_texts(html_path: Path) -> dict[int, str]:
    """Printed page text; in-text footnote markers dropped, that page's footnotes appended."""
    raw = html_path.read_text(encoding="utf-8")
    notes = {m.group(1): plain(m.group(2)) for m in NOTE_DIV.finditer(raw)}
    body = NOTE_DIV.sub("", raw)
    parts = PAGEBREAK.split(body)
    refs = {int(parts[i]): NOTE_REF.findall(parts[i + 1]) for i in range(1, len(parts), 2)}
    with tempfile.TemporaryDirectory() as tmp:
        cleaned = Path(tmp) / "cleaned.html"
        cleaned.write_text(NOTE_REF.sub("", body), encoding="utf-8")
        pages = extract_part_pages(cleaned)
    return {page: "\n".join([text, *(notes[n] for n in refs.get(page, []))]) for page, text in pages.items()}


def stage(reference: Path, scans: Path, out: Path) -> None:
    pages_dir = out / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, (html_sha, url, volume, year, offset, printed) in PARTS.items():
        html = reference / f"{name}.html"
        pdf = scans / f"jps-v{volume}.pdf"
        if sha256_file(html) != html_sha or sha256_file(pdf) != PDF_SHA256[volume]:
            raise ValueError(f"pinned source mismatch: {name}")
        texts = page_texts(html)
        ia = f"journal-of-the-polynesian-society_{year}_{volume}"
        for page in printed:
            page_id = f"v{volume}-p{page}"
            image = pages_dir / f"{SOURCE}__{page_id}.png"
            width, height = render_pdf_page(pdf, page + offset, image)
            truth = texts[page] + "\n"
            image.with_suffix(".txt").write_text(truth, encoding="utf-8")
            rows.append({
                "stratum": STRATUM, "source": SOURCE, "page_id": page_id, "source_page": page,
                "source_metadata_sha256": html_sha,
                "collection": ("John Fraser, Samoan texts from The Samoan Story of Creation and Folk-songs and "
                               f"Myths from Samoa, Journal of the Polynesian Society vol. {volume} ({year}) "
                               "(University of Auckland JPS digital archive via Wayback Machine; "
                               f"Internet Archive scan {ia})"),
                "language": "Samoan", "script": "Latn", "era": "1892-1900",
                "kind": "printed Samoan prose and verse with margin line numbers",
                "item_url": f"https://archive.org/details/{ia}",
                "image_url": f"https://archive.org/download/{ia}/{ia}.pdf#page={page + offset}",
                "reference_url": url,
                "licence": ("Printed 1892-1900, public domain by age; manually keyed edition from the University "
                            "of Auckland JPS digital archive, held out and not republished"),
                "licence_permits_images": True, "publish_image": False,
                "convention": ("keyed edition text for the whole printed page, without running head; in-text "
                               "footnote markers omitted and footnote bodies appended; source apostrophes and "
                               "keying slips kept as published"),
                "contamination": "Public web text and scans; training exposure cannot be excluded",
                "width": width, "height": height,
                "image_sha256": sha256_file(image),
                "truth_sha256": sha256_bytes(truth.encode("utf-8")),
                "truth_chars": len(truth), "truth_lines": truth.count("\n"),
            })
    common.write_jsonl(out / "source-pairs.jsonl", rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--scans", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    stage(args.reference, args.scans, args.out)


if __name__ == "__main__":
    main()
