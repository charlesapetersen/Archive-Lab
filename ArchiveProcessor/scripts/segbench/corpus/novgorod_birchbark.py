#!/usr/bin/env python3
"""Stage Novgorod birchbark documents dated no later than 1100 from pinned gramoty.ru pages.

Selection, over the 413 fetched document pages: conditional date ends by 1100; has a photograph;
not an alphabet, Latin-script, liturgical, calendar or church-list document (591, 753, 906, 913,
914); not mostly restored (1056); no private-use codepoints (526, 591, 789, 903, 905); at least
10 Cyrillic letters left after cleaning (drops 89 and 593). Every remaining document is taken.
Cache layout: pages/nNNNN.html and photos/grNNNN_1.jpg.
"""

from __future__ import annotations

import argparse
import hashlib
import html
from io import BytesIO
from pathlib import Path
import re
import unicodedata

from PIL import Image

import extension_manifest as ext


Image.MAX_IMAGE_PIXELS = 100_000_000
MAX_SIDE = 4000
MIN_LETTERS = 10

CONVENTION = (
    "One birchbark document face per image. Text is the gramoty.ru unspaced reading, line for line "
    "as on the bark, under the bracket notation of Zaliznyak, Drevnenovgorodskij dialekt (2nd ed. 2004): "
    "letters read with doubt [ ] are kept; conjectured letters ( ) are dropped; superfluous letters { } "
    "are kept; lacuna marks (hyphens, ellipses, !) are dropped, as are lines left empty. Titla, "
    "interpuncts and the drawn cross (+) are kept. Ignore punctuation when scoring."
)

# document number: (page SHA-256, photo SHA-256, crop top, crop bottom); crops remove rulers and captions.
PINS = {
    90: ("5e8dbbdad28b6abfcd650cadd14a600ae223f7f7d8524c7e454a6f38d2244b2c",
          "22908b4def1a44d3770b8639934f58eb0a1527ddb775ed519f4496081f201fd4", 0, 0.85),
    123: ("289a335f9d05d2baac16838630c23339beb527e7b7cd7a2473c84f2ab2b12062",
          "be56c87d790e03f92ed8e0f97c4fc455bef494505f38603c9797bf1717aaad26", 0, 0.91),
    181: ("bd121d7b6442c60e02a8a55357427b95921f3df922b0cc01097045f3fecad1b2",
          "2465c42e9d7f6977817fe98f6f70c4e20af866b5b78bf3ca2b57d52338bc35d3", 0, 0.76),
    245: ("b9228ef3502188014ce652b87020fa15f0b2743eb3fdf807a50e32cd7aebd777",
          "5613795423bd861be9371601d868a950ea289a1019a286231c10df2e8a790629", 0, 0.6),
    246: ("0835eac6350dddf017c9ecd4cd78be08df86c622214d90a6de4c654cae9c243b",
          "95ceaedbad854479d52947a7cf5ef3e2812e61d97aee208970db19dd8467b55c", 0, 0.83),
    247: ("8505d2331d85e5319f3bb2219ada2666b3395ee41ce3ccf53b4c9a3e4cc00ac0",
          "59ca0f5ea61cbd70027c3e0712a79411c654ab9b60da9027261d3f58e5c6d527", 0, 0.74),
    427: ("0b3f39e353f41533610a3e5c44fe26b9f36a3027643c1adef55981cc9a52db13",
          "c41470fca982d561d5d955b1c1c56f97706cc328a966e93ab085e67080731141", 0, 0.76),
    428: ("ee4b7bc17ac08489e1c0d289ba54bca1a2282d5579ec9c2c6c221ec290501732",
          "a6006073d7abafaa16875d9d47dd6baebdbf105f287036299b02c80ee887d0f1", 0, 0.7),
    527: ("cacc4c4007e802c1b49469f081ab8957470fed834363be1c45d1f970a5f6e750",
          "a8592cf92c341f7b1c16f843e0d84bec16cc25ca4795b61efeb77309205a6177", 0, 0.84),
    590: ("f5febc924e2be838e2988b13d4d0e06807c716a542ea6aa0fa99ecb53e5c22e0",
          "a0e4f5af4402c95345fcc7844dba79b0d3309c9b8263a5105e499cdf55008825", 0, 0.93),
    613: ("eccea45b1cb3ea2ead26ce83264ce384cc533a646ec7ddf65a88b0b0be20c89d",
          "22ce610e4fcdeace84adb34371606d062c3fc45b65e55ed4c309801a81bf887e", 0, 0.645),
    733: ("f64bf615ffc973097f3feed540b2a1d265f2e7e70af091c2279c62009a788c5b",
          "2644b00b54ce4c46446a3b4c9bbf7c644a5a9c56b5555222a0903c14d4c5f05b", 0, 0.615),
    908: ("92fd470384fb688af1b2fda1edbc7ef0297988b7ff543d42fea4b9740c117480",
          "b999f0c966212f13e37a958391e5572cfdf31016a4f7f25e3808e17faabe56fd", 0, 0.81),
    909: ("227f59e0b03dff6b90fabeda0a10236423ab021cf62039cf8fd0d79810c5cf26",
          "3f6d126aaa9c4e995564d051f87be4ec8a80c78bf0c2d645494810c43d6e5ba7", 0, 0.89),
    910: ("904e9dc2f63658d770c7ee59e36e155e356cba3576608e39813c695213dc4edd",
          "dffe5fc79f91fc6e7e2fe978a63cfb7ae2c996725c2a799ac5ceb0a2c8153487", 0, 0.8),
    911: ("7930a37972f7c7db54210a7d9567973264a2f8e59c7a1fbb66b0aaf7fc534968",
          "46f7a1f378768e1398a604229b72ef457e891783f6ec98bb90eec435eecb773c", 0, 0.755),
    912: ("c4b3a0156a5690525809819e994bf1b91a85069e3590f2c84eb5bad540415166",
          "2f83b68aa9120fe589aabc6b9467a00da795f69cc676614860e93f0a58f8edd8", 0, 0.8),
    915: ("8fc6169e1a490329e834fd8584315010a0b6a644f342f0dcc1c6798d7cc7498a",
          "504a374aab59386588dca907eaf569203d43995642d320fb0e6d613203c23ba1", 0, 0.795),
    958: ("196daf63aba03c1808f4a2384b5a79ec4a5ee3c4008e3af14e7d5f987289d77d",
          "3708392a29ee56319efc1b5cd81b36173a6c96bf7cd8b142378c4def815f968c", 0.2, 0.765),
    959: ("aa7a13263ee2dec1e821ef2c2e58fe52d0f451ef3f4c5ce0ae12cf4f8770a1ad",
          "26b0dfd75d81e8b0373c69cc8ea0d895e0a8f9afd8e26e7e19e3aeb1292be723", 0, 0.76),
}


def clean_line(raw: str) -> str:
    text = raw
    while True:
        text, count = re.subn(r"\([^()]*\)", "", text)
        if not count:
            break
    text = re.sub(r"[\[\]{}\-…!]", "", text)
    if "(" in text or ")" in text:
        raise ValueError(f"unbalanced parentheses in {raw!r}")
    for ch in text:
        if not (unicodedata.name(ch, "").startswith(("CYRILLIC", "COMBINING CYRILLIC")) or ch in "·:⁞+."):
            raise ValueError(f"unexpected character U+{ord(ch):04X} in {raw!r}")
    return text.strip() if any(ch.isalpha() for ch in text) else ""


def read_page(source: str) -> tuple[list[str], dict[str, str]]:
    fields = {}
    for head, cell in re.findall(r'<th scope="row">(.*?)</th>\s*<td[^>]*>(.*?)</td>', source, re.S):
        key = " ".join(re.sub("<[^>]+>", " ", head).split())
        fields[key] = " ".join(html.unescape(re.sub("<[^>]+>", " ", cell)).split())
    block = re.search(r'without-spaces">\s*<div class="text-area original-text">(.*?)</div>', source, re.S)
    if not block:
        raise ValueError("missing unspaced reading")
    plain = block.group(1).replace("\r", "").replace("<br />", "\n")
    plain = html.unescape(re.sub(r"<[^>]+>", "", plain))
    lines = [clean_line(line.strip()) for line in plain.split("\n")]
    return [line for line in lines if line], fields


def pinned(path: Path, expected: str) -> bytes:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"{path.name} checksum mismatch")
    return data


def crop_photo(raw: bytes, top: float, bottom: float) -> bytes:
    with Image.open(BytesIO(raw)) as im:
        width, height = im.size
        crop = im.crop((0, int(height * top), width, int(height * bottom))).convert("RGB")
        crop.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
        out = BytesIO()
        crop.save(out, "JPEG", quality=92)
        return out.getvalue()


def stage_pages(cache: Path):
    for number, (page_sha, photo_sha, top, bottom) in PINS.items():
        source = pinned(cache / "pages" / f"n{number:04d}.html", page_sha).decode("utf-8")
        photo = pinned(cache / "photos" / f"gr{number:04d}_1.jpg", photo_sha)
        lines, meta = read_page(source)
        letters = sum(ch.isalpha() for line in lines for ch in line)
        if letters < MIN_LETTERS:
            raise ValueError(f"{number}: only {letters} letters")
        url = f"https://gramoty.ru/birchbark/document/show/novgorod/{number}/"
        yield ext.StagedPage(
            page_id=f"novgorod-{number:04d}",
            image=crop_photo(photo, top, bottom),
            truth="\n".join(lines),
            fields={
                "title": f"Novgorod birchbark document no. {number}",
                "date_note": meta["Условная дата"],
                "work_url": url,
                "item_url": url,
                "reference_url": url,
                "source_page_sha256": page_sha,
                "source_photo_sha256": photo_sha,
            },
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()
    ext.stage_stratum(
        args.out,
        stage_pages(args.cache),
        fields={
            "stratum": args.stratum,
            "source": "novgorod_birchbark",
            "collection": "gramoty.ru, Old Russian birchbark manuscripts (HSE University and Institute of Slavic Studies RAS)",
            "kind": "Incised birchbark letters and records",
            "language": "Old East Slavic (Old Novgorod dialect)",
            "era": "11th century CE",
            "script": "Cyrs",
            "publication_country": "Russia",
            "licence": "© HSE University and Institute of Slavic Studies RAS; attribution required; images and text kept private",
            "licence_permits_images": False,
            "over_cap": False,
            "convention": CONVENTION,
            "contamination": (
                "Texts are public on gramoty.ru and in the NGB and DND editions, and some are widely "
                "quoted; model exposure is unknown."
            ),
        },
    )


if __name__ == "__main__":
    main()
