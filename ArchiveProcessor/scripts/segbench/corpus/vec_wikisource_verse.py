#!/usr/bin/env python3
"""Stage Venetian verse pages from two validated Wikisource editions."""
from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path
from urllib.parse import parse_qs, unquote, urljoin, urlsplit

from bs4 import BeautifulSoup

import extension_manifest as ext

WIKI = "https://vec.wikisource.org"
BOOKS = {
    "barb": {
        "file": "Berto_Barbarani,_Giulieta_e_Romeo,_1905.pdf",
        "index_revision": "72692",
        "index_sha256": "508f8655ad88b540e3c122b5f4431d350a8f7b5aa8ee050a78004c182497723f",
        "thumb": "/wikipedia/commons/thumb/6/60/",
        "width": 960,
        "image_host": "upload.wikimedia.org",
        "fields": {
            "collection": "Berto Barbarani, Giulieta e Romeo, Milan, Luigi Ronchi, 1905",
            "document_date": "1905",
            "era": "1905",
            "item_url": "https://commons.wikimedia.org/wiki/Special:PermanentLink/1021192833",
        },
    },
    "alghe": {
        "file": "Alghe_della_laguna.djvu",
        "index_revision": "59175",
        "index_sha256": "ecdce902cec945d1e9ad3d81d18123e2f987349ecf244d663c9d81936510fe93",
        "thumb": "/wikipedia/commons/thumb/b/b8/",
        "width": 1280,
        "image_host": "thumb.wikimedia.org",
        "fields": {
            "collection": (
                "Francesco Dall'Ongaro, Alghe della laguna: rime vernacole, "
                "Nuova Antologia 2, Florence, 1866"
            ),
            "document_date": "1866",
            "era": "1866",
            "item_url": "https://commons.wikimedia.org/wiki/Special:PermanentLink/1045868883",
        },
    },
}
# (book, scan frame): revision, saved Page HTML and JPEG rendition.
PAGES = {
    ("barb", 18): (
        "72585",
        "d3326b21ab638644b2463dfa97d7bf0299d7e67b65207dc20e2f41f434ef3d61",
        "e467ebbaa2d9a81b36d8ed552b13f617fbdc58a6e087d696f3efaa14016200bd",
    ),
    ("barb", 19): (
        "72586",
        "e444cb94b415d1e4ae7abd9bae3592b6dfba4b8329ef34b1e4c29abac51a3469",
        "830af2d2c96e1f525ef940c51ca842db17c70d7305d740fbe2906a14f9d62a76",
    ),
    ("barb", 20): (
        "72587",
        "01b47ef465724532239844fe0337fbeb50cda0164a9f80e0fdbd2a4deeb35004",
        "c0b3f7c4a31492502557ee655dc127b17975d5fcbd0aaa25b2de8603a8eb85e4",
    ),
    ("barb", 21): (
        "72588",
        "ea96226a0d4ff9249de2a8ffdd49e0d3fe2180427918fbee87bc089df1e06b9d",
        "19e85e0d72db23d7c7e2a3242b82dbe31543fa8ee8c7de928c51ab1f3fad94f3",
    ),
    ("barb", 22): (
        "72589",
        "a6204f54a71a7280f4186ae93b450166a47f6e80b24044f8656a8e0d1613a536",
        "7f405bf44c61b0214e42e46e78fa10332efaa27d116fca24d020f5fd91234597",
    ),
    ("barb", 26): (
        "72595",
        "ece19d711a97556c81aed60f27febae01baf7e884741ec7ed16adfb6cb5c1c0e",
        "8b17eca04ef62465e12a1777350ae1255ecbfef51cf43a56307a88d32af35e91",
    ),
    ("barb", 27): (
        "72596",
        "aa7e3b213c1267259ab28bd38731d99caba71322d97572fb075c3aa91171edae",
        "9051900c448ec6badef788ca35988184b70068c5ae891b8c439f6f1ca290ae12",
    ),
    ("barb", 28): (
        "72597",
        "a48d9556f5cf6b71360ca206a37491d8411d826cacea8bc55ecaeb3c899a307c",
        "d06e76eb071215b00cba5acea4a7964983bd7d0750224b118916c8871e6362c1",
    ),
    ("barb", 29): (
        "72598",
        "fafcbd2b92e5cedde9ed8d17fc4ffcc80d284eeb1061104292744f2446169f16",
        "d8b74bf5e485044363a42fad61b2fd702d67c41ff1752493b387e3237d2d828a",
    ),
    ("barb", 30): (
        "72600",
        "40d8c35b6a6a9cceac64d6fedd720d4e94b535cc6b0143b203edd8a4de702020",
        "a32da08f8ae2a6711cf85d4ef900a8eb613eefa0025557c082ba28001c472ef9",
    ),
    ("barb", 31): (
        "72601",
        "91de3ec93e24895cfe9acabb7fe0a650eecf0a52392698f0d02b2cb6191101e4",
        "3038b78c1cb7aa09d98648c9f95bf843de3e1aa314379483e6ee21bafb04ec40",
    ),
    ("barb", 32): (
        "72605",
        "b3a1d631a7ca896b4c918908b28a661bc59d19250c049321990dde0cd517a3a8",
        "410fabfb7bcc34da6e97dd6de20583430c2b161a7adf5314cb76ed13290c7575",
    ),
    ("barb", 33): (
        "72608",
        "9116a95ae12bd9b547e6d6e2d118c108d506b3025228918c54067331f9152292",
        "2d35f3236ecd5199db97228f67eab852033ad85c7cf479bcfce668cfbef0e3c7",
    ),
    ("barb", 100): (
        "72680",
        "2dcf876e77bc827f8be533cf5134fea89dcb7b73b724b0e893594ce8fbc997b8",
        "e20228f03ff008a579a2ac3a80ed8526cf81fa7dc2c529f7d57765f2dbbc42b6",
    ),
    ("barb", 101): (
        "72681",
        "fdba69248a7e5201fc89690da671501159faa5ffb9d4bcc8932b2788b74f18dd",
        "ec657c848efc712087793bb9f12410123b8226fddc8ec2f79ec02f56324e1ad3",
    ),
    ("alghe", 5): (
        "61662",
        "481efc1a52775eb7fff2abdbe7984fdff5209b079e65e66e77b6d814e9aa98b8",
        "e21a5662672724083c5bd6d21ad5f1415450d8c1e45229598e4e0830d9f35a60",
    ),
    ("alghe", 6): (
        "61663",
        "9241970c7d6ec118963e91bdf500eb71cb2b5f50c6743ac6fec55a4b2c1d4898",
        "caa11c18ee0d27eb0dddb909a79d26865f4f03bc120736e441c5adab39f0a908",
    ),
    ("alghe", 7): (
        "61664",
        "14c2d4940e15a708c329b84984bb2b4243bb8e0c43069ab62053b0cba6e7d9cd",
        "88056bf469e71ef27447735ce39d357d66cc9ae80c1e402bcecfcdb8a2e36919",
    ),
    ("alghe", 8): (
        "61665",
        "67cc6ad10a5272e2e250d9bc31c85bb6583236a589da732dab526168a6efe207",
        "f180228b7983529468dc0576df931af2813ab350c2d725d2477b0243bbc1ced1",
    ),
    ("alghe", 9): (
        "61666",
        "4db9f2e943a3979697f6251b013d240d5c9f17bbfaa6a6174175c7427b49ea3e",
        "f436b82938c0ccb0a5b01e32478c090a6057661529f7225891abb97151a86bc5",
    ),
    ("alghe", 10): (
        "61653",
        "94171c6dbf005c3717ae8790931c5e547140e8faca711ff1fd2d4565b01586fb",
        "8a7b08767ac4095d87049b44966e539e17bb972ccecaf8abcc265a5e33055c8e",
    ),
    ("alghe", 11): (
        "61654",
        "c8031bbf289841ba42f2945d9e5a6141f06974f749444791dab9abd8e5cf4627",
        "b0155d14ed83ff36f609d3c8e06c4c98c56004d4ef701758bc50d17d5736ba1a",
    ),
    ("alghe", 12): (
        "61655",
        "1afa2a8b918293d008d37b5d7a65b2add30040eaa6e0d3f0e619ff917aab9483",
        "f3ceea2205a05e0349de5e708e92d0fc74139fc763e5b70b6d45ae02d7a1e86a",
    ),
    ("alghe", 13): (
        "61656",
        "08968496eb36fb8ea01ebc8c3a93fe354897b44941a19f8d0b0f731a102a4e8c",
        "e5baf77efb13e2e5ef509c2f7d95438fae47114af115f67c6b41bf2f7ac0c47e",
    ),
    ("alghe", 15): (
        "61658",
        "22510c85b36728f7b8f3f19d5c2c700a289eb179fb62ea0352a675d837fb6470",
        "ea5a67de432b7b5dd061202f11cb6a3383f8d77ab01776e804267d762762813b",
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


def extract_page(doc: BeautifulSoup, label: str) -> str:
    """Printed text in reading order; screen-only verse numbers are dropped."""
    text = doc.select_one(".pagetext .mw-parser-output[lang=vec]")
    if text is None or not doc.select_one(".prp-page-qualityheader.quality4"):
        raise ValueError(f"{label}: expected a validated Venetian page")
    for figure in text.select("figure"):
        if "fleuron" in str(figure.select_one("a[href]")).lower():
            figure.decompose()
    if text.select("figure, img, table"):
        raise ValueError(f"{label}: unsupported artwork or table")
    notes = [node.get_text() for node in text.select("ol.references .reference-text")]
    # html.parser nests the following verse inside <link>, so unwrap it rather than removing it.
    for node in text.select("link"):
        node.unwrap()
    for node in text.select("style, .numeroriga, ol.references"):
        node.decompose()
    markers = text.select("sup.reference")
    if len(markers) != len(notes):
        raise ValueError(f"{label}: footnote markers and notes differ")
    for marker in markers:
        marker.replace_with(marker.get_text().strip("[]"))
    for node in list(text.find_all(string=True)):
        node.replace_with(node.replace("\n", " "))
    for node in text.find_all("br"):
        node.replace_with("\n")
    for node in text.find_all(("p", "div")):
        node.insert_before("\n")
        node.append("\n")
    lines = [" ".join(line.split()) for line in text.get_text().split("\n")]
    lines += [f"{number} {' '.join(note.split())}" for number, note in enumerate(notes, 1)]
    truth = "\n".join(line for line in lines if line)
    if not truth or "\ufffd" in truth:
        raise ValueError(f"{label}: incomplete body")
    return truth


def stage(inputs: Path, output: Path, stratum: str) -> list[dict]:
    indexes = {}
    for book, spec in BOOKS.items():
        data = pinned(inputs / f"{book}-index.html", spec["index_sha256"])
        indexes[book] = BeautifulSoup(data, "html.parser")
        title, revision = permalink(indexes[book])
        if title.replace(" ", "_").split(":", 1)[-1] != spec["file"] or revision != spec["index_revision"]:
            raise ValueError(f"{book}: wrong Wikisource index revision")

    pages = []
    for (book, frame), (revision, html_sha, image_sha) in PAGES.items():
        spec, label = BOOKS[book], f"{book}{frame:03d}"
        suffix = f"{spec['file']}/{frame}"
        validated = [
            link for link in indexes[book].select("a.quality4[href]")
            if unquote(urlsplit(link["href"]).path).endswith(f":{suffix}")
        ]
        if not validated:
            raise ValueError(f"{label}: index does not list a validated page")
        doc = BeautifulSoup(pinned(inputs / f"{book}-{frame}.html", html_sha), "html.parser")
        title, page_revision = permalink(doc)
        if not title.replace(" ", "_").endswith(f":{suffix}") or page_revision != revision:
            raise ValueError(f"{label}: wrong Wikisource revision")
        image = doc.select_one(".prp-page-image img[src]")
        viewer = urlsplit(urljoin(WIKI, image["src"])) if image else None
        directory = f"{spec['thumb']}{spec['file']}/"
        if viewer is None or not unquote(viewer.path).startswith(f"{directory}page{frame}-"):
            raise ValueError(f"{label}: viewer points to a different scan")
        pages.append(ext.StagedPage(
            label,
            pinned(inputs / f"{book}-{frame}.jpg", image_sha),
            extract_page(doc, label),
            {
                **spec["fields"],
                "scan_frame": frame,
                "image_url": (
                    f"https://{spec['image_host']}{viewer.path.rsplit('/', 1)[0]}/"
                    f"page{frame}-{spec['width']}px-{viewer.path.rsplit('/', 2)[-2]}.jpg"
                ),
                "reference_url": f"{WIKI}/wiki/Special:PermanentLink/{revision}",
                "reference_html_sha256": html_sha,
                "reference_archive_url": f"{WIKI}/wiki/Special:PermanentLink/{spec['index_revision']}",
                "reference_archive_sha256": spec["index_sha256"],
            },
        ))

    return ext.stage_stratum(output, pages, fields={
        "stratum": stratum,
        "source": "vec-wikisource-verse-1866-1905",
        "track": "breadth",
        "language": "Venetian",
        "iso_639_3": "vec",
        "script": "Latn",
        "document_type": "printed vernacular verse",
        "kind": "Venetian and Veronese verse print",
        "licence": "Wikimedia Commons scans public domain. Venetian Wikisource text CC BY-SA 4.0.",
        "licence_permits_images": True,
        "convention": (
            "Publisher scan with original-spelling Venetian from the two-contributor validated "
            "Wikisource revision, one printed line per line, NFC. Footnote markers and printed "
            "footnotes are kept, markers without brackets. Running heads, folios, signature lines, "
            "ornaments and Wikisource's screen-only verse numbers are omitted. The draw excludes "
            "front matter, Italian prose and glossary pages, pages with lettered headpiece art, "
            "and one page whose transcribed footnotes are shorter than the printed ones."
        ),
        "contamination": (
            "Both editions are public on Venetian Wikisource and as Google Books scans; "
            "Barbarani's poem also has later editions and web reprints. General-reader "
            "pretraining exposure is unknown."
        ),
    }, image_checks={"min_side": 900, "portrait": True})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("stratum", help="Reserved N stratum ID")
    args = parser.parse_args()
    stage(args.inputs, args.output, args.stratum)
