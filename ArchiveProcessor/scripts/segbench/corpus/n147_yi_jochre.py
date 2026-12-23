#!/usr/bin/env python3
"""Stage the pinned Jochre Eastern Yiddish 1900-1945 test-page selection."""
import argparse
from pathlib import Path
import unicodedata

import extension_manifest as ext

REVISION = "bd69b412947e03cca18fdd5c72826207946d777f"
DEPOSIT = "https://gitlab.com/jochre/corpora/jochre-yiddish-corpus"
SOURCE = "jochre-yiddish-test"
# Books whose archive.org imprint year is 1900-1945, without widely reprinted canonical authors.
PAGES = (
    "200162_0015 200162_0533 200163_0070 200317_0074 200921_0054 200921_0253 200930_0226 "
    "200936_0064 200936_0344 201807_0399 202227_0015 202227_0021 204062_0021 204062_0052 "
    "204192_0020 204192_0318 204198_0024 204198_0049 205556_0096 205846_0013 205846_0113 "
    "206029_0015 206708_0015 206708_0108 207376_0028 209678_0017 209678_0429 209754_0018 "
    "209754_0374 210868_0038 210868_0102 211294_0011 211294_0057 211294_0373 211759_0040 "
    "211759_0085 213609_0025 213609_0035 213618_0010 213618_0070"
).split()
CONVENTION = (
    "Whole printed page in right-to-left reading order, original Yiddish orthography: the publisher's "
    "unsimplified ALTO text export, unchanged."
)
CONTAMINATION = (
    "Related edition: these are the publisher's test pages, and its train split holds other pages of the "
    "same books. Exclude Jochre and every model trained on this deposit or these books. DiJeST exposure "
    "is unestablished. The Yiddish Book Center exposes machine OCR of the books."
)


def stage(test_dir: Path, output: Path):
    pages = []
    for stem in PAGES:
        book = stem.split("_")[0]
        (folder,) = test_dir.glob(f"nybc{book}-*")
        name = f"nybc{stem}"
        truth = (folder / f"{name}_alto4.txt").read_text(encoding="utf-8-sig").replace("\r\n", "\n")
        if sum("א" <= c <= "ת" for c in truth) < 400:
            raise ValueError(f"Missing substantial reference text for {name}")
        if any(unicodedata.category(c) in {"Co", "Cs"} or c == "�" for c in truth):
            raise ValueError(f"Unexpected character in {name}")
        url = f"{DEPOSIT}/-/blob/{REVISION}/test/{folder.name}/{name}_alto4.txt"
        pages.append(ext.StagedPage(
            name, (folder / f"{name}.png").read_bytes(), truth,
            {"item_url": f"https://archive.org/details/nybc{book}", "reference_url": url},
            suffix=".png",
        ))
    return ext.stage_stratum(output, pages, fields={
        "stratum": "N147",
        "source": SOURCE,
        "collection": "Jochre Yiddish corpus, Yiddish Book Center scans",
        "track": "breadth",
        "language": "Eastern Yiddish",
        "script": "Hebr",
        "era": "1908–1945",
        "document_date": "1908 / 1945 (imprints)",
        "document_type": "printed books",
        "kind": "Twentieth-century Eastern Yiddish book type",
        "licence": "Jochre Yiddish corpus, CC BY-NC-SA 4.0.",
        "licence_permits_images": False,
        "convention": CONVENTION,
        "contamination": CONTAMINATION,
        "source_revision": REVISION,
    }, image_checks={"min_side": 1000, "fmt": "PNG"}, normalize=None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("test_dir", type=Path, help="Extracted test/ directory at the pinned revision")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    stage(args.test_dir, args.output)
