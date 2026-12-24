#!/usr/bin/env python3
"""Stage 20 everyday 20th-century Swedish cursive letters and notebooks from Isof Folke.

Source: Institutet för språk och folkminnen (Isof) digital archive Folke
(https://sok.folke.isof.se / API https://ull.isof.se/folkeservice/api/es/documents/,
images https://www4.isof.se/Folkminnen/Svenska_sagor_filer/).
License: Creative Commons CC-BY 4.0 (Isof open data policy,
https://www.isof.se/om-oss/oppna-data).
Truth: Named human volunteer transcriptions (`transcribedby`) that passed Isof's
pre-publication quality assurance (`transcriptionstatus == "published"`, `approvedate`
set). Excluded: all typewritten pages, all printed `uppteckningsblankett` forms, all
multi-image records, and all records containing `###` / `***` uncertainty markers.
Every selected page is visually verified as handwritten cursive from a distinct archive
and writer spanning 1919-1943 across 11 Swedish provinces.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import unicodedata

from PIL import Image

import common as corpus

STRATUM = "N233"
SOURCE = "sv-isof-folke-cursive"
API_BASE = "https://ull.isof.se/folkeservice/api/es/documents/"
IMAGE_BASE = "https://www4.isof.se/Folkminnen/Svenska_sagor_filer/"

# (folke_id, letter_year, image_sha256, truth_sha256)
PINNED_PAGES: list[tuple[str, str, str, str]] = [
    ("vff00043_192869_3", "1919", "be8a766b5e549985a17710b0b4e8aaba38ee2b1e72aab29e45e601bf6958e30b", "8866be674d47acd818a9985b70e46cb079f483ef00de0780a48bad3c46ffad1c"),
    ("vff00266_193006_5", "1921", "24920a1e5b8a46cf494d8883d6e7392a7b0353ff36a78e7ffb34c02f87357183", "ab20df60e274ebb2eb675c8b4617a98eaea143f8a685d846ca57dba7e6b48746"),
    ("vff00425_193388_31", "1922", "35f835410ce5ea4683a39c70927979f518f370af050f97a1f7334bc9d5e0acd0", "0f1da1ca3c2c111030798c4a9337caa91413d4b1758a3eed6bb9ee9c9747f791"),
    ("vff00460_193324_1", "1922", "f1cd78ea7e4eb4235a9c4ad0e08f7a1c8d1b6aa4956704339f10c07c494de1f1", "837a258324b4f8d203b0067b446f28951935c62dfaf969432f8c7ca609b41f0f"),
    ("vff00496_193280_1", "1922", "e815c1455a5225d106419c05161477beb9ff88edf29ba6923eb6b70396fd14c9", "56e56edfd5b3644cd59592062f8e0ab6e87f40cc58f582af396a89986fd509af"),
    ("vff00577_193177_5", "1922", "2132dda7137d0eba3f769f9bcc1d3156aa6d6e415f782014a6fb3ecfccc1fde2", "bac961160b5b7614c729d2453a5e99ca06a01caba3b78fae5f5fd005c5ff97c4"),
    ("vff00706_193707_1", "1923", "05b154b4a38bccf189e082d43f2ca8d67077566de0d51a4a13112521e711fcd1", "a531d108fac7653bb8c84d0d8fe64f75ed5c7ef3d9574744741c636edd793237"),
    ("vff02586_207781_1", "1923", "a8d9b5341ead9afae4e57498904f9b6999c660bd62bb7de715f4fa617021504d", "25357c7c9b13ac6e87bbfec4d73344e2704d151c1fedc63a9a4b52561dcf13f5"),
    ("liu00029_194496_6", "1925", "65bbbbf59042dac5a580b3f187a1316c03c07a1c41e875d7b157e67368f03b61", "87241162a498536961c6061f1d349d3f97232ed028abf21e2c238477fcdd9ab7"),
    ("liu00059_194569_22", "1925", "9ed324f33c1fc2fba25731a091c92c84ea57910fccfd7164222cbcba0fdbea2a", "d95a7a723711980c7801e3e8bf90cac99f2e08b9d78f2cf2b2d22b31d8ebddae"),
    ("liu00067_194575_9", "1925", "f099e2698b5ecf94d30db155a5961c788ccbba214066d803d2a3075b85f55315", "4233cd7dc17898d585a5223148fa05f23dd13e50fecc9cf06d862a8885949743"),
    ("liu00161_194662_1", "1925", "3e537db51e194843bf16dc2189df33a3435813f320630341d1e5d9dbd4e40eec", "6435e2155a9f87a8ac8315f7cfe405c8f436d4f006bb0c4d1916b95643c08bf1"),
    ("liu00305_194831_5", "1925", "3b24bbf8cabfe1eaa03ae6bbb635674ed7467f186cf144a9befe56d594d418dc", "2cf7ced7d2094a081f0728ad803eb14a47cfc8ee616a9f0da340029545d83aff"),
    ("liu00325_194851_9", "1925", "d1f1b8d557439c5ddf65abe44a8c1f2908ffc97d8dc0b33b08480164d9719ebc", "701911486024ad670b6949cb46f928ebc477045a707131b163911c0009eb307c"),
    ("vff01142_194310_38", "1925", "cdb8c253f9c01f384b16a351aaeb20bc24111bae523d93a5027d46d708e24e10", "fb9884b5fe593981c191c2566ac5ee37e2254ad12fbef420404dfa604ffd375b"),
    ("vff02475_206500_3", "1925", "122a379609e4a1c74c8957d6cf58128ebae10b8a937935cb19a6f671df04560d", "cbde14d71877d303bccc701d269228ab95cdc72f715aded79b37ca1e2bcc510a"),
    ("liu00598_195701_14", "1926", "22990e7dca7ad5cf71ea0d804bb2f3d2dff0dab27f5242d02f82ebf5eabd0cb1", "99df23bcf9554c1a00eaf453eea336c937810f907bd27c3fcd2d30001125e08e"),
    ("liu00603_195708_6", "1926", "e17087395cccf586f63ed3f9f9af5b615995887b9dc0130320c98bba0a918c85", "a83c6510afbbd3f1d3e959467a9a49a2630a1ca82ac6b197aa0f2d2f05f50644"),
    ("vff02032_200861_16", "1933", "366c7188a05ee636f818f23ce346b690f7f18a989816ba7da766f5a318848a29", "241a82f63412f0fae2a344001e73e3377f8dac53890d8e8803c2fb6324efd88b"),
    ("vff02226_204469_5", "1943", "d3bd59ea004cfc2d26c5426b27b13815643568f9180eaee08ead2ecd0fec36a1", "f90db3d73f8c34bce9857fc3f668ec2d611350084acaeb3a5cca0fdf5d3be0c1"),
]

CONTAMINATION = (
    "Source is Isof Folke crowdsourced transcriptions (VFF/LIU 20c correspondence and folklore "
    "notebooks, Gothenburg/Uppsala archives). Not in Riksarkivet Swedish Lion court/police HTR "
    "training sets. Note relevant Swedish HTR specialists on Hugging Face: "
    "Riksarkivet/swedish-lion-trocr-large-handwritten-char, "
    "Riksarkivet/trocr-base-handwritten-hist-swe-2, "
    "Riksarkivet/swedish-lion-kraken-ppocrv6-small-handwritten."
)


def normalize_text(text: str) -> str:
    return unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n")).strip()


def stage(probe_dir: Path, out_dir: Path) -> None:
    meta_file = probe_dir / "fritext_letters_by_archive.json"
    by_id = {rec["id"]: rec for rec in json.loads(meta_file.read_text(encoding="utf-8"))}
    pages_src = probe_dir / "pages"
    pages_dst = out_dir / "pages"
    pages_dst.mkdir(parents=True, exist_ok=True)

    rows = []
    for idx, (folke_id, doc_year, expected_img_sha, expected_txt_sha) in enumerate(PINNED_PAGES, 1):
        rec = by_id[folke_id]
        src_img = pages_src / f"{folke_id}.jpg"
        img_bytes = src_img.read_bytes()
        actual_img_sha = hashlib.sha256(img_bytes).hexdigest()
        if actual_img_sha != expected_img_sha:
            raise ValueError(f"{folke_id}: image SHA-256 mismatch ({actual_img_sha} != {expected_img_sha})")

        truth = normalize_text(rec["text"])
        truth_bytes = (truth + "\n").encode("utf-8")
        actual_txt_sha = hashlib.sha256(truth_bytes).hexdigest()
        if actual_txt_sha != expected_txt_sha:
            raise ValueError(f"{folke_id}: truth SHA-256 mismatch ({actual_txt_sha} != {expected_txt_sha})")

        pid = folke_id.replace("_", "-")
        dst_img = pages_dst / f"{SOURCE}__{pid}.jpg"
        dst_txt = pages_dst / f"{SOURCE}__{pid}.txt"
        dst_img.write_bytes(img_bytes)
        dst_txt.write_bytes(truth_bytes)

        with Image.open(dst_img) as im:
            width, height = im.size
            if im.format != "JPEG":
                raise ValueError(f"{folke_id}: expected JPEG, got {im.format}")

        collector = rec.get("collector") or ""
        landskap = rec.get("landskap") or ""
        transcribedby = rec.get("transcribedby") or ""
        ref_url = f"{API_BASE}?search_field=id&search={folke_id}"
        item_url = f"https://sok.folke.isof.se/records/{folke_id}"
        rows.append({
            "stratum": STRATUM,
            "track": "depth",
            "source": SOURCE,
            "page_id": pid,
            "source_page": idx,
            "source_reference": f"folke:{folke_id}; collector={collector}; province={landskap}; transcribedby={transcribedby}",
            "collection": f"Isof Folke ({rec.get('archive_id', '')}, {landskap})",
            "language": "Swedish",
            "script": "Latn",
            "era": "20c Swedish everyday cursive (1919-1943)",
            "document_date": doc_year,
            "document_type": "manuscript personal letters and folklore notebooks",
            "publication_city": "",
            "publication_country": "Sweden",
            "kind": "Everyday 20th-century Swedish cursive letters and notebook pages",
            "item_url": item_url,
            "image_url": rec["image_url"],
            "reference_url": ref_url,
            "licence": "CC-BY 4.0 (Isof open data policy, https://www.isof.se/om-oss/oppna-data)",
            "licence_permits_images": True,
            "publish_image": False,
            "convention": (
                "Human volunteer transcription (`transcribedby`) reviewed and published by Isof "
                "Folke (`transcriptionstatus=published`, `approvedate` set); period spelling and "
                "line breaks retained; NFC normalized; no `###`/`***` markers."
            ),
            "contamination": CONTAMINATION,
            "width": width,
            "height": height,
            "truth_lines": len(truth.splitlines()),
            "truth_chars": len(truth),
            "image_sha256": actual_img_sha,
            "truth_sha256": actual_txt_sha,
        })

    corpus.write_jsonl(out_dir / "source-pairs.jsonl", rows)
    print(f"Staged {len(rows)} pages, {sum(r['truth_chars'] for r in rows)} chars -> {out_dir}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("probe_dir", type=Path, help="directory containing fritext_letters_by_archive.json and pages/")
    ap.add_argument("out_dir", type=Path)
    args = ap.parse_args()
    stage(args.probe_dir, args.out_dir)


if __name__ == "__main__":
    main()
