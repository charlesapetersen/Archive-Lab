#!/usr/bin/env python3
"""Stage pinned NBKM 693 JPEGs with the LMU Pop Punčov Sbornik (1796) diplomatic Cyrillic text."""
from __future__ import annotations

import argparse
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
import re
import unicodedata

import extension_manifest as ext


SITE = "https://www.punco.slavistik.lmu.de/"
ABOUT_URL = "https://www.punco.slavistik.lmu.de/about.html"
CHAPTER_URL = "https://www.punco.slavistik.lmu.de/chapter_view.php?chapter={chapter}&cyr=1"

CHAPTER_HTML_SHA256 = {
    "001": "9ffd19d761d10a787dbe22697e4abc40c8834e0a651532e917a1ba011440dc8d",
    "003": "0ca65ec406c37dc71efd63588829d772c498bc412385f2fe400af973b9ca1635",
    "005": "958f23af054cefea5c0712249da9df40f61927883d335e28137a28b8f506099d",
    "006": "d46c5d957526bf9fd7e8b39c38bade6f9d9be8b501d1f75999e88cbbc2358277",
    "007": "7fb99301c0a897417d371e8f81a5827efb96dbcd0bf12dfadbf46031e5537a74",
    "008": "8d4ffda8c7b6135c0ae541f0862d9650a662eab8855ebd152602d35fd7b4e08c",
    "009": "b1f65e0c4df88695d85f318b902b48afd61bb480efba2ba0a7229c4fadf1a0d3",
    "010": "fcd5f774af3e850d1d6793573fc542a73a0ab477ab05925b345b86fa80353a9d",
    "011": "27678585dc68160eb5e6a9e2e35ae5dc1f5da1adebd96cc3b96564623ad3442c",
    "012": "c3fd8583589aa5e248027db0c889707ad4b932ef9daa8c858443fa3a011f5c67",
    "013": "025047a9d7155df2cf6cacad5aec2ece7be944a2215c2c40b46249f2bd793642",
    "014": "a119492fd25c7df71662226f69c6730a87ad1f0a45e71c32b1e23978a2d4490e",
}

# 19 spotless, undamaged, editorial-marker-free pages across 12 chapters of NBKM 693 (1796).
# Excluded: pages with editorial lacunae/brackets, chapter-opening `===` headpieces
# (SR000026, SR000036, SR000039, SR000047), Latin homoglyphs other than U+0061, and
# funnel-colophon page SR000034 (last 2 lines omitted from the edition's HTML line table).
SCANS = {
    "SR000018.JPG": ("001", "cda20b97597c89e519fd5426271cec05f325d10212a8e4ac6f89528c9ffb3180", "https://digilib.nationallibrary.bg/SLR_DOCS/SR000004/SR000018.JPG"),
    "SR000027.JPG": ("003", "53c00a3cd1592be0960bb72266572d30a4adfb123ec949db6d806086bd4721e3", "https://digilib.nationallibrary.bg/SLR_DOCS/SR000004/SR000027.JPG"),
    "SR000037.JPG": ("005", "222e9f7ed5c318c79281c4017286195d54d38807b72de6e541b3ca1daddaf991", "https://digilib.nationallibrary.bg/SLR_DOCS/SR000004/SR000037.JPG"),
    "SR000040.JPG": ("006", "2b419ac63c37b6225e49d9ec7ff33695bcaca02b7cdf11ac6b25ba143cf7f534", "https://digilib.nationallibrary.bg/SLR_DOCS/SR000004/SR000040.JPG"),
    "SR000048.JPG": ("007", "e29c8c2d588dcc75152b1c5c500995f60a82d7bf592159562dd26b39cbd83f6d", "https://digilib.nationallibrary.bg/SLR_DOCS/SR000004/SR000048.JPG"),
    "SR000056.JPG": ("008", "31285589a5b3cff90c11d37c6c48a546ce0318f11310c7fbc9c0e07965053b76", "https://digilib.nationallibrary.bg/SLR_DOCS/SR000004/SR000056.JPG"),
    "SR000057.JPG": ("008", "33d80a4218441b7fb4c5072b3f94e907986bdfdfe94e8c75717c407c1af1ccc6", "https://digilib.nationallibrary.bg/SLR_DOCS/SR000004/SR000057.JPG"),
    "SR000062.JPG": ("009", "6573587678fcba82fcdb075e3a3b8cda21a9dc462b9aa001334c8fbac9268477", "https://digilib.nationallibrary.bg/SLR_DOCS/SR000004/SR000062.JPG"),
    "SR000063.JPG": ("009", "93e409e3fbfdc87a5d6154696411a186411594aac4925c8f9701f346c60ecffe", "https://digilib.nationallibrary.bg/SLR_DOCS/SR000004/SR000063.JPG"),
    "SR000066.JPG": ("010", "9f4a196e883c821763be9eee379b5639f5734f142a5cc340d34c504ea573255b", "https://digilib.nationallibrary.bg/SLR_DOCS/SR000004/SR000066.JPG"),
    "SR000067.JPG": ("010", "dcab3c8336c204566ae7c55d1c448597d605d1c2d27596163ecdfc1402f2dd15", "https://digilib.nationallibrary.bg/SLR_DOCS/SR000004/SR000067.JPG"),
    "SR000080.JPG": ("011", "2a242e8f6eddf3e142554a14dc06f2ddd658639dfdd45de873ca8bd5d6a96d91", "https://digilib.nationallibrary.bg/SLR_DOCS/SR000004/SR000080.JPG"),
    "SR000081.JPG": ("011", "4a93ee353648d9e9bce067d7f90af0019ff85fcde2de12926ac0880ab79e792f", "https://digilib.nationallibrary.bg/SLR_DOCS/SR000004/SR000081.JPG"),
    "SR000088.JPG": ("012", "3685e773709690fe2cdc352780b0f7b1551ea91d329c27e075990f13b3f56e48", "https://digilib.nationallibrary.bg/SLR_DOCS/SR000004/SR000088.JPG"),
    "SR000089.JPG": ("012", "3f089bd55d4b7ef0074e06929479a15d4a22bf2d17f36823fc3269c564880ecb", "https://digilib.nationallibrary.bg/SLR_DOCS/SR000004/SR000089.JPG"),
    "SR000092.JPG": ("013", "b91d760ac8387610ca979fc5f2d236a2ed87549e55084fec41924de6c08ad2e7", "https://digilib.nationallibrary.bg/SLR_DOCS/SR000004/SR000092.JPG"),
    "SR000093.JPG": ("013", "053332014d1d60b40d5b74e5df7f6b080bf40d8c96a44b07476cb490641056a6", "https://digilib.nationallibrary.bg/SLR_DOCS/SR000004/SR000093.JPG"),
    "SR000115.JPG": ("014", "da0497db753fcf62f3f97d9de80452f82ac701338971652f8ec28923a9260364", "https://digilib.nationallibrary.bg/SLR_DOCS/SR000004/SR000115.JPG"),
    "SR000116.JPG": ("014", "5dea9cf64c8893f5e510b5c969b73b4b5b60faa77fbe598231470cafb6876a99", "https://digilib.nationallibrary.bg/SLR_DOCS/SR000004/SR000116.JPG"),
}

FACSIMILE_SPLIT = re.compile(r"<img alt=facsimile src=([^>]+)>")
DISALLOWED_MARKUP = re.compile(r"[()\[\]{}<>*=#+_/|~@$%^&\\]|\.\.\.")


class _PageLineParser(HTMLParser):
    """Extract original Cyrillic lines while dropping tooltip `ext` and word-boundary `helper` spans."""

    def __init__(self) -> None:
        super().__init__()
        self.in_td = False
        self.skip_depth = 0
        self.helper_depth = 0
        self.row: list[str] = []
        self.rows: list[tuple[int, str]] = []
        self.cur_text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        cls = (dict(attrs).get("class") or "").split()
        if self.skip_depth > 0:
            if tag == "span":
                self.skip_depth += 1
            return
        if self.helper_depth > 0:
            if tag == "span":
                self.helper_depth += 1
            return
        if tag == "span" and "ext" in cls:
            self.skip_depth = 1
            return
        if tag == "span" and "helper" in cls:
            self.helper_depth = 1
            return
        if tag == "tr":
            self.row = []
        elif tag == "td":
            self.in_td = True
            self.cur_text = []

    def handle_endtag(self, tag: str) -> None:
        if self.skip_depth > 0:
            if tag == "span":
                self.skip_depth -= 1
            return
        if self.helper_depth > 0:
            if tag == "span":
                self.helper_depth -= 1
            return
        if tag == "td" and self.in_td:
            self.in_td = False
            self.row.append("".join(self.cur_text).strip())
        elif tag == "tr" and self.row:
            if len(self.row) == 2 and re.match(r"^\d+:$", self.row[0]):
                self.rows.append((int(self.row[0][:-1]), re.sub(r"\s+", " ", self.row[1])))
            self.row = []

    def handle_data(self, data: str) -> None:
        if self.skip_depth == 0 and self.helper_depth == 0 and self.in_td:
            self.cur_text.append(data)


def parse_chapter_pages(raw_html: str) -> dict[str, str]:
    """Return {scan_filename: normalized_cyrillic_text} for each facsimile page in a chapter."""
    parts = FACSIMILE_SPLIT.split(raw_html)
    out: dict[str, str] = {}
    for i in range(1, len(parts), 2):
        fname = parts[i].strip().rsplit("/", 1)[-1]
        parser = _PageLineParser()
        parser.feed(parts[i + 1])
        if not parser.rows:
            continue
        lines = [txt for _, txt in parser.rows if txt]
        raw_text = "\n".join(lines)
        # Map the edition's Latin 'a' (U+0061) homoglyph on accented vowels to Cyrillic 'а' (U+0430).
        out[fname] = unicodedata.normalize("NFC", raw_text.replace("\u0061", "\u0430"))
    return out


def validate_page_text(label: str, text: str) -> str:
    if not text.strip():
        raise ValueError(f"{label}: extracted empty body text")
    if DISALLOWED_MARKUP.search(text):
        raise ValueError(f"{label}: unexpected editorial markup or punctuation")
    for ch in text:
        if (
            "LATIN" in unicodedata.name(ch, "")
            or ord(ch) == 0x036F
            or ch == "\ufffd"
            or unicodedata.category(ch) == "Co"
        ):
            raise ValueError(f"{label}: unexpected character U+{ord(ch):04X} ({unicodedata.name(ch, '?')})")
    return text


def stage(input_dir: Path, output_dir: Path) -> list[dict]:
    chapter_pages: dict[str, dict[str, str]] = {}
    for ch, expected_sha in CHAPTER_HTML_SHA256.items():
        hp = input_dir / "html" / f"chapter_{ch}.html"
        raw = hp.read_bytes()
        if sha256(raw).hexdigest() != expected_sha:
            raise ValueError(f"chapter_{ch}.html differs from the pinned download")
        chapter_pages[ch] = parse_chapter_pages(raw.decode("utf-8"))

    staged = []
    for fname, (ch, expected_sha, img_url) in SCANS.items():
        if fname not in chapter_pages[ch]:
            raise ValueError(f"Missing page {fname} in chapter {ch}")
        truth = validate_page_text(fname, chapter_pages[ch][fname])
        image = (input_dir / "pages" / fname).read_bytes()
        if sha256(image).hexdigest() != expected_sha:
            raise ValueError(f"{fname}: NBKM JPEG differs from the pinned download")
        page_id = fname.removesuffix(".JPG").lower()
        staged.append(ext.StagedPage(
            page_id,
            image,
            truth,
            {
                "chapter": ch,
                "scan_filename": fname,
                "image_url": img_url,
                "chapter_url": CHAPTER_URL.format(chapter=ch),
            },
        ))

    return ext.stage_stratum(output_dir, staged, fields={
        "stratum": "N133",
        "source": "nbkm-lmu-pop-punco",
        "collection": "Pop Punčov Sbornik (1796), NBKM Ms. 693 (National Library of Bulgaria, Sofia)",
        "track": "breadth",
        "language": "Bulgarian",
        "script": "Cyrl",
        "era": "1796",
        "document_date": "1796",
        "document_type": "manuscript miscellany (folk damaskin)",
        "kind": "18th-century Bulgarian vernacular Cyrillic manuscript",
        "item_url": SITE,
        "reference_url": ABOUT_URL,
        "licence": (
            "Digital edition CC BY-SA 4.0 (Šimko, Mihova, Winistörfer, Escher eds. 2021, "
            "UZH/LMU). Facsimiles provided by National Library 'St. St. Cyril and Methodius' "
            "in Sofia (digilib.nationallibrary.bg). Kept strictly private for evaluation."
        ),
        "licence_permits_images": False,
        "convention": (
            "Diplomatic original Cyrillic transcription (cyr=1) in manuscript line order, "
            "preserving Church Slavonic/18th-c. Bulgarian diacritics (titlo, paerčik, psili, "
            "acute/grave accents). Excludes running titles, folio numbers, bottom catchwords, "
            "tooltip morphological annotations (ext spans), and word-boundary helpers "
            "(helper spans). Edition homoglyph Latin 'a' (U+0061) on accented vowels is "
            "mapped to Cyrillic 'а' (U+0430) and NFC-normalized."
        ),
        "contamination": (
            "Public LMU digital edition and NBKM scans with unknown opaque pretraining exposure. "
            "Exclude any reader known to have trained on NBKM 693 or Pop Punčov Sbornik."
        ),
    }, image_checks={"min_side": 550, "portrait": True})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_dir", type=Path, help="Staged html/ and pages/")
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    stage(args.input_dir, args.output_dir)


if __name__ == "__main__":
    main()
