#!/usr/bin/env python3
"""Stage N213 — Community Rule (1QS), Qumran Hebrew literary bookhand (c. 100–75 BCE).

Source:
  Images: Digital Dead Sea Scrolls, The Israel Museum, Jerusalem
    (http://dss.collections.imj.org.il/community; 11 stitched parchment columns
    col01.jpg–col11.jpg cut cleanly at blank gutters, total width 32,043 px ==
    viewer fullSize.w). Copyright Israel Museum — research/private study only;
    images are NOT redistributed (licence_permits_images: false, publish_image: false).
  Transcription: ETCBC/dss v2.0.10 (Text-Fabric release, CC BY-NC 4.0), built
    from Martin G. Abegg, Jr.'s data files (scroll node 1605869, fragments 1–11,
    sign slots 17149–33885).

Convention (strict image-visible Hebrew square script):
  One parchment column per image (col01–col11, 283 physical lines total,
  right-to-left). Extracted deterministically from ETCBC/dss v2.0.10 `glyph.tf`
  + `after.tf` (preserving empty lines in Text-Fabric body files).
  - Omit `rec='1'` signs (151 editorially reconstructed letters across the whole
    scroll, 0.9%) so only ink-visible/trace-visible consonants remain (Leiden
    bracket rule: drop supplied `[...]`).
  - Omit non-ink editorial/structural tokens: `type in ('sep', 'punct', 'empty',
    'missing', 'unc')`, i.e., morpheme separator `׳`, editorial period `׃`,
    vacat nbsp, missing `ε`, and illegible `#`.
  - Keep standard Unicode Hebrew square consonants (U+05D0–U+05EA, incl. final
    forms ךםןףץ), NFC-normalized, one line per physical line, collapsing
    multiple spaces.
  - Note: Abegg's corpus occasionally retains scribal corrections (`cor` flag);
    the published `glyph` layer reflects the corrected/readable scroll text.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import unicodedata
import zipfile
from pathlib import Path

from PIL import Image

STRATUM_DEFAULT = "N213"
SOURCE = "qumran_1qs"
TF_PREFIX = "dss-master/tf/2.0.10"
IMJ_URL = "http://dss.collections.imj.org.il/community"
ETCBC_URL = "https://github.com/ETCBC/dss"
SCROLL_NODE = 1605869  # 1QS
SIGN_MIN, SIGN_MAX = 17149, 33885

DROP_TYPES = {"sep", "punct", "empty", "missing", "unc"}

CONVENTION = (
    "One stitched parchment column of the Community Rule (1QS) per image "
    "(11 columns, 283 physical lines, right-to-left). Strict image-visible "
    "Hebrew square script consonants (U+05D0–U+05EA, including final forms "
    "ךםןףץ) from ETCBC/dss v2.0.10 (Martin Abegg's data files, CC BY-NC 4.0). "
    "Editorially reconstructed letters (rec='1', 0.9% of signs) and non-ink "
    "editorial markers (morpheme separator ׳, editorial period ׃, vacat, "
    "missing ε, illegible #) are omitted. NFC-normalized, one physical line "
    "per output line, collapsed single spaces. No transliteration or niqqud."
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_tf_exact(zf: zipfile.ZipFile, name: str) -> dict[int, str]:
    """Exact Text-Fabric @node parser — preserves empty lines inside body."""
    raw = zf.read(f"{TF_PREFIX}/{name}.tf").decode("utf-8")
    _, body = raw.split("\n\n", 1)
    if body.endswith("\n"):
        body = body[:-1]
    out: dict[int, str] = {}
    cur = 1
    for line in body.split("\n"):
        if "\t" in line:
            k, v = line.split("\t", 1)
            if "-" in k:
                a, b = map(int, k.split("-", 1))
                for i in range(a, b + 1):
                    out[i] = v
                cur = b + 1
            else:
                ki = int(k)
                out[ki] = v
                cur = ki + 1
        else:
            out[cur] = line
            cur += 1
    return out


def parse_oslots_exact(zf: zipfile.ZipFile) -> dict[int, str]:
    """Exact Text-Fabric oslots.tf parser (@edge starting at node 1430242)."""
    raw = zf.read(f"{TF_PREFIX}/oslots.tf").decode("utf-8")
    _, body = raw.split("\n\n", 1)
    if body.endswith("\n"):
        body = body[:-1]
    out: dict[int, str] = {}
    cur = 1430242
    for line in body.split("\n"):
        if "\t" in line:
            k, v = line.split("\t", 1)
            cur = int(k)
        else:
            v = line
        out[cur] = v
        cur += 1
    return out


def expand_slots(spec: str) -> list[int]:
    slots: list[int] = []
    for part in spec.split(","):
        if "-" in part:
            a, b = map(int, part.split("-", 1))
            slots.extend(range(a, b + 1))
        else:
            slots.append(int(part))
    return slots


def clean_line(
    slots: list[int],
    glyph: dict[int, str],
    after: dict[int, str],
    typ: dict[int, str],
    rec: dict[int, str],
) -> tuple[str, int, int]:
    """Return (cleaned_line, dropped_rec_count, dropped_nonink_count)."""
    buf: list[str] = []
    n_rec = 0
    n_nonink = 0
    for s in slots:
        tp = typ.get(s, "")
        if rec.get(s) == "1":
            n_rec += 1
            # Keep trailing word boundary space if attached to a reconstructed letter
            if after.get(s, "") == " ":
                buf.append(" ")
            continue
        if tp in DROP_TYPES:
            n_nonink += 1
            if tp in ("empty", "punct") or after.get(s, "") == " ":
                buf.append(" ")
            continue
        g = glyph.get(s, "")
        # Keep only Hebrew letters U+05D0–U+05EA
        kept = "".join(ch for ch in g if "\u05d0" <= ch <= "\u05ea")
        if kept:
            buf.append(kept)
        else:
            n_nonink += 1
        if after.get(s, "") == " ":
            buf.append(" ")
    text = re.sub(r"\s+", " ", "".join(buf)).strip()
    return unicodedata.normalize("NFC", text), n_rec, n_nonink


def stage(img_dir: Path, dss_zip: Path, out_dir: Path, stratum: str) -> None:
    zip_sha = sha256_bytes(dss_zip.read_bytes())
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(dss_zip) as zf:
        scroll = parse_tf_exact(zf, "scroll")
        frag = parse_tf_exact(zf, "fragment")
        line_f = parse_tf_exact(zf, "line")
        oslots = parse_oslots_exact(zf)
        glyph = parse_tf_exact(zf, "glyph")
        after = parse_tf_exact(zf, "after")
        typ = parse_tf_exact(zf, "type")
        rec = parse_tf_exact(zf, "rec")

    qs_frags = sorted(
        [(int(frag[n]), n, expand_slots(oslots[n])) for n in range(1531341, 1542523) if scroll.get(n) == "1QS"],
        key=lambda t: t[0],
    )
    qs_lines = [
        (int(line_f[n]), n, expand_slots(oslots[n]))
        for n in range(1552973, 1605868)
        if scroll.get(n) == "1QS"
    ]

    if len(qs_frags) != 11:
        raise RuntimeError(f"Expected 11 columns for 1QS, found {len(qs_frags)}")

    rows = []
    total_lines = 0
    total_chars = 0
    total_rec = 0
    total_nonink = 0

    for col_num, _, fslots in qs_frags:
        f_min, f_max = fslots[0], fslots[-1]
        col_lines = sorted(
            [x for x in qs_lines if x[2][0] >= f_min and x[2][-1] <= f_max],
            key=lambda t: t[0],
        )
        out_lines: list[str] = []
        col_rec = 0
        col_nonink = 0
        for _, _, lslots in col_lines:
            cl, nr, nn = clean_line(lslots, glyph, after, typ, rec)
            col_rec += nr
            col_nonink += nn
            if cl:
                out_lines.append(cl)

        src_img = img_dir / f"col{col_num:02d}.jpg"
        if not src_img.is_file():
            raise FileNotFoundError(f"Missing column image: {src_img}")
        page_id = f"col{col_num:02d}"
        dst_img = pages_dir / f"{SOURCE}__{page_id}.jpg"
        dst_txt = pages_dir / f"{SOURCE}__{page_id}.txt"
        shutil.copy2(src_img, dst_img)

        text = "\n".join(out_lines) + "\n"
        txt_bytes = text.encode("utf-8")
        dst_txt.write_bytes(txt_bytes)

        img_bytes = dst_img.read_bytes()
        with Image.open(dst_img) as im:
            width, height = im.size

        n_chars = len(text)
        total_lines += len(out_lines)
        total_chars += n_chars
        total_rec += col_rec
        total_nonink += col_nonink

        rows.append({
            "stratum": stratum,
            "source": SOURCE,
            "page_id": page_id,
            "title": f"Community Rule (1QS), Column {col_num}",
            "language": "Hebrew",
            "script": "Hebr",
            "era": "Hellenistic / Hasmonean (c. 100–75 BCE)",
            "date_note": "c. 100–75 BCE (paleographic date, Hasmonean formal hand)",
            "kind": "Literary Hebrew parchment scroll column (square script)",
            "collection": "Israel Museum, Jerusalem — Shrine of the Book (Digital Dead Sea Scrolls, 1QS)",
            "publication_country": "Israel / Palestine (Qumran Cave 1)",
            "licence": "Israel Museum all rights reserved (research/private study only; images not redistributed); text ETCBC/dss v2.0.10 (CC BY-NC 4.0)",
            "licence_permits_images": False,
            "publish_image": False,
            "image_url": IMJ_URL,
            "item_url": IMJ_URL,
            "work_url": IMJ_URL,
            "reference_url": ETCBC_URL,
            "reference_file_sha256": zip_sha,
            "image_sha256": sha256_bytes(img_bytes),
            "image_source_sha256": sha256_bytes(img_bytes),
            "truth_sha256": sha256_bytes(txt_bytes),
            "truth_chars": n_chars,
            "truth_lines": len(out_lines),
            "dropped_rec_signs": col_rec,
            "dropped_nonink_signs": col_nonink,
            "width": width,
            "height": height,
            "over_cap": False,
            "convention": CONVENTION,
            "contamination": (
                "1QS (Community Rule) is a canonical Dead Sea Scroll widely reprinted "
                "in scholarly editions and translations; the Israel Museum photographs "
                "are public online since 2011. General web exposure for modern LLMs/VLMs "
                "is likely elevated compared to obscure archival manuscripts — disclose "
                "explicitly in benchmark notes."
            ),
        })

    pairs_path = out_dir / "source-pairs.jsonl"
    pairs_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
        encoding="utf-8",
    )

    draw_digest = hashlib.sha256(
        "\n".join(f"{r['page_id']}:{r['image_sha256']}:{r['truth_sha256']}" for r in rows).encode("utf-8")
    ).hexdigest()

    print(f"Staged {len(rows)} columns for {stratum} ({SOURCE}) into {out_dir}")
    print(f"Total lines: {total_lines} | Total chars (incl. LF): {total_chars}")
    print(f"Dropped rec='1': {total_rec} | Dropped non-ink tokens: {total_nonink}")
    print(f"Draw digest: {draw_digest}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--images",
        type=Path,
        default=Path(os.path.expanduser("~/Library/Caches/ArchiveSuiteRehearsal/clickthroughs/ancient-qumran-1qs-columns")),
    )
    ap.add_argument(
        "--dss-zip",
        type=Path,
        default=Path(os.path.expanduser("~/Library/Caches/ArchiveSuiteRehearsal/W52.ancient-qumran-1qs/etcbc-dss/master.zip")),
    )
    ap.add_argument(
        "--out",
        type=Path,
        default=Path(os.path.expanduser("~/Library/Caches/ArchiveSuiteRehearsal/W52.ancient-qumran-1qs/stage-N213")),
    )
    ap.add_argument("--stratum", default=STRATUM_DEFAULT)
    args = ap.parse_args()
    stage(args.images, args.dss_zip, args.out, args.stratum)


if __name__ == "__main__":
    main()
