#!/usr/bin/env python3
"""Stage N229: 23 brush-written Joseon Hangul letters (eon'gan) from the Academy of
Korean Studies Hangul letters database.

Truth is the database's published original-text reading, one letter per page.
The only changes are fixed rules: line-break tags become newlines, blank lines
are dropped, the database's Hanyang private-use codes for old Hangul are mapped to
Unicode jamo with hypua2jamo 0.7, then NFC. Nothing is authored, checked or
corrected by an LLM or against the images.

Selection: the collection's letters whose image shows only the text the reading
covers, plus those where a later caption sits outside the facsimile panel and
can be cropped away by colour.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import shutil
import unicodedata

from PIL import Image, ImageChops

import common as corpus

STRATUM = "N229"
SOURCE = "ko-aks-eongan"
HOST = "https://archive.aks.ac.kr"

# index: (dataUCI, reading JSON sha256, image sha256)
INPUTS = {
    4: ("G002+LET+KSM-XF.0000.0000-20140430.B0001_04",
         "5cd64192e8ac284297a3ea82f00026b17ca94429d7fdabde0a5b2647c60bcbeb",
         "47ac64b6dc45095b4b4bd004971565e81160f80d7ffd028a235ae3c8c7b7c36e"),
    9: ("G002+LET+KSM-XF.0000.0000-20140430.B0001_14",
         "5293f8907eb48a00d9c4ca0edca43db4b034b39ebb76326bcd59cc0498eb109b",
         "78c70eee747da89a2d5ae9c926f6e86d492194d0b2863c09533f2650e932833b"),
    14: ("G002+LET+KSM-XF.0000.0000-20140430.B0001_20",
         "422bc1963639bf45d09fac0fb9b4eb7a6cfb3bd5bfdbaaaf3aee379cc2c5afae",
         "6d1fe29657e13f60d17786a321c4c8c06974589d56c0e5de85a23dd5ecbf8692"),
    15: ("G002+LET+KSM-XF.0000.0000-20140430.B0001_21",
         "e0bd5606a226098f76d15c1cff257887c3c8cd29fdcb79b8b5464b0c8777be20",
         "8928cc59977706511aec11e25ec2e454bfafbb0f1e4b3325fd214fb7dedf7b5a"),
    16: ("G002+LET+KSM-XF.0000.0000-20140430.B0001_22",
         "c3b025f23de2c0a214667e9fdd6714b032155fc2dd7d7a4ae63515c86c5f3751",
         "88114f33e4387c50e442b591b5f7bd2a93602014bc9d7d71a34858c878bc31fa"),
    17: ("G002+LET+KSM-XF.0000.0000-20140430.B0001_23",
         "350a0a63790df27c32007009ec9f7e22f9cff319e3a7157c889d621bd68d33de",
         "cb566208eaf29feb1cde7c7e9f386c46903d046f5cfca4c44fb32dbb10ec0268"),
    18: ("G002+LET+KSM-XF.0000.0000-20140430.B0001_24",
         "c7c7553dc2426d8b0adacfa318eab6800b5a8c7a96cd5184cdcdab2764bf923d",
         "661f88af69126ea92982eabfeb378e269b6376d5cbb5d47e017ab16638e600f6"),
    19: ("G002+LET+KSM-XF.0000.0000-20140430.B0001_25",
         "4596837da3709c81bb1aa6f620c265060e07c60c509e00cc1058c167bb1563a3",
         "482df94620a571bcb34c92ae5889c65c82c1ba39b8334f870d97a1f23ca34f50"),
    20: ("G002+LET+KSM-XF.0000.0000-20140430.B0001_27",
         "d9216da94b87a03b6b3fa9e2d756ad937c556df7dde0ba028701ef43fa0fc6d2",
         "f3b6f36106794d25bccda72d28bc4de37e1818df466f8d916576f2b84853c1d1"),
    21: ("G002+LET+KSM-XF.0000.0000-20140430.B0001_28",
         "aeb46bad07f820ce493fcd3c99de77bc1c54c391318bad1d305e1534fe45cf48",
         "0cad6ceeff4402ef1321435fc24d46a45a274198d9e78b1faa109bfb6a52c8dd"),
    22: ("G002+LET+KSM-XF.0000.0000-20140430.B0001_29",
         "f9e7e2c5a5cac052e35535db35d55b0ad541e3abb890ab33006518461ca76c4c",
         "0cbebbfad5410dd9a1a079655498c7b3e3b12a0ae3431d853bbe3175c5181ca3"),
    23: ("G002+LET+KSM-XF.0000.0000-20140430.B0001_30",
         "e87aabf161bd9efd93f9d36bf1d737ac042433c6817203f7ae30b6cdc14486f4",
         "587ffa04337a58860db337b71d8736c15e72b3a633dfeb15eb6109e29fe04c6c"),
    24: ("G002+LET+KSM-XF.0000.0000-20140430.B0001_31",
         "b49a517d73e609532fc7b759463f2eca69b4240887b95667404b1a6b201287cd",
         "31ccb2ac4da52b17cc52274482161fc11b9b392ff619f5040a2d1dd64f840576"),
    26: ("G002+LET+KSM-XF.0000.0000-20140430.B0001_33",
         "6cbdd0cf8264d8a77b9b1815f238db02622e4e124b1db02b1c04043f78ede0f5",
         "6d2a86a93cdec832a1484e4fe7fede0994a277822a0991346ebf36877433a778"),
    27: ("G002+LET+KSM-XF.0000.0000-20140430.B0001_34",
         "e0935efd65d1ee124b52fa364a0d5cf876701d2610f78e82b22fc5132bf398d8",
         "9f21010974c33a988fe372ee4ade5f3399ecd0b4525bb8c000d3ebf2ee04ec07"),
    28: ("G002+LET+KSM-XF.0000.0000-20140430.B0001_35",
         "bb57ba6b2622e99f125dcba315d45b814a1d8951e95fd7eff4e80f8c0ef84c0f",
         "171617b4e59a6327383f172e0accf0f8d93ca4376fcbb065a4ac14a1c7955f82"),
    29: ("G002+LET+KSM-XF.0000.0000-20140430.B0001_36_1",
         "0180ebd8cd5dac4cc3b8a2306053044c437c6b723ea2b3221dd2c42af559e636",
         "7809ced7a8f1bbc857d429479f7995c1888cdfee894ac3d970ad26008beebaa4"),
    30: ("G002+LET+KSM-XF.0000.0000-20140430.B0001_36_2",
         "7db4b44574b3dc7f74721102e1b4c9ade315a68a4fba6da3fe4cb6e363190631",
         "7809ced7a8f1bbc857d429479f7995c1888cdfee894ac3d970ad26008beebaa4"),
    31: ("G002+LET+KSM-XF.0000.0000-20140430.B0001_37",
         "9b8a4476373e7e93b9d2cdcbb5bf3fadcf9e8138518450ddbbf9fec5ed8704e9",
         "4b1d0b8cf50cad03137735d38a329c7077a7cb6d4b46fa0fedb14d9b697b50bf"),
    32: ("G002+LET+KSM-XF.0000.0000-20140430.B0001_39",
         "2e9385f9ccbc09675cc5d3afd1a65997c92ae36c40ad7c8725928c2fcc2d49db",
         "83b5647bd0634055a1478f8bf43e8dddca01b8b63560984a2b7894826b231ecc"),
    35: ("G002+LET+KSM-XF.1840.0000-20140430.B0001_06",
         "f72633b5112bbeb811a76e0f166adf671e167220a7083c64319c77919dfc12e2",
         "18a51bb7d135c40b6ddd8cb4cb6ac5519930ac68ec782f46acce0aaab35ef60a"),
    36: ("G002+LET+KSM-XF.1841.0000-20140430.B0001_07",
         "caca829cf8f27b98c1a3927816d2a1689e7ccba6c7fc87a8c89e96a15e85ab92",
         "d710243cb2372c0d74e64c9805cc0dd007072715d73cb54e4493e02adc2c08ea"),
    37: ("G002+LET+KSM-XF.1864.0000-20140430.B0001_40",
         "27684b16498a842e2fb02e337ff6b81cf1ec923f1ade248110c0b4e34c85ca1d",
         "e6a5e982d1960b13c9686b538feb0a89198f492074656ba0341c6f9f3fa1bfe0"),
    40: ("G002+LET+KSM-XF.1878.0000-20140430.B0001_38",
         "d5ea8e7074d27aa9937117bcf71720ce285a0ec7033b77df29de644970434aab",
         "00b9d86fc2debb8dd2cdb0a9ced0f1a0341487003a41a3928fe584db4def801c"),
}
# Two readings of one sheet, joined in the database's order.
MERGE = {29: (30,)}
# Sheets with a caption beside the facsimile panel.
CROP = frozenset({14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 26, 35, 36})

LICENCE = (
    "Academy of Korean Studies Hangul letters database, shown as CC BY-NC-ND 2.0 KR. "
    "Sealed extension holdout (publish_image: false)."
)

CONVENTION = (
    "One letter per page, columns right to left, one manuscript column per line, "
    "old Hangul as Unicode conjoining jamo, the source's iteration mark kept as "
    "it prints it. Captions cropped away or not part of the letter are not "
    "transcribed. NFC."
)

CONTAMINATION = (
    "The readings are public on the archive's site and the collection has a printed "
    "edition. Model exposure to the text cannot be excluded."
)


def reading(raw: str) -> str:
    from hypua2jamo import translate

    text = re.sub(r"<br\s*/?>", "\n", raw)
    lines = [line.strip() for line in text.splitlines()]
    text = unicodedata.normalize("NFC", translate("\n".join(line for line in lines if line)))
    if re.search(r"[<>&{}\[\]-]", text):
        raise ValueError(f"leftover markup or private-use code: {text[:80]!r}")
    return text


def facsimile_box(im: Image.Image) -> tuple[int, int, int, int]:
    """Bounds of the yellow facsimile panel: columns and rows that are mostly tinted."""
    red, _, blue = im.convert("RGB").split()
    mask = ImageChops.subtract(red, blue).point(lambda v: 255 if v > 25 else 0)
    width, height = mask.size
    cols = mask.resize((width, 1), Image.BOX).tobytes()
    rows = mask.resize((1, height), Image.BOX).tobytes()
    xs = [i for i, v in enumerate(cols) if v > 127]
    ys = [i for i, v in enumerate(rows) if v > 127]
    return xs[0], ys[0], xs[-1] + 1, ys[-1] + 1


def stage(meta_dir: Path, out_dir: Path) -> None:
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    def load(number: int) -> dict:
        _, json_sha, image_sha = INPUTS[number]
        js = meta_dir / f"b{number:02d}.json"
        if corpus.sha256(js) != json_sha or corpus.sha256(meta_dir / f"b{number:02d}.jpg") != image_sha:
            raise ValueError(f"input hash changed: {number}")
        return json.loads(js.read_text(encoding="utf-8"))

    rows = []
    merged = {n for extra in MERGE.values() for n in extra}
    for number, (uci, json_sha, _) in INPUTS.items():
        if number in merged:
            continue
        parts = [load(number)] + [load(n) for n in MERGE.get(number, ())]
        truth = "\n".join(reading(p["원문"]) for p in parts)
        pid = uci.rsplit(".", 1)[1].lower().replace("_", "-")
        image = pages_dir / f"{SOURCE}__{pid}.jpg"
        text = pages_dir / f"{SOURCE}__{pid}.txt"
        original = meta_dir / f"b{number:02d}.jpg"
        if number in CROP:
            with Image.open(original) as im:
                im.crop(facsimile_box(im)).convert("RGB").save(image, quality=95)
        else:
            shutil.copyfile(original, image)
        with Image.open(image) as im:
            width, height = im.size
            im.load()
        text.write_bytes((truth + "\n").encode("utf-8"))
        year = re.search(r"XF\.(\d{4})\.", uci).group(1)
        url = f"{HOST}/letter/letterViewIframe.aspx?dataUCI={uci.replace('+', '%2B')}&sType="
        rows.append({
            "stratum": STRATUM,
            "track": "breadth",
            "source": SOURCE,
            "page_id": pid,
            "source_page": number,
            "source_reference": uci,
            "source_metadata_sha256": json_sha,
            "collection": "Hangul letters database, Academy of Korean Studies",
            "language": "Korean",
            "script": "Hang",
            "era": "19th century (Joseon court circle)",
            "document_date": "19th century" if year == "0000" else year,
            "document_type": "handwriting",
            "publication_city": "Seoul",
            "publication_country": "Korea",
            "kind": "Brush-written Joseon Hangul letter, facsimile or photograph",
            "item_url": url,
            "image_url": f"{HOST}/dzi/letter/{uci}-IMG.jpg",
            "reference_url": url,
            "licence": LICENCE,
            "licence_permits_images": False,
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
