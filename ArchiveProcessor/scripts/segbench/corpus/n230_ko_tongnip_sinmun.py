#!/usr/bin/env python3
"""Stage N230: 28 pages of the Korean Provisional Government's Shanghai
newspaper Tongnip sinmun (1919-1924), mixed Hangul and Hanja vertical print.

Truth is the article text the National Museum of Korean Contemporary History
publishes for each issue (served at nmkpg.go.kr), extracted by the fixed rules
below; nothing is authored, checked or corrected by an LLM or against the scans.
The text is human-typed but no editorial review is documented (Tier 2).

Draw: from the 202 issue dates listed by the archive, two evenly spaced sets of
dates; for draw i, the first of pages (i+k)%4+1 (k=0..3) with no advertisement,
notice or cartoon article. Front pages are dropped (the masthead price box is in
no article), as are pages with other than one image per article, more than five
illegible-character marks, or an unencoded-character stand-in (U+A718). A visual
screen only excluded pages: show-through from a neighbouring page, or a page
holding only the much-mirrored 1919 Declaration of Independence.

meta_dir holds art/<article id>.html and pages-raw/<image id>.jpg as fetched.
Run: uv run --with hypua2jamo==0.7 --with pillow python <this> meta_dir out_dir
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import re
import shutil
import unicodedata

from PIL import Image

import common as corpus

STRATUM = "N230"
SOURCE = "ko-tongnip-sinmun"
HOST = "https://www.nmkpg.go.kr/archives/item"

# image id: (article numbers in reading order, image SHA-256, truth SHA-256)
PAGES = {
    "19190920a_04": ("0270 0280 0290",
        "aa27b570fa8ec3ea036f9f117949df831c69d79d3fea3f8bd4b99535cee27b7e",
        "31651a65ac3d4c9f1d3606013134e2653447baac5b9c8f5aead8e988fe9b2196"),
    "19191004a_04": ("0270 0280 0290 0300 0310 0320",
        "9623a5f9e43c3ca3beaea01d4af27e47c4754ca1dc614d61f9236148ec7df1ab",
        "04adc756bfaa567a3b5d55c47d8ae1f39f77ef9373ca763c725415694e97e2a4"),
    "19191101a_04": ("0260 0270 0280 0290 0300 0310 0320",
        "d2b5f22a658c31d57f102cc88ba9ff38120011765d137105d87eb77bf158b750",
        "89ce2184d9f7489bf933e7d00601f327a192ab0238b9387bae9cdef4784fa392"),
    "19200113a_04": ("0170 0180 0190 0200 0210 0220 0230",
        "c300cb27c92371dedf222bfec6b57af515e267d019d734d87d6bc263c3c00721",
        "b2e2b5a83724877b7d4e3a741bddf649778bd99a96eab4f5fc60ec7e7d3448d3"),
    "19200207a_03": ("0080 0090 0100",
        "73073b97a763121567a6e98ecdbdb37034c579891af264ed102d459d97388429",
        "dcff43c7b78260c716e54ebb1d891bc2b05b92922f17a481ae71d5992b264fa6"),
    "19200401a_04": ("0210 0220 0230",
        "01caa7fc3bc2b819213ee9d623200c87043ab14b6657dfabcf559a50b2400a9d",
        "b0350c4718dd4d107d2d1e543d7cbe43464bc88a5d3a6dc02d2a7905c0f85cf3"),
    "19200413a_03": ("0150 0160 0170 0180 0190 0200",
        "01652e1195448b3aacdcdb904c10ba3f962c85522e79fecb6c1b916122cd0404",
        "0cd24221bc77b94257bef8f90a7fde367dc71abe5164b2655b4ab18b1f31ed72"),
    "19200420a_03": ("0160 0170 0180 0190 0200 0210 0220 0230 0240",
        "69d7382800d6417a33f99b6880bb3836ddbf7cfe1cad60a4ee8fcde198f052ea",
        "802ac0a4d1a561f2a8eecc956507435284e0ce3161bb19915565b65ae189697e"),
    "19200427a_02": ("0080 0090 0100 0110 0120 0130 0140 0150 0160 0170",
        "fd848665a4334bd2c1b0ed8cf7cb35de122b43d7ad4602bfbfd3b2c04d4d049c",
        "77d3d01970d39e10b453ae4087fca4ae78e63fdfc9ea8a6c60cfd950376902e1"),
    "19200506a_04": ("0180 0190 0200 0210 0220 0230 0240 0250 0260",
        "03493719ff8e88197df4e29505d0e4c376a3631cdefe17b45777fd575742c2a5",
        "53fc7084faf9142ee5e6e60e87f6b5604ba1987ea74df09b0c90d47005b76de6"),
    "19200518a_04": ("0230 0240 0250 0260",
        "ae839c3b8288ecf44ad9e6fc81bf5f360da20815442336c30ef6b31e23f41684",
        "8688c124ac49727b7ac6623c197ad8f28586a865ced7c7a667f8abafa5196962"),
    "19200624a_02": ("0040 0050 0060 0070 0080 0090 0100 0110 0140 0150 0120 0130 0160 0170 0190 0200 0180",
        "10e4cbddce8a09fe4201bace91c833403934d1005f2b1012d66c9b5a1e481768",
        "54d542137c479ff6346461a2b07a18fab55d39962f7a77527085a5aef6ba1eb6"),
    "19210531a_02": ("0050 0060 0070 0080 0090 0100 0110 0120 0130 0140 0150 0160 0170",
        "cf256d2814a741e219c6f5793fd01a2c817060fcf4b7b3ca6b89464d57190408",
        "d7b1c51570f58cafd22d28f02f50c1da1cd27fe4e593fb5ef6f46325d41aa387"),
    "19211014a_02": ("0050 0060 0070 0080 0090 0100 0110 0120 0130 0140 0150 0160",
        "dc2c28bcb65b2d2bacc87a70f7263266c289cd28ec1f1133ca4c18e2d14a5e3c",
        "35711185a1ec27ca6a99ff1fcf6d50aa2be6df2d7f6ce5ff9f3a3cbafa3e4503"),
    "19211111a_02": ("0080 0090 0100 0110 0120 0130 0140 0150 0160 0170 0180 0190 0200 0210 0220",
        "bfbaabeccd878fd8b82cc3cda764027c8e53eb0ffb10bf3811fe8d66457f0d12",
        "4327de47a21200b68d75915d54cae38f1884fcaeeba857779b3550a27f4cdf7c"),
    "19211206a_03": ("0220 0230 0240 0250",
        "f93b969d0a2847e36175f119423ab79f55195e6deb6c3b09b3379c89a105b9e4",
        "86d237b86be543b831dba8a485fad6f96bf2ec11d7484f0eddb1794c597a7e2b"),
    "19220220a_03": ("0110 0120 0130 0140 0150 0160 0170 0180 0190",
        "4528bf1b05623c2745de306d35e5355171aa05a6b3ff65539a632f3655dcb456",
        "f4f6b8f959b0862999e956e64f24e62222843f3d09a476afb4da4d7cc9cf7492"),
    "19220415a_04": ("0200 0210 0220",
        "02883bc44ccc99715de2a02244e85d044a596e74b218c0b0d94c3a30fdf59edb",
        "79e8aa358d659fc7670332edec8fa536f4e5bced5bce2840c825e380d00c0db9"),
    "19220701a_03": ("0120 0130 0140 0160 0170 0180 0190 0200 0150 0210 0220 0230 0240 0250 0260 0270 0280 0290 0300 0310",
        "10bfc7bafc09c9ccebc5d5fc00d17aa741c54c1df7c91830dcefa02c2e76b070",
        "5634a6d67e3a32a9f91af48fb3e2684fd496652d8775837b3819790f60007ad8"),
    "19220722a_02": ("0070 0080 0090",
        "9b082bd7ac50a089f166a55772252b4502647254415ea5f4855f6537ef3ccde6",
        "c1716fcb319475a18c4ff875d752ab625cbb0c2bd468827588a5bb738f33b1c4"),
    "19220822a_03": ("0120 0130 0140 0150 0160 0170 0180 0190",
        "2a00e4ff981fbad7abc550be5e80f786afe6fad2c060e936ee6f1eaec57aa80f",
        "980f375968b0a12a547e473258b966117c94b3a029364de1691de4b82495f6cd"),
    "19220920a_02": ("0050 0060 0070 0090 0080 0100 0110 0120 0130 0140",
        "3577a74f1e3ba7d3b4153085273876839c081690ccde0313eecd07faf6be85ca",
        "81197bf8d618fc9e8af30e85ca9bb8c0c0c16a97b4016c96275d38cfc9bef763"),
    "19221030a_03": ("0160 0170 0180 0200 0190 0210 0220 0230 0240 0250 0260 0270 0280 0290",
        "079b5aa5fcadf30b65dcd344678dd74ea0c12509276411f78894ed22e4bfffc5",
        "82c974c3f71a13c6ff5d93345fbdfceadecf2857c5c5b9511243be31d63410c1"),
    "19221130a_03": ("0170 0180 0190 0200 0210 0220 0230 0240 0250",
        "ec8f649a667a6dd13c5aa5b9e5ea31466ac429a94485fd517c41c055b3c1392a",
        "309c2d364e71f9112a064b343fcc38733d7cfb80bb9be26ce84303df744fb7e1"),
    "19230307a_03": ("0220 0230 0240 0250 0260",
        "9a461fde1aa2c87448715655f811b98ed40eedd3ca48d1ec070814254e2e6d9f",
        "2f38a5ddab20d36d2ea209c7d0227a69bf873d5f460c1c5b4a5b0441b5a76f84"),
    "19230502a_02": ("0080 0090 0100 0110 0120 0130 0140 0150 0160 0170 0180 0190 0200 0210 0220",
        "2721eceaf376ee02ab7369193c64def72741af2491e3f4d8139c5f694b841e51",
        "38b2193d76aac9536f3620a46e29dc1521930d278a39e982b1d8d1a0c538eaea"),
    "19240531a_04": ("0250 0260 0270 0280 0290 0300 0310 0320 0330 0340 0350 0360",
        "f3a785db4c5e51ef2a1dcaf09314b6a792423582d5ce1cc839ce62ff272097ac",
        "aea26af833835283e4183ee3664d48d4e69a96b84aad1393fa9e627e0fa4f53f"),
    "19241129a_04": ("0310 0320 0330 0340",
        "fd90aad2ca10e2477cc446d1b2feccaf2e684b024843ef6009e64b05c0b9ae2f",
        "de37a9669126b3e280cbe5896fb22ce39d84db9d05addb9116df3d71f38654c1"),
}

LICENCE = (
    "Text and page image published by the National Museum of Korean Contemporary "
    "History; museum copyright asserted, no open licence seen. Used as a sealed "
    "extension holdout for scholarly benchmarking (publish_image: false)."
)

CONVENTION = (
    "One whole newspaper page. Articles by printed horizontal band from the top, "
    "and within a band in the archive's article order; each article is its title "
    "then its paragraphs. Masthead and running head are not transcribed. Old "
    "Hangul stored as Hanyang private-use codes is mapped to conjoining jamo "
    "(hypua2jamo 0.7). The typist's bracketed corrections after misprints and the "
    "mark for an illegible character are kept as served. NFC."
)

CONTAMINATION = (
    "The article text is public at the museum's sites and Korean historical "
    "newspaper text is used in open language-model corpora, so model exposure "
    "cannot be excluded. CHURRO-DS precheck: no Korean records."
)

BLOCK = re.compile(r'<h2>((?:(?!</h2>).)*)</h2>\s*((?:<p class="desc">(?:(?!</p>).)*</p>\s*)+)', re.S)


def article_text(path: Path) -> str:
    found = BLOCK.findall(path.read_text(encoding="utf-8"))
    if len(found) != 1:
        raise ValueError(f"{path.name}: expected one article block, found {len(found)}")
    title, body = found[0]
    return "\n".join([title] + re.findall(r'<p class="desc">((?:(?!</p>).)*)</p>', body, re.S))


def page_truth(raw: str) -> str:
    from hypua2jamo import translate

    lines = (line.strip() for line in raw.replace("﻿", "").splitlines())
    text = unicodedata.normalize("NFC", translate("\n".join(line for line in lines if line)))
    if re.search(r"[<>&-]", text):
        raise ValueError("leftover markup or private-use character")
    return text


def stage(meta_dir: Path, out_dir: Path) -> None:
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for image_id, (numbers, image_pin, truth_pin) in sorted(PAGES.items()):
        day, page = image_id.split("a_")
        iso = f"{day[:4]}-{day[4:6]}-{day[6:]}"
        level = f"drsh_{day[:4]}_{day[4:6]}_{day[6:]}"
        articles = [f"{level}_a{n}" for n in numbers.split()]
        truth = page_truth("\n".join(article_text(meta_dir / "art" / f"{a}.html") for a in articles))
        data = (truth + "\n").encode("utf-8")
        source_image = meta_dir / "pages-raw" / f"{image_id}.jpg"
        if hashlib.sha256(data).hexdigest() != truth_pin or corpus.sha256(source_image) != image_pin:
            raise ValueError(f"{image_id}: pinned hash mismatch")
        image = pages_dir / f"{SOURCE}__{image_id}.jpg"
        text = pages_dir / f"{SOURCE}__{image_id}.txt"
        shutil.copyfile(source_image, image)
        text.write_bytes(data)
        with Image.open(image) as im:
            width, height = im.size
            im.load()
        rows.append({
            "stratum": STRATUM,
            "track": "breadth",
            "source": SOURCE,
            "page_id": image_id,
            "source_page": int(page),
            "source_reference": " ".join(articles),
            "source_metadata_sha256": truth_pin,
            "collection": "Tongnip sinmun (Shanghai), National Museum of Korean Contemporary History",
            "language": "Korean",
            "script": "Hang+Hani",
            "era": "1919-1924",
            "document_date": iso,
            "document_type": "print",
            "publication_city": "Shanghai",
            "publication_country": "China",
            "kind": "Korean exile newspaper, vertical mixed Hangul-Hanja letterpress",
            "item_url": f"{HOST}/level/list.do?levelId={level}",
            "image_url": f"{HOST}/file/viewImage.json?levelId={articles[0]}&imageId={image_id}",
            "reference_url": f"{HOST}/level/view.do?levelId={articles[0]}",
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
