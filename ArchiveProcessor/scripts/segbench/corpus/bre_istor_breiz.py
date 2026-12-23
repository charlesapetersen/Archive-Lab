#!/usr/bin/env python3
"""Stage Breton pages from the 1893 Istor Breiz Wikisource edition."""
from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path
from urllib.parse import parse_qs, unquote, urljoin, urlsplit

from bs4 import BeautifulSoup, NavigableString

import extension_manifest as ext

FILE = "Anna_Vezmeur_-_Istor_Breiz,_1893.djvu"
INDEX = "Meneger_Anna_Vezmeur_-_Istor_Breiz__1893.djvu"
INDEX_REVISION = "193475"
COMMONS_RECORD = "https://commons.wikimedia.org/wiki/Special:PermanentLink/1054558866"
WIKI = "https://br.wikisource.org"
HEAD = (
    "float:left;margin:0;margin-right:0.3em;padding:0;text-indent:0;text-align:left",
    "float:right;margin:0;margin-left:0.3em;padding:0;text-indent:0;text-align:right",
    "margin:0;padding:0;text-indent:0;text-align:center",
    "clear:both",
)
INLINE = {"i", "b", "em", "strong", "br"}
# Each map entry pins the revision, saved Page HTML and original JPEG rendition.
INDEX_SHA256 = "913ff10869c5e7675d1e8d9d79edeeb8f846b09cb31fafa8f08cdb5a665426c8"
PAGES = {
    204: (
        "192923",
        "9e5e81fa5321464934366d30ced8e9920ffd40950298498b8d7f636da47ed474",
        "d9048ff14711725a537ff6e1e07d3dc323bd80e77e247a16c53e11296713d284",
    ),
    206: (
        "168402",
        "64d52ad00be985d54b4b2f7225e1b6cc84ac6b64a75b0c10a90846b70b133164",
        "0f3204db5ad8731049ebae8cb67d5b56f693e235ef8c0ff5a49c8552a4570fca",
    ),
    208: (
        "192926",
        "b6a917281025f43e0916a79c1c5ef8114bb306b27fea9a77cfe15de606479fcd",
        "64f4e0e8d3343c8203e325fc6269cd9b1d2c1c3480786e7d59bb2451e54f9c4b",
    ),
    238: (
        "192947",
        "12772fa33efe1424ffcaaca1036b51d0654af5b7e2b79663ec95755c0427fa72",
        "0431b39b5268a550596b85ad8e59a23e707883d957cf085dffe5cbaff45003d1",
    ),
    240: (
        "192949",
        "09a16ab75b5ed18d86f5c6475aa47ab6f53afcd469bcc3ab9c54f6514ec02da0",
        "79bd6485fbaf9a68bc1fcc3abae5b3ea718142cc6d9ad20a73ad6e34c8930246",
    ),
    242: (
        "168713",
        "d08290ea91b7c475ef2c153c635e74456c0b761f0ade1bdb32ab79fc3142e592",
        "4cc4f0017f595a5758e7ee664465f0abf672dff133d769ab7ad3b66550199cbd",
    ),
    244: (
        "192952",
        "2a369766dc62a1b2ddddb8aca20126c0e7beff0212fe84e22b18d8abaeca6828",
        "1ad8d28a01d6c94fcecf4af035bac2a9a0ef943469a1817ca0c39e291f8a70b1",
    ),
    250: (
        "168714",
        "fc02580897324822f60df5b2a287243238aabbd14ba9c06cad9ad9e3613fcc55",
        "d0531e1a8aa7888c5b6156c06a324d1a004cc2e0575f8f53e49bb22aae2cab23",
    ),
    252: (
        "192958",
        "e730e31e95a237edd117379ab77ae802e31861b9f495c551c06eae8417d1044c",
        "0d15e63a37ed83fe5a5ebc234d75f6aa4c77082a7b7b990dd6c29627eec1d72b",
    ),
    258: (
        "168715",
        "4c1ccd0e46d2816614723f0b9f54d4c0959e33dbb58834fc67bab683effdbd64",
        "f07a3b9b767bd472154d81da95e375a068e7822b273f89f7e7130b8756b6fbc8",
    ),
    260: (
        "168829",
        "e90ef9771230d9b58af5652225afc0632bec62978306111672a89fdb609b9c03",
        "d40ef41ea4cc2f3cb34ab1e5d94c8e83b2e7f50e3fbacf9847313d80616a82d1",
    ),
    276: (
        "192974",
        "dbf86caa9f14c85bfddee35d44804f20281a4bd2ab62969de1d523b3a80da3ea",
        "8a1d15cc16ec92b828d53251ad335ef71e01ad4056b4587eb62b70e8c9f2dd6f",
    ),
    278: (
        "192976",
        "ee7d274b77d4be490fc440753f6b4455a9e7da9953543f915a7adadf6ea567a9",
        "33084234ad1d926c2e1ecf29d6308a93851c6f561bbf7a64685b398a9d573af8",
    ),
    284: (
        "192980",
        "9edb410b95e3eb1a507df123cb98896211a8fad024531e60309d02377986a4f1",
        "44dfe27bc48ebacadf2bb15fef4c047e6604e2a6aa28a82e311c3001a19cc8dc",
    ),
    288: (
        "192984",
        "7543cec3b08eb9ae3007eee311fa0cbf2153b645d7d12efea7ef1071842e11e6",
        "2ca11f3e2597d0a9bffa0f3242b4e723b3d04923f267c1c1fe82957d0656b7c0",
    ),
    292: (
        "168673",
        "a9b6b1c86ec14a6613ecc46206149cf58cc87991aba801e27f62157726691190",
        "0fe345ad1b7e9ba3acf4ae6e10400870acb6db07d027eae71848fa1efa957328",
    ),
    294: (
        "168408",
        "9092e1be7feafffa28b95388a8098c295342c4bd03f1fb123fc4804a23cb0c83",
        "d9fefd5ee22d4a9c45edb621072f6c2779a9708d5a52c1367cfb75f892416064",
    ),
    310: (
        "168409",
        "e77cbcf176170dad4d2f8fea70bd8b900a5d1adf98135151e1cff56ae4aa9c89",
        "6e3d0d11620ad05bdf329870bdfd61afd107c08ab393c88b3cfaa62acaa02e7b",
    ),
    312: (
        "193000",
        "8df4f13539daa459c164eccf9c05cace3cdb283bb069e313f89847d66d4f8e4e",
        "176b30b81350d8520d4e36b04ff9ef6ecdefeae1cec9f432f90410be6b9ea05a",
    ),
    314: (
        "193002",
        "115b97fe2fca8ea0f0c778ea138df9292ba17f5e8f5764c2acc21ac1fd7af7c8",
        "2d8461e10609083b4750b329a3d1984c89381cbdbe1b1a4739853639e27f0d8b",
    ),
    316: (
        "193004",
        "c51a83f276507096874a94f78ad84cdf572f45ed4ad45ec2ecc60d7aeafb0a2a",
        "601067992779100a77813c65a069e03dc600625b0524487b66218133c89753d5",
    ),
    322: (
        "168411",
        "f2720aab38a81fd7bc1183e60e1827ae7826a47003820ad66bd21d8edbadf415",
        "51b9c37a5b18606f2fceff090c3db7a6bb224da3d18bc7e5bcba986bfe610162",
    ),
    324: (
        "193009",
        "6759fc085b5637343acc7531135b91e3144b099d43b252da6269cecdafa41c92",
        "080dce12cf558b827fa2f3d9ae8e7d5ae5a7a51fa20a1dd52165244de561df7b",
    ),
}


def pinned(path: Path, digest: str) -> bytes:
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"Unpinned publisher asset: {path.name}")
    return data


def permalink(doc: BeautifulSoup) -> tuple[str, str]:
    link = doc.select_one("#t-permalink a[href]")
    values = parse_qs(urlsplit(link["href"]).query) if link else {}
    return values.get("title", [""])[0], values.get("oldid", [""])[0]


def extract_page(doc: BeautifulSoup, page: int) -> str:
    text = doc.select_one(".pagetext .mw-parser-output[lang=br]")
    if text is None or not doc.select_one(".prp-page-qualityheader.quality4"):
        raise ValueError(f"Frame {page}: expected a validated Breton page")
    if any(isinstance(node, NavigableString) and node.strip() for node in text.children):
        raise ValueError(f"Frame {page}: text outside the expected blocks")
    children = text.find_all(recursive=False)
    header = tuple(node.get("style") for node in children[:4] if node.name == "div")
    if header != HEAD:
        raise ValueError(f"Frame {page}: running head template differs")
    paragraphs = children[4:]
    for node in paragraphs:
        if node.name != "p" or node.attrs or any(
            tag.name not in INLINE or tag.attrs for tag in node.find_all()
        ):
            raise ValueError(f"Frame {page}: unsupported body markup")
        for line_break in node.find_all("br"):
            line_break.replace_with(" ")
    truth = "\n".join(" ".join(node.get_text().split()) for node in paragraphs)
    if len(truth) < 500 or "\ufffd" in truth:
        raise ValueError(f"Frame {page}: incomplete body")
    return truth


def stage(inputs: Path, output: Path, stratum: str) -> list[dict]:
    index_bytes = pinned(inputs / INDEX, INDEX_SHA256)
    index = BeautifulSoup(index_bytes, "html.parser")
    if permalink(index) != (f"Meneger:{FILE}", INDEX_REVISION):
        raise ValueError("Wrong Wikisource index revision")

    pages = []
    for frame, (revision, html_sha, image_sha) in PAGES.items():
        title = f"Pajenn:{FILE}/{frame}"
        printed_page = frame - 1
        approved_labels = {
            link.get_text(strip=True)
            for link in index.select("a.quality4[href]")
            if unquote(urlsplit(link["href"]).path) == f"/wiki/{title}"
        }
        if approved_labels != {str(printed_page)}:
            raise ValueError(f"Frame {frame}: index has no validated printed-page join")

        page_bytes = pinned(inputs / str(frame), html_sha)
        doc = BeautifulSoup(page_bytes, "html.parser")
        if permalink(doc) != (title, revision):
            raise ValueError(f"Frame {frame}: wrong Wikisource revision")
        image = doc.select_one(".prp-page-image img[src]")
        scan_url = urlsplit(urljoin(WIKI, image["src"])) if image else None
        expected_path = f"/wikipedia/commons/thumb/7/7f/{FILE}/page{frame}-1280px-{FILE}.jpg"
        if scan_url is None or scan_url.hostname != "thumb.wikimedia.org" or unquote(scan_url.path) != expected_path:
            raise ValueError(f"Frame {frame}: viewer points to a different scan")

        pages.append(ext.StagedPage(
            f"f{frame:03d}",
            pinned(inputs / f"page{frame}.jpg", image_sha),
            extract_page(doc, frame),
            {
                "source_page": printed_page,
                "scan_frame": frame,
                "image_url": scan_url._replace(query="").geturl(),
                "reference_url": f"{WIKI}/wiki/Special:PermanentLink/{revision}",
                "reference_html_sha256": html_sha,
            },
        ))

    return ext.stage_stratum(output, pages, fields={
        "stratum": stratum,
        "source": "br-wikisource-istor-breiz-1893",
        "track": "breadth",
        "collection": "Anne Le Bastard de Mesmeur, Istor Breiz, Brest, Lefournier, 1893",
        "language": "Breton",
        "iso_639_3": "bre",
        "script": "Latn",
        "era": "1893",
        "document_date": "1893",
        "document_type": "printed regional history",
        "kind": "Breton historical prose print",
        "item_url": COMMONS_RECORD,
        "reference_archive_url": f"{WIKI}/wiki/Special:PermanentLink/{INDEX_REVISION}",
        "reference_archive_sha256": INDEX_SHA256,
        "licence": "Wikimedia Commons scans public domain. Breton Wikisource text CC BY-SA 4.0.",
        "licence_permits_images": True,
        "convention": (
            "Publisher scan with original-spelling Breton from the independently validated "
            "Wikisource revision. Body paragraphs in reading order, NFC and browser whitespace "
            "normalization. Omit the running head and folio. Keep historical orthography. "
            "The draw excludes facing French pages, annotated body markup and non-prose layouts."
        ),
        "contamination": (
            "Exactly this edition is available as facing Breton and French Wikisource texts. "
            "General-reader pretraining exposure is unknown. Hold Breton Prints 17th–19th "
            "Centuries and derivatives until their title-level training inventory is disjoint."
        ),
    }, image_checks={"min_side": 1000, "portrait": True})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("stratum", help="Reserved N stratum ID")
    args = parser.parse_args()
    stage(args.inputs, args.output, args.stratum)
