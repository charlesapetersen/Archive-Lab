#!/usr/bin/env python3
"""Stage single days of Ibuka Kajinosuke's 1924 pocket diary (Meiji Gakuin Historical Museum, ADEAC).

The diary is pre-printed with one day to a page and two days to an opening. Each day's published
transcription links to its opening's image; the earlier date is the right page. The image is cropped to
that page's ruled area under the date header, found from the printed rules. The reference is the
published text as is: nothing is added, corrected or judged against a scan.
"""
from __future__ import annotations

import argparse
import collections
import datetime
import hashlib
import html
import io
import re
from pathlib import Path

from PIL import Image, ImageFilter

import extension_manifest as E

BASE = "https://adeac.jp/meijigakuin-sch-arch"
UNIT_URL = BASE + "/texthtml/d100350/mp01015570-200010/{}"
IMAGE_URL = "https://iiif.adeac.jp/iiif/3/1372055100%2F1201610448%2F{:03d}.tif/full/max/0/default.jpg"
ITEM_URL = BASE + "/catalog/mp01015570-200010"
VOLUME = "1201610448"
YEAR = 1924
MIN_CHARS = 40
PAGES = 30
# Days whose writing runs outside the crop (image screen only; no text was compared).
SPILLS = {"1924-01-17", "1924-02-16", "1924-02-18", "1924-02-20",
          "1924-01-26", "1924-02-07", "1924-03-08"}
KANJI = "〇一二三四五六七八九"
# The heading is the printed date and weekday, then the handwritten weather note.
DATE = re.compile(r"^([一二三四五六七八九十]+)月([一二三四五六七八九十]+)日（[月火水木金土日]）[ 　]*(.*)$")
# Editorial brackets, lacunae, unprintable characters and Latin letters.
EXCLUDE = re.compile(r"[［］〔〕【】□■￥A-Za-zＡ-Ｚａ-ｚ]|文字")


def number(s: str) -> int:
    if "十" not in s:
        return KANJI.index(s)
    tens, _, ones = s.partition("十")
    return (KANJI.index(tens) if tens else 1) * 10 + (KANJI.index(ones) if ones else 0)


def units(source: Path) -> list[dict]:
    """Every dated entry in the saved unit pages, with the opening its page links to."""
    out = []
    for path in sorted(source.glob("ht*")):
        raw = path.read_bytes()
        page = raw.decode("utf-8")
        block = re.search(r'class="ht-main-content[^>]*>(.*?)原本の画像', page, re.S)
        link = re.search(VOLUME + r"/uv#\?#&cv=(\d+)", page)
        if not block or not link:
            continue  # end matter, not a diary day
        entry = None
        for para in re.findall(r"<p>(.*?)</p>", block.group(1), re.S):
            text = html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>", "\n", para))).strip()
            lines = [s for line in text.split("\n") if (s := " ".join(line.split()))]
            if not lines:
                continue
            date = DATE.match(lines[0])
            if date:
                entry = {"date": datetime.date(YEAR, number(date[1]), number(date[2])),
                         "canvas": int(link.group(1)), "unit": path.name,
                         "sha": hashlib.sha256(raw).hexdigest(),
                         "lines": [s for s in (date[3], *lines[1:]) if s]}
                out.append(entry)
            elif entry:
                entry["lines"] += lines
    return out


def eligible(source: Path) -> list[dict]:
    openings = collections.defaultdict(list)
    for entry in units(source):
        openings[entry["canvas"]].append(entry)
    out = []
    for _, pair in sorted(openings.items()):
        pair.sort(key=lambda e: e["date"])
        # An opening with one dated entry does not say which side it is on.
        if len(pair) != 2 or (pair[1]["date"] - pair[0]["date"]).days != 1:
            continue
        for side, entry in zip(("right", "left"), pair):
            text = "\n".join(entry["lines"])
            if len(text) >= MIN_CHARS and not EXCLUDE.search(text) and entry["date"].isoformat() not in SPILLS:
                out.append({**entry, "side": side, "text": text})
    return out


def rules(mask: Image.Image, length: int) -> list[tuple[int, int, int]]:
    """(row, start, end) of each row group of a 0/255 mask holding a dark run of at least `length`."""
    width, height = mask.size
    data = mask.tobytes()
    groups: list[list[tuple[int, int, int]]] = []
    for y in range(height):
        row = data[y * width:(y + 1) * width]
        run = max(row.split(b"\0"), key=len)
        if len(run) >= length:
            start = row.find(run)
            found = (y, start, start + len(run))
            if not groups or y - groups[-1][-1][0] > 1:
                groups.append([found])
            else:
                groups[-1].append(found)
    return [max(group, key=lambda g: g[2] - g[1]) for group in groups]


def page_box(spread: Image.Image, side: str) -> tuple[int, int, int, int]:
    """One day's printed frame under the date header."""
    width, height = spread.size
    left = width // 2 if side == "right" else 0
    half = spread.crop((left, 0, left + width // 2, height)).convert("L")
    # The max filter lets a slightly skewed rule still read as one run.
    mask = half.point(lambda v: 255 if v < 170 else 0).filter(ImageFilter.MaxFilter(9))
    rows = rules(mask, int(width * 0.22))
    # The frame's bottom rule prints solid; the header rules often break.
    bottom = next((r for r in rows if 1690 <= r[0] <= 1800), None)
    if not bottom or not 780 <= bottom[2] - bottom[1] <= 880:
        raise ValueError(f"printed bottom rule not found on the {side} page: {rows}")
    # The header foot sits 1340 px above it. The side columns hold writing too, so keep the whole frame.
    # Strokes overrun the side rules by a few pixels.
    return left + bottom[1] - 8, bottom[0] - 1340, left + bottom[2] + 8, bottom[0] + 6


def build(source: Path, images: Path, out: Path, stratum: str) -> list[dict]:
    pages = []
    for entry in E.even_sample(eligible(source), PAGES):
        number_ = entry["canvas"] + 1
        raw = (images / f"{number_:03d}.jpg").read_bytes()
        spread = Image.open(io.BytesIO(raw))
        box = page_box(spread, entry["side"])
        buffer = io.BytesIO()
        spread.crop(box).convert("RGB").save(buffer, "JPEG", quality=95)
        date = entry["date"].isoformat()
        pages.append(E.StagedPage(
            date,
            buffer.getvalue(),
            entry["text"],
            fields={
                "document_date": date,
                "item_url": ITEM_URL,
                "reference_url": UNIT_URL.format(entry["unit"]),
                "image_url": IMAGE_URL.format(number_),
                "source_reference": f"{VOLUME} image {number_}, {entry['side']} page",
                "source_metadata_sha256": entry["sha"],
                "source_image_sha256": hashlib.sha256(raw).hexdigest(),
                "crop_box": list(box),
                "truth_lines": len(entry["lines"]),
            },
        ))
    return E.stage_stratum(out, pages, fields={
        "stratum": stratum,
        "track": "depth",
        "source": "meiji-gakuin-ibuka-diary",
        "collection": "Ibuka Kajinosuke diaries (Meiji Gakuin Historical Museum)",
        "language": "Japanese",
        "script": "Jpan",
        "kind": "Taisho pocket diary in vertical cursive pen or brush, kanji and katakana, 1924",
        "era": "1924 (Taisho)",
        "document_type": "diary",
        "publication_city": "not applicable (manuscript)",
        "publication_country": "Japan",
        "licence": "CC BY 4.0 (catalogue item, Meiji Gakuin Historical Museum Digital Archives).",
        "licence_permits_images": True,
        "convention": (
            "Edition transcription of the museum's editorial committee: punctuation and line breaks are "
            "editorial, kanji are in common forms, ligatures are expanded, kana spelling as written. The "
            "printed date and weekday are outside the crop and removed from the reference; the handwritten "
            "weather note is kept. Printed cell labels (weather, temperature, notes and two side-column "
            "headings) are inside the crop and not all in the reference. Entries with editorial brackets, "
            "lacunae or Latin letters, and days whose writing leaves the frame, are not drawn. NFC."
        ),
        "contamination": (
            "Also printed in the museum's edition of the diary; web transcription public; "
            "no CHURRO-DS pre-check match."
        ),
    }, normalize="NFC")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", type=Path, required=True)
    ap.add_argument("--images", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--stratum", required=True)
    args = ap.parse_args()
    build(args.source, args.images, args.out, args.stratum)
