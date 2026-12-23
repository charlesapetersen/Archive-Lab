"""Stage the pinned Kaytetye and English manuscript draw from Nyingarn."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import unicodedata
from urllib.parse import urlsplit, urlunsplit
import xml.etree.ElementTree as ET

from PIL import Image

from common import write_jsonl

STRATUM = "L124"
SOURCE = "nyingarn-kaytetye-ross-1997-1998"
ITEM = "ANRossDefinitions9798"
API = f"https://repository.nyingarn.net/api/repository/item/{ITEM}"
XHTML = "{http://www.w3.org/1999/xhtml}"
# Resource number: (published transcription SHA-256, scan SHA-256).
PAGE_PINS = {
    '001': ('c0d543a6ab605fe9d04bd7b048853cf1a6484fdf44e4323771d8c85e6bace93b',
            'b733393adf1d3cea82cf614622ce6c2d965a1a787b8b6ab6f46f4cc39e0ae1b2'),
    '011': ('83e1e07b177efb41855ed5a5743d4a466e6c3b0741a681fb8357085c107c4a40',
            'beb8119666e5ba9dc5bfd00a4b0b51ec00551fee3975111939a8db850d11223f'),
    '013': ('bc436197fd78c7958943b7727d50a9b5e5eddbadf1b9bac486196f7bd25bea4c',
            '5f73ef1ee3ead627ab6dfaf4182e6d34c08b5d8d96a4bcd84665892f92b93e62'),
    '015': ('95b21bfcc8fc056df0c4021a79983bb5845ba7d60b4d8eefc4165d9ac709f278',
            '88e26f54ede0fd6cc40f6f9b243d830816c148ac74695bd1a8ec1a158929de6a'),
    '017': ('f2f9a154a0562ce504de01c862fe6181eb0fa50155f2851301649a09107e5fe5',
            '1329b35ecbacf4cc779a0fd480adc69129438db204b3f40a05cb23257c78247f'),
    '018': ('ddd26c8e33a1fcf06d401b1fde3c50517b6804a7943352515bd1e6fa7af0adc9',
            'eb701a4c59f8fed6ba0eba963d212045cc60b7b599cc5755a82c29408ca99e32'),
    '030': ('eff894988435169ddc3f13520e7830128886b0976bcda8700921e15aae28e853',
            '5260514cf7bcf58b3bd2f4a8e1301d0cc9cb60bedbf41b0e577743a7f81fdf1a'),
    '037': ('a5f404e67730242f9eb703bb844bf1952184f15f6e9ebe21ce0540fbaed2ea7a',
            'fed1fde641a0dde56e46fc11544027162eeedf9cb378b127b9c5ba5c37c080dd'),
    '038': ('97179536cda99c4c7fb4dbfdb7132381ffc6ba4df54142fb0db1659cfee2d873',
            '1dfde8aeb3436ed2deda575d165e9e36eefb3e55bf32018efc1060c3f2340171'),
    '041': ('538829301f4ae8f6d9d0a1755bc46ea0732e7a10887765e8a01b66477cc74508',
            '6cc5143bbed7952e11842cc80bcf8695d810f83135eace57fa55a8698118f58a'),
    '050': ('5614ed1c610ad41350a74be5b34a75bfd2175acc0837ba74c130b3e6be353c58',
            '88ca16509d15c67838745d52af2d0e03d4f8d7e1e3dd6887ee49268cc107af9a'),
    '052': ('0f31bd0f19e94a7ebc166cfd5c6ef4cf4e3623d75615ada12d83529b8d0587cb',
            '239283634ebf51a597de643325bd9625053c8aa2c9b9639daaecb8cd4106b0d3'),
    '053': ('f1ebe7cf62b7ff448e31361ab39447b9446eedac6413a56ff301c5cbd38da4a9',
            'fe7de0563486d00ce6e193ec970009526ed0a4f24b2e203a822ad425348c8b76'),
    '056': ('9a2ab14c77248c33b4d8a7523ceab52e59c9e138b25c51affba5156183f8d594',
            'c0f93a9bafd426e669208472653294aea3af8ec28042eafddc68ae4bd0d02e13'),
    '057': ('365de8cd88709e1eca0da80be67c2a8fa861c8038899ec27c6d3ca0c8d47e90b',
            '301c4cb260eecff62b798c8ff160acaf62e604243d0f071c0f54744f3122786f'),
    '062': ('2d080b8dff3b0ab5ffab075144526e9a6c6bec6e2950d79964556ba5371917e8',
            'bdfd769c82c8a526c4af87484e4dfce11e5bf1d888e8356d19251190192bee70'),
    '063': ('34dbb5b5c893ce8f5859e90cee0ff506962e5e4c1eb4503ead0e696b15e0732f',
            '624ac6546563660f98f17869a6f82664d897d6ac44d1c4a746715ff545376f90'),
    '066': ('9fa19a8c50dd598c0a8e78b47b455211c7dec887a863e159669fc6c1c173dd3e',
            'd6e3cbd60d1873a3e8168c7103fd47e43ef18f01f69a3040c80cb91642a33b6e'),
    '067': ('ff42c202a22b37b5493307788c899d6e89c624fd019dc7d92a24882682ae7bdd',
            'c049c462d77cdf7dbb970dd51d53241bf0f2cfe452440a76395acd15ba129255'),
}


def extract_lines(document: str) -> str:
    """Keep the publisher's line sequence and wording, ignoring styling."""
    root = ET.fromstring(document)
    layout = ("tei", "tei-column-group", "tei-column", "tei-surface")
    for label in layout:
        if root.tag != XHTML + "div" or root.get("class") != label:
            raise ValueError(f"unexpected layout, expected {label}")
        if (root.text or "").strip():
            raise ValueError(f"unexpected text outside published lines in {label}")
        if label != layout[-1]:
            if len(root) != 1 or (root[0].tail or "").strip():
                raise ValueError(f"unexpected columns in {label}")
            root = root[0]

    lines = []
    for line in root:
        if line.tag != XHTML + "div" or line.get("class") != "tei-line" or (line.tail or "").strip():
            raise ValueError("unexpected content between published lines")
        for element in line:
            if element.tag == XHTML + "br" and not (element.text or "").strip() and not len(element):
                continue
            if (element.tag == XHTML + "span"
                    and element.get("class") == "tei-hi rend-underline" and not len(element)):
                continue
            raise ValueError("unsupported inline markup in published line")
        lines.append(unicodedata.normalize("NFC", " ".join("".join(line.itertext()).split())))
    if sum(bool(line) for line in lines) < 6:
        raise ValueError("expected at least six published manuscript lines")
    return "\n".join(lines).rstrip("\n") + "\n"


def stage(records: Path, images: Path, output: Path) -> None:
    pages = output / "pages"
    pages.mkdir(parents=True)
    rows = []
    for number, (document_sha, image_sha) in PAGE_PINS.items():
        resource = f"{ITEM}-{number}"
        data = json.loads((records / f"{resource}.json").read_text(encoding="utf-8"))
        document = data["document"]
        if hashlib.sha256(document.encode()).hexdigest() != document_sha:
            raise ValueError(f"{resource}: published transcription differs from the pinned edition")

        url = urlsplit(data["imageUrl"])
        if (url.scheme, url.netloc, Path(url.path).name) != (
            "https", "files.nyingarn.net", f"{resource}.webp"
        ):
            raise ValueError(f"{resource}: the repository no longer pairs this scan")
        image_url = urlunsplit((url.scheme, url.netloc, url.path, "", ""))
        page_id = f"p{number}"
        filename = f"{SOURCE}__{page_id}.webp"
        image = images / f"{resource}.webp"
        if not image.is_file():
            image = images / filename
        if hashlib.sha256(image.read_bytes()).hexdigest() != image_sha:
            raise ValueError(f"{resource}: scan differs from the pinned edition")
        with Image.open(image) as opened:
            width, height = opened.size
            opened.verify()

        target = pages / filename
        shutil.copyfile(image, target)
        truth = extract_lines(document)
        truth_bytes = truth.encode("utf-8")
        target.with_suffix(".txt").write_bytes(truth_bytes)
        rows.append({
            "stratum": STRATUM,
            "source": SOURCE,
            "page_id": page_id,
            "source_page": int(number),
            "doc_xml_sha256": document_sha,
            "collection": "Kaytetye plant and animal definitions written by Alison Nangala Ross, 1997–1998",
            "language": "Kaytetye / English",
            "script": "Latn",
            "era": "1997–1998",
            "kind": "Photocopied handwritten plant and animal definitions",
            "item_url": API,
            "image_url": image_url,
            "reference_url": f"{API}/{resource}",
            "licence": "In copyright. Nyingarn OpenAccess, subject to its Conditions of Access. Private scholarly research only.",
            "licence_permits_images": False,
            "publish_image": False,
            "convention": "Read published manuscript lines in order, including original Kaytetye and English. Keep historical spelling and punctuation. Exclude visual styling.",
            "contamination": "The Nyingarn paired edition is public. The edited dictionary and the community site's modernized selection may expose some wording.",
            "width": width,
            "height": height,
            "image_sha256": image_sha,
            "truth_sha256": hashlib.sha256(truth_bytes).hexdigest(),
            "truth_chars": len(truth.rstrip("\n")),
            "truth_lines": len(truth.splitlines()),
        })
    write_jsonl(output / "source-pairs.jsonl", rows)
    print(f"{len(rows)} pages, {sum(row['truth_chars'] for row in rows)} characters")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--records", required=True, type=Path)
    parser.add_argument("--images", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    stage(args.records, args.images, args.out)
