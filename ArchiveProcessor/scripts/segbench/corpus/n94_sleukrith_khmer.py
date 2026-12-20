#!/usr/bin/env python3
"""Freeze N94 from donavaly/SleukRith-Set v1.00: Khmer palm-leaf manuscripts (khm / Khmr)."""
import argparse
from collections import Counter
import hashlib
from io import BytesIO
import json
from pathlib import Path
import shutil
import unicodedata
import xml.etree.ElementTree as ET
import zipfile

from PIL import Image

STRATUM = "N94"
SOURCE = "sleukrith-set-v1.00-khmer-palm-leaf"
REPO_URL = "https://github.com/donavaly/SleukRith-Set"
PAPER_DOI = "https://doi.org/10.1145/3151509.3151510"
ANNO_ZIP_SIZE = 12298719
ANNO_ZIP_SHA256 = "83a8bd032ec8bdc268e9dd7cb2d6eb6800f78a6b7520b69de34b26dc7eae982a"
IMG_ZIP_SIZE = 1087101941
IMG_ZIP_SHA256 = "65f26e84cc83a90382d08f373d7cba558b6f4fd70ec2c5d40d8044b48fa6a62f"

COLLECTION = (
    "SleukRith-Set v1.00 Khmer palm-leaf manuscripts (Valy et al., HIP '17) — "
    "40 unique manuscripts across 6 Cambodian/EFEO archives"
)
ARCHIVE_NAMES = {
    "nl": "National Library of Cambodia (Phnom Penh)",
    "kandal": "Kandal provincial collection (Teuk Vil)",
    "sr": "Siem Reap provincial collection",
    "pp": "Phnom Penh provincial collection (Tuol Tum Poung)",
    "efeo": "Ecole francaise d'Extreme-Orient (EFEO)",
    "bi": "Buddhist Institute (Phnom Penh)",
}
LICENCE = (
    "SleukRith-Set v1.00 academic research deposit (donavaly/SleukRith-Set, "
    "Valy, Verleysen, Chhun & Burie, HIP '17, DOI 10.1145/3151509.3151510), "
    "digitized with permission/acknowledgment of NLC, EFEO, and Buddhist Institute. "
    "SEACrowd marks licence unknown; bench images stay outside the published bench "
    "(publish_image: false, licence_permits_images: false)."
)
CONVENTION = (
    "Full landscape Khmer palm-leaf manuscript leaf (sleuk rith) incised with stylus "
    "(khm / Khmr). Ground truth reconstructed deterministically from <WordAnno> "
    "diplomatic <Word label=\"...\"> (NOT label2 modernized spelling, NOT visual "
    "left-to-right <CharAnno> order) grouped by majority <Char lineid> and sorted "
    "by mean x coordinate, joined without inter-word spaces per Khmer orthography, "
    "NFC-normalized. Strict filter: >=98% <CharAnno> coverage inside <WordAnno>, "
    "pure Khmer Unicode (U+1780..U+17FF) plus whitespace, no split-glyph ១/២ "
    "ordering markers inside Khmer words, >=4 lines, >=150 chars, 1 leaf per unique "
    "manuscript across all 6 archives (all 9 non-NLC + top 31 NLC by coverage/length/stem). "
    "Margin foliation labels outside <WordAnno> are excluded per SleukRith convention. "
    "Original JPEG bytes preserved without re-encoding."
)
CONTAMINATION = (
    "churro-upstream-inventory.json lists upstream dataset 'sleuk' (624 rows: "
    "564 train, 30 dev, 30 test). Drawn strictly from the original "
    "donavaly/SleukRith-Set v1.00 deposit; pinned CHURRO-DS cbeaba69 audit recorded "
    "in n94-sleukrith-khmer-churro-audit.json. Exclude CHURRO-3B and any model "
    "trained or tuned on CHURRO-DS or SleukRith-Set."
)


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _is_khmer_or_ws(ch: str) -> bool:
    cp = ord(ch)
    return (0x1780 <= cp <= 0x17FF) or ch in " \t\u200b"


def _ms_id(stem: str) -> str:
    parts = stem.split("_")
    if len(parts) >= 4:
        return "_".join(parts[1:-1])
    return "_".join(parts[1:])


def _parse_xml(raw: bytes) -> dict | None:
    root = ET.fromstring(raw)
    chars: dict[str, tuple[int, float, float]] = {}
    line_ys: dict[int, list[float]] = {}
    for ch_el in root.findall("./CharAnno/Char"):
        cid = ch_el.attrib.get("id")
        lid = ch_el.attrib.get("lineid")
        polys = ch_el.findall("Poly")
        if cid is None or lid is None or not polys:
            continue
        lid_i = int(lid)
        xs = [float(p.attrib["x"]) for p in polys]
        ys = [float(p.attrib["y"]) for p in polys]
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        chars[cid] = (lid_i, mx, my)
        line_ys.setdefault(lid_i, []).append(my)
    if not chars:
        return None

    used: set[str] = set()
    line_words: dict[int, list[tuple[float, str]]] = {}
    bad_word = False
    split_marker = False
    nwords = 0
    for w_el in root.findall("./WordAnno/Word"):
        lbl = unicodedata.normalize("NFC", (w_el.attrib.get("label") or "").strip())
        if not lbl:
            continue
        cids = [ce.attrib.get("id") for ce in w_el.findall("CharInWord")]
        vc = [chars[c] for c in cids if c is not None and c in chars]
        if not vc:
            continue
        for c in cids:
            if c is not None and c in chars:
                used.add(c)
        maj_lid = Counter(v[0] for v in vc).most_common(1)[0][0]
        maj_xs = [v[1] for v in vc if v[0] == maj_lid]
        mean_x = sum(maj_xs) / len(maj_xs)
        line_words.setdefault(maj_lid, []).append((mean_x, lbl))
        nwords += 1
        if not all(_is_khmer_or_ws(c) for c in lbl):
            bad_word = True
        if len(lbl) > 1 and any(d in lbl for d in ("១", "២")) and any(0x1780 <= ord(c) <= 0x17D3 for c in lbl):
            split_marker = True

    cov = len(used) / len(chars)
    lines = [
        "".join(w for _, w in sorted(line_words[l], key=lambda x: x[0])).rstrip()
        for l in sorted(line_words.keys(), key=lambda l: sum(line_ys[l]) / len(line_ys[l]))
    ]
    text = unicodedata.normalize("NFC", "\n".join(lines))
    nchars = len(text)
    if cov < 0.98 or len(lines) < 4 or nchars < 150 or bad_word or split_marker:
        return None
    return {
        "cov": round(cov, 6),
        "nlines": len(lines),
        "nchars": nchars,
        "nwords": nwords,
        "text": text,
    }


def stage(anno_zip: Path, img_zip: Path, stage_dir: Path, stratum: str = STRATUM, keep_dir: Path | None = None) -> dict:
    if anno_zip.stat().st_size != ANNO_ZIP_SIZE:
        raise ValueError(f"Unexpected anno zip size: {anno_zip.stat().st_size} != {ANNO_ZIP_SIZE}")
    actual_anno_sha = _sha256_file(anno_zip)
    if actual_anno_sha != ANNO_ZIP_SHA256:
        raise ValueError(f"Unexpected anno zip sha256: {actual_anno_sha} != {ANNO_ZIP_SHA256}")
    if img_zip.stat().st_size != IMG_ZIP_SIZE:
        raise ValueError(f"Unexpected img zip size: {img_zip.stat().st_size} != {IMG_ZIP_SIZE}")
    actual_img_sha = _sha256_file(img_zip)
    if actual_img_sha != IMG_ZIP_SHA256:
        raise ValueError(f"Unexpected img zip sha256: {actual_img_sha} != {IMG_ZIP_SHA256}")

    strict = []
    with zipfile.ZipFile(anno_zip) as za:
        for xn in sorted(n for n in za.namelist() if n.lower().endswith(".xml")):
            stem = Path(xn).name.replace("_anno.xml", "")
            parsed = _parse_xml(za.read(xn))
            if parsed is None:
                continue
            parsed["stem"] = stem
            parsed["ms_id"] = _ms_id(stem)
            parsed["archive"] = stem.split("_")[1]
            parsed["xml_file"] = Path(xn).name
            parsed["img_file"] = f"{stem}.jpg"
            strict.append(parsed)

    by_ms: dict[str, dict] = {}
    for r in strict:
        k = r["ms_id"]
        if k not in by_ms or (r["cov"], r["nchars"], r["stem"]) > (by_ms[k]["cov"], by_ms[k]["nchars"], by_ms[k]["stem"]):
            by_ms[k] = r

    non_nl = sorted([r for r in by_ms.values() if r["archive"] != "nl"], key=lambda r: (r["archive"], r["stem"]))
    nl = sorted([r for r in by_ms.values() if r["archive"] == "nl"], key=lambda r: (-r["cov"], -r["nchars"], r["stem"]))
    drawn = non_nl + nl[:31]
    assert len(drawn) == 40, f"Expected 40 leaves, got {len(drawn)}"

    img_dir = stage_dir / "images"
    txt_dir = stage_dir / "truth"
    img_dir.mkdir(parents=True, exist_ok=True)
    txt_dir.mkdir(parents=True, exist_ok=True)

    manifest_rows = []
    source_pairs = []
    draw_hasher = hashlib.sha256()
    total_lines = 0
    total_chars = 0

    with zipfile.ZipFile(img_zip) as zi:
        img_map = {Path(n).name: n for n in zi.namelist() if n.lower().endswith(".jpg")}
        for r in drawn:
            raw_img = zi.read(img_map[r["img_file"]])
            with Image.open(BytesIO(raw_img)) as im:
                width, height = im.size
            page_id = f"sleukrith-{r['stem']}"
            img_rel = f"images/{page_id}.jpg"
            txt_rel = f"truth/{page_id}.txt"
            txt_bytes = (r["text"] + "\n").encode("utf-8")

            (stage_dir / img_rel).write_bytes(raw_img)
            (stage_dir / txt_rel).write_bytes(txt_bytes)

            img_sha = _sha256(raw_img)
            txt_sha = _sha256(txt_bytes)
            total_lines += r["nlines"]
            total_chars += r["nchars"]
            draw_hasher.update(f"{page_id}\t{img_sha}\t{txt_sha}\n".encode("utf-8"))

            manifest_rows.append({
                "stratum": stratum,
                "track": "breadth",
                "source": SOURCE,
                "page_id": page_id,
                "iso_639_3": "khm",
                "language": "Khmer",
                "script": "Khmr",
                "era": "Undated (historical palm-leaf manuscript)",
                "kind": "Handwritten palm-leaf manuscript (sleuk rith)",
                "document_date": "undated",
                "document_type": "Khmer palm-leaf manuscript (sleuk rith)",
                "shelfmark": r["stem"],
                "library": ARCHIVE_NAMES.get(r["archive"], r["archive"]),
                "collection": COLLECTION,
                "item_url": REPO_URL,
                "reference_url": PAPER_DOI,
                "licence": LICENCE,
                "licence_permits_images": False,
                "convention": CONVENTION,
                "contamination": CONTAMINATION,
                "image_sha256": img_sha,
                "truth_sha256": txt_sha,
                "truth_tier": "external-human-verified",
                "truth_lines": r["nlines"],
                "truth_chars": r["nchars"],
                "width": width,
                "height": height,
                "publish_image": False,
                "archive_code": r["archive"],
                "manuscript_id": r["ms_id"],
                "wordanno_coverage": r["cov"],
            })
            source_pairs.append({
                "page_id": page_id,
                "source": SOURCE,
                "image_path": str(stage_dir / img_rel),
                "truth_path": str(stage_dir / txt_rel),
                "image_sha256": img_sha,
                "truth_sha256": txt_sha,
            })

    (stage_dir / "manifest-rows.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in manifest_rows),
        encoding="utf-8",
    )
    (stage_dir / "source-pairs.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in source_pairs),
        encoding="utf-8",
    )
    summary = {
        "stratum": stratum,
        "selected": len(drawn),
        "unique_manuscripts": len({r["ms_id"] for r in drawn}),
        "archives": dict(Counter(r["archive"] for r in drawn)),
        "total_lines": total_lines,
        "total_chars": total_chars,
        "draw_sha256": draw_hasher.hexdigest(),
    }
    (stage_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    if keep_dir is not None:
        keep_dir.mkdir(parents=True, exist_ok=True)
        for sp in source_pairs:
            shutil.copy2(sp["image_path"], keep_dir / Path(sp["image_path"]).name)
            shutil.copy2(sp["truth_path"], keep_dir / Path(sp["truth_path"]).name)

    return summary


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--anno-zip", type=Path, required=True)
    ap.add_argument("--img-zip", type=Path, required=True)
    ap.add_argument("--stage", type=Path, required=True)
    ap.add_argument("--stratum", default=STRATUM)
    ap.add_argument("--keep", type=Path, default=None)
    args = ap.parse_args()
    summary = stage(args.anno_zip, args.img_zip, args.stage, stratum=args.stratum, keep_dir=args.keep)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
