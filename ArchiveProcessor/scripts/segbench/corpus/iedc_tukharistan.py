#!/usr/bin/env python3
"""Stage the pinned Invisible East edition and folio photos of the Tukharistan Papers."""

from __future__ import annotations

import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from PIL import Image

import extension_manifest as ext

SITE = "https://www.invisible-east.org"
CATALOGUE = "https://khalilicollections.org/portfolio/arabic-documents-from-early-islamic-khurasan/"
CONVENTION = (
    "Use the published Arabic scholarly reading in folio row order. Select whole records whose text "
    "contains no Leiden marks, punctuation, or non-Arabic letters. Omit decorative tatweel "
    "and normalize nonbreaking spaces and NFC. Keep the published word division and letter identities "
    "in a sparsely dotted hand. Exclude impressions on attached seals from the reference."
)
# IEDC ID, Khalili DOC number, SHA-256 of the publisher HTML and the unaltered folio JPEG.
DRAW = (
    (28, 26,
     "74c7c8ea2dc765520d54a8d8929ea44ececbdb21db149eed26fc3f7aae24cb3c",
     "b6a47d435041b4a415be583d1f1edcf5bb6cbed7807b44811383547dcec6377c"),
    (29, 18,
     "0b4186728b26c8fbd4ea030fec6278ff3e81b07c226bc0ab12ddb312aa7a6fe6",
     "7efaaa59e47b877172a6b5660eecb5805e3f20bd9fc4f248d1d52b0f346c911f"),
    (30, 43,
     "614348c2376a49c78155fe3f9c4bb8c8fc56d7091449fd3441cf55054e02b441",
     "b946d0364c283b804898feb0adf92d2f72b820a7cf6085218ad027f2bfd07e93"),
    (32, 13,
     "4e499dbc8bf0f93c156cf84364a484f31999c3dd80f7c3602a78985bb9ea69f6",
     "217d9454e1655954497d862779c2677516a7921a3b85cbff9b18b3ab28800982"),
    (33, 23,
     "64a1fe08d2781ef3c7fc77f4d6157ad341b7de559dfabada0728fcb419181e82",
     "eb034921a53a9ba000b82b74d053b43f4415b5a11199767c35e29812ff5cb0d9"),
    (35, 47,
     "622bbc27196af50ead656003476eab2b2cb3046b2292a6486cd281e20f198a99",
     "6fecea70a522d1e76f423366d05303b5bd5f2dd94d273d2f60cce0df76b26c73"),
    (36, 15,
     "a66aefc2a2f3f45a03c9a0262587d736837e7268dffc66fe3e20597083bd4e07",
     "4f5c964237cc43efc8d2c53854cb77965f8dbf261263329c6a28eb6c388572d2"),
    (37, 42,
     "3741d372045a1f3fca9cc83034957c9311f08e4a33f35b670a9cb7b9bf62926b",
     "e4a153350401831f388f0c189b7d0e97155e179505caa1f102736d556f921544"),
    (38, 30,
     "3dbb716dd04a0049e05fb6411c5ca6ef8ea706963d89572f0510f609fd809e0e",
     "9ad8d31cf8dd92df5ea281fe987ea0ad52ca6f73fc59b22ac1736014b3aeb728"),
    (40, 24,
     "b243ef4b2d5354ba3556eacbfba284b42f2737ed50ccbd3aa2885fdbb2bf061a",
     "16e12e8d81e760b9f1f6c00f3bcaf47642756deb0cefabbac63c47d261636adc"),
    (46, 12,
     "03d4813e875b0eaabd7dd03a23e8f99c79e395163fe7e4fc54c0085cdd5d1e91",
     "2a69c36945522e6ee7902f4116492c7a9b860f99bc0cec2b3ab5063ff1908200"),
    (48, 34,
     "f88a53cad3d4a952d1f00d428e20ca1af41b1e876f785ec4ed22801115225bcf",
     "e726f355714fd71c4c1516c887dd4e295976ae2770c6507538c3a36ed4e7be48"),
    (49, 16,
     "381a1c8bb9ab007d355e1c9a4a95b8acd9109b8ef33b9c51a2b8f659b393ab19",
     "fd78eaad5abae1695aefafe0e3bd1daeb79be486d157fe5381890337f5649ac8"),
    (50, 14,
     "5f977e63fa6f11400676a4a5ca1c7ee4f48e1306e3ed937c2f263582a01f1d93",
     "d144edc18f20bfa6ebcab22005f62d4a32572fb88e9a385430acaf2f85803d56"),
    (52, 31,
     "f5f48f40bd60d18d7bcdbf8fad0ad6493d8ef9d494c430648c1958343a72ee2f",
     "68d8fd0d0e6e718f76f88185a9b2180d80396be1f8b25042627855cb6c291341"),
    (53, 44,
     "1168a232a0f617bda369d436ff8da73272d6dd77e12675ed77dcc603b43fb514",
     "8f107dde01d2300ae575e5d05d4ca77d63a5f2d382593ca0afb6928d2e8d40a8"),
    (54, 32,
     "2a24b60c743732ee3659c385f9ff3776f4484a6dcac241ddbab03f981319e7ed",
     "df25f904346ac14878d32f609566f587337e156ce716fe170fc3d93758545575"),
    (55, 28,
     "09b179d81c660b27fa406d893007eddeb0f9d5350ea44eb0f66b1e9981612a5f",
     "af82282f10245a067b9e3340271b0460cde5a8404e914240312476164f975059"),
    (56, 11,
     "4ab4369ccc48bd87fa328f9097322355d09ec7595ae00f04b055d9ca68769d05",
     "4b771578fdbb87c82a4d62f67ae18fa942f090ce9cf3ec211ed8f46a79c20aca"),
    (57, 29,
     "1dae9f4ca3035986d818cfc533bd5d57df0ec843074eb3e5ade21866785d2a3f",
     "0a89f527eae49966b64b5afe384d27a38d59c56104badabe7e3c3f4dadd488fd"),
)


def pinned_bytes(path: Path, digest: str) -> bytes:
    contents = path.read_bytes()
    if sha256(contents).hexdigest() != digest:
        raise ValueError(f"{path.name}: bytes differ from the pinned source")
    return contents


def extract_folio(html: bytes, record: int, doc: int, size: tuple[int, int]) -> tuple[str, str, str]:
    soup = BeautifulSoup(html, "html.parser")
    fields = {}
    for field in soup.select(".corpus-text-detail-content-details-datagroup-dataitem"):
        label = field.find("label")
        if label:
            key = label.get_text(" ", strip=True)
            fields[key] = field.get_text(" ", strip=True).removeprefix(key).strip()
    if (
        fields.get("IEDC ID") != str(record)
        or not re.fullmatch(rf"DOC {doc} \[AR \d+\]", fields.get("Shelfmark/Title", ""))
        or fields.get("Collection") != "Khalili Collection"
        or fields.get("Groups") != "Tukharistan Papers"
        or fields.get("Primary Language") != "Arabic (Arabic script)"
        or fields.get("Writing Support") != "parchment"
        or not fields.get("Classification", "").startswith("Gold")
    ):
        raise ValueError(f"IEDC {record}: unexpected edition or artifact identity")

    date_row = soup.find(string=re.compile(r"^The Gregorian calendar:"))
    date_text = re.fullmatch(r"The Gregorian calendar: (.+?) \((07\d\d[^()]*)\)", date_row or "")
    if date_text is None:
        raise ValueError(f"IEDC {record}: missing dated eighth-century witness")
    folios = soup.select("#corpus-text-detail-content-folios-list [data-folio]")
    if len(folios) != 1 or folios[0].select_one(
        ".corpus-text-detail-content-folios-list-folio-info-title"
    ).get_text(strip=True) != "1r":
        raise ValueError(f"IEDC {record}: expected a single recto")
    folio_id = folios[0]["data-folio"]
    images = soup.select(f"#corpus-text-detail-images-image-{folio_id} img[data-src]")
    if len(images) != 1 or not re.fullmatch(
        rf"/media/corpus/text_folios__medium/doc_0*{doc}[^/]*\.jpg", images[0]["data-src"], re.IGNORECASE
    ):
        raise ValueError(f"IEDC {record}: missing the matching folio photograph")

    rows = soup.select('#corpus-text-detail-content-transcription .folio-lines-line[data-trans="transcription"]')
    lines = []
    image_width, image_height = size
    for index, row in enumerate(rows):
        spans = row.find_all(recursive=False)
        if [(span.name, span.get("class")) for span in spans] != [
            ("span", ["folio-lines-line-text", "rtl"]),
            ("span", ["folio-lines-line-number"]),
        ]:
            raise ValueError(f"IEDC {record}: unexpected elements in a published line")
        span, number = spans
        left, top, width, height = (
            float(row[f"data-imagepart{edge}"]) for edge in ("left", "top", "width", "height")
        )
        if (
            any(child.find() is not None for child in spans)
            or row.get_text(" ", strip=True) != f"{span.get_text(strip=True)} {index + 1}"
            or number.get_text(strip=True) != str(index + 1)
            or row.get("data-folio") != folio_id
            or row.get("data-lineindex") != str(index)
            or row.get("data-linenumbers") != str(index + 1)
            or not (0 <= left < left + width <= image_width + 1 and 0 <= top < top + height <= image_height + 1)
        ):
            raise ValueError(f"IEDC {record}: line structure differs from the published folio")
        reading = span.get_text().replace("\u0640", "").replace("\u00a0", " ").strip()
        if not re.fullmatch(r"[\u0621-\u063a\u0641-\u064a]+(?: +[\u0621-\u063a\u0641-\u064a]+)*", reading):
            raise ValueError(f"IEDC {record}: empty line or unhandled marks in scholarly reading")
        lines.append(reading)
    if not lines:
        raise ValueError(f"IEDC {record}: missing original-script lines")
    return urljoin(SITE, images[0]["data-src"]), date_text[1], "\n".join(lines)


def stage(sources: Path, out: Path, stratum: str) -> None:
    pages = []
    for record, doc, html_digest, photo_digest in DRAW:
        url = f"{SITE}/corpus/{record}/"
        html = pinned_bytes(sources / f"iedc-{record}.html", html_digest)
        photo = pinned_bytes(sources / f"iedc-{record}.jpg", photo_digest)
        with Image.open(BytesIO(photo)) as image:
            if image.format != "JPEG" or image.getexif().get(274, 1) != 1:
                raise ValueError(f"IEDC {record}: expected an upright JPEG")
            image.load()
            image_url, date, truth = extract_folio(html, record, doc, image.size)
        pages.append(ext.StagedPage(
            page_id=f"khalili_doc_{doc:04d}",
            image=photo,
            truth=truth,
            fields={
                "work_url": url,
                "item_url": url,
                "image_url": image_url,
                "image_source_sha256": photo_digest,
                "image_credit": "Khalili Collection",
                "reference_url": url,
                "reference_file_sha256": html_digest,
                "reference_edition": CATALOGUE,
                "witness_date": date,
                "date_source": url,
            },
        ))
    ext.stage_stratum(out, pages, min_pages=10, fields={
        "stratum": stratum,
        "source": "iedc_tukharistan",
        "collection": "Khalili Collection / Invisible East Digital Corpus, Tukharistan Papers",
        "kind": "Arabic administrative and legal parchment",
        "language": "Arabic",
        "era": "eighth century CE",
        "script": "Arab",
        "publication_country": "Afghanistan",
        "licence": "Scholarly edition by Geoffrey Khan (2007). © Khalili Collection, all rights reserved for the photographs. Private scholarly benchmark copies only.",
        "licence_permits_images": False,
        "over_cap": False,
        "convention": CONVENTION,
        "contamination": "Published specialist edition and online catalogue. Training exposure for models with undisclosed corpora is unknown.",
    })


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()
    stage(args.sources, args.out, args.stratum)


if __name__ == "__main__":
    main()
