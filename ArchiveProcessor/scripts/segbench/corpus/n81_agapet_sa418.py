#!/usr/bin/env python3
"""Freeze N81 from Agapet (Zenodo 15473122): Sinai Arabic 418 (1237 CE) Christian Arabic Synaxarion."""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import unicodedata
from urllib.request import Request, urlopen
import zipfile
import xml.etree.ElementTree as ET

from PIL import Image

ZENODO_RECORD_ID = "15473122"
ZENODO_RECORD_URL = f"https://zenodo.org/records/{ZENODO_RECORD_ID}"
ZENODO_ITEM_URL = f"https://zenodo.org/records/{ZENODO_RECORD_ID}/files/SA-418%20(13th%20cent).zip"
ZENODO_DOI = "10.5281/zenodo.15473122"
ZIP_NAME = "SA-418 (13th cent).zip"
ZIP_URL = f"https://zenodo.org/api/records/{ZENODO_RECORD_ID}/files/SA-418%20(13th%20cent).zip/content"
ZIP_MD5 = "4cf6ebb1be75511f59bd6c23726cfef0"
SOURCE = "zenodo-agapet-sinai-418"
COLLECTION = "Sinai Arabic 418 — Christian Arabic Melkite Synaxarion / Hagiography (St. Catherine's Monastery, Mount Sinai, 1237 CE)"

LICENCE = (
    "Agapet (Christian Arabic HTR Model) Training Datasets "
    "(Habib Ibrahim & Giovanni DiRusso, University of Tübingen / Harvard University; "
    "Zenodo 15473122, DOI 10.5281/zenodo.15473122): Creative Commons Attribution 4.0 International (CC BY 4.0). "
    "Archival images of Sinai Arabic 418 (St. Catherine's Monastery, Mount Sinai, Egypt); "
    "bench images stay outside the published bench (publish_image: false)."
)
CONVENTION = (
    "Single folio page of the 13th-century (1237 CE) Christian Arabic Melkite hagiographical / Synaxarion "
    "manuscript Sinai Arabic 418 (St. Catherine's Monastery, Mount Sinai, Egypt; Old Collection) in "
    "original-script Arabic Unicode from the gold-standard expert-corrected Agapet PAGE XML "
    "(no transliteration, no editorial brackets, no ASCII digits). Preserve transcribed running headers, "
    "catchwords, and marginal notes when included in the single TextRegion in PAGE XML ReadingOrder; "
    "collapse internal whitespace within each line to single spaces, and NFC-normalize."
)
CONTAMINATION = (
    "Not a CHURRO-DS source; see the N81 pre-freeze CHURRO-DS audit. "
    "Excluded: Agapet / Agapet13 and any Christian Arabic HTR model trained on Sinai Arabic 418 "
    "(Zenodo 15473122 / Transkribus Agapet suite)."
)

# Pinned 40 evenly-spaced strictly spotless single-region pages selected deterministically from
# 285 eligible pages out of 342 JPEG+PAGE-XML pairs with:
# - exact 1 non-empty TextRegion
# - 18..25 lines and >=600 chars
# - zero PUA, zero editorial brackets/ASCII punctuation, zero Latin letters, zero ASCII digits
# - Arabic letter ratio >= 0.999
READING_ORDER_RE = re.compile(r"readingOrder\s*\{\s*index\s*:\s*(\d+)\s*;")
BAD_CHARS = set("[]{}()<>⟦⟧/?*_#@$%^&+=|\\~`")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _md5_file(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _ro_idx(el: ET.Element, fallback: int) -> int:
    m = READING_ORDER_RE.search(el.attrib.get("custom", ""))
    return int(m.group(1)) if m else fallback


def _is_arabic_char(ch: str) -> bool:
    return ("\u0600" <= ch <= "\u06FF") or ("\u0750" <= ch <= "\u077F")


def _download_zip(dest: Path) -> None:
    if dest.exists() and _md5_file(dest) == ZIP_MD5:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = Request(ZIP_URL, headers={"User-Agent": "ArchiveSuite-Bench/1.0"})
    tmp = dest.with_suffix(".zip.part")
    with urlopen(req, timeout=300) as resp, tmp.open("wb") as out:
        for chunk in iter(lambda: resp.read(1 << 20), b""):
            out.write(chunk)
    got = _md5_file(tmp)
    if got != ZIP_MD5:
        raise ValueError(f"MD5 mismatch for {ZIP_NAME}: expected {ZIP_MD5}, got {got}")
    tmp.replace(dest)


def parse_page_xml(raw_xml: bytes, name: str) -> tuple[tuple[int, int], list[str], int]:
    root = ET.fromstring(raw_xml)
    page = root.find(".//{*}Page")
    if page is None:
        raise ValueError(f"{name}: missing <Page>")
    xml_size = (int(page.attrib["imageWidth"]), int(page.attrib["imageHeight"]))

    ro_map: dict[str, int] = {}
    for ref in page.findall(".//{*}RegionRefIndexed"):
        rid = ref.attrib.get("regionRef")
        if rid is not None:
            ro_map[rid] = int(ref.attrib.get("index", len(ro_map)))

    regions = list(page.findall("./{*}TextRegion"))
    regions.sort(
        key=lambda r: (
            ro_map.get(r.attrib.get("id", ""), 999),
            _ro_idx(r, 999),
        )
    )

    nonempty_regs = 0
    lines: list[str] = []
    for reg in regions:
        tls = list(reg.findall("./{*}TextLine"))
        tls_i = sorted((_ro_idx(tl, i), i, tl) for i, tl in enumerate(tls))
        reg_lines: list[str] = []
        for _, _, tl in tls_i:
            raw_line = tl.findtext("./{*}TextEquiv/{*}Unicode", "") or ""
            cleaned = " ".join(raw_line.split())
            if cleaned:
                reg_lines.append(cleaned)
        if not reg_lines:
            continue
        nonempty_regs += 1
        lines.extend(reg_lines)

    return xml_size, lines, nonempty_regs


def is_eligible(raw_xml: bytes, name: str, num: int) -> tuple[bool, dict]:
    xml_size, lines, nonempty_regs = parse_page_xml(raw_xml, name)
    if nonempty_regs != 1:
        return False, {}
    if not (18 <= len(lines) <= 25):
        return False, {}
    txt = unicodedata.normalize("NFC", "\n".join(lines))
    if len(txt) < 600:
        return False, {}
    if any(unicodedata.category(c) == "Co" for c in txt):
        return False, {}
    if any(c in BAD_CHARS for c in txt):
        return False, {}
    if any(("A" <= c <= "Z") or ("a" <= c <= "z") for c in txt):
        return False, {}
    if any(c.isascii() and c.isdigit() for c in txt):
        return False, {}
    alpha = sum(1 for c in txt if unicodedata.category(c).startswith("L"))
    arab = sum(1 for c in txt if _is_arabic_char(c) and unicodedata.category(c).startswith("L"))
    if alpha == 0 or (arab / alpha) < 0.999:
        return False, {}
    return True, {
        "num": num,
        "xml_size": xml_size,
        "lines": lines,
        "text": txt,
    }


def stage(zip_path: Path, stage_dir: Path, stratum: str = "N81", count: int = 40) -> dict:
    if _md5_file(zip_path) != ZIP_MD5:
        raise ValueError(f"MD5 mismatch for {zip_path}")
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    candidates = []
    with zipfile.ZipFile(zip_path) as zf:
        xml_names = sorted(n for n in zf.namelist() if n.endswith(".xml"))
        for xn in xml_names:
            stem = xn[:-4]
            num = int(stem.split("/")[-1].split("_")[0])
            ok, info = is_eligible(zf.read(xn), xn, num)
            if ok:
                info["xml_name"] = xn
                info["jpg_name"] = stem + ".jpeg"
                candidates.append(info)

        if len(candidates) < count:
            raise ValueError(f"Only {len(candidates)} eligible pages found, need {count}")

        chosen = [candidates[round(i * (len(candidates) - 1) / (count - 1))] for i in range(count)]

        draw_hasher = hashlib.sha256()
        manifest_rows = []
        source_pairs = []
        total_lines = 0
        total_chars = 0

        for info in chosen:
            img_bytes = zf.read(info["jpg_name"])
            with Image.open(BytesIO(img_bytes)) as im:
                if im.size != info["xml_size"]:
                    raise ValueError(
                        f"{info['jpg_name']}: image size {im.size} != XML size {info['xml_size']}"
                    )
                img_w, img_h = im.size
            page_id = f"sa418-{info['num']:04d}"
            img_rel = f"pages/{page_id}.jpg"
            txt_rel = f"pages/{page_id}.txt"
            txt_bytes = (info["text"] + "\n").encode("utf-8")

            (stage_dir / img_rel).write_bytes(img_bytes)
            (stage_dir / txt_rel).write_bytes(txt_bytes)

            img_sha = _sha256(img_bytes)
            txt_sha = _sha256(txt_bytes)
            draw_hasher.update(f"{page_id}:{img_sha}:{txt_sha}\n".encode("utf-8"))

            n_lines = len(info["lines"])
            n_chars = len(info["text"])
            total_lines += n_lines
            total_chars += n_chars

            row = {
                "stratum": stratum,
                "track": "breadth",
                "source": SOURCE,
                "page_id": page_id,
                "language": "Arabic (Christian Arabic)",
                "script": "Arab",
                "era": "Medieval (13th century)",
                "kind": "Handwritten hagiographical manuscript",
                "document_date": "1237",
                "document_type": "Hagiographical manuscript (Synaxarion)",
                "shelfmark": "Sinai Arabic 418",
                "library": "St. Catherine's Monastery, Mount Sinai",
                "collection": COLLECTION,
                "item_url": ZENODO_ITEM_URL,
                "reference_url": f"https://doi.org/{ZENODO_DOI}",
                "licence": LICENCE,
                "licence_permits_images": False,
                "convention": CONVENTION,
                "contamination": CONTAMINATION,
                "image_sha256": img_sha,
                "truth_sha256": txt_sha,
                "truth_tier": "external-human-verified",
                "truth_lines": n_lines,
                "truth_chars": n_chars,
                "width": img_w,
                "height": img_h,
                "publish_image": False,
                "publication_city": "Saint Catherine",
                "publication_country": "Egypt",
                "zip_member_jpg": info["jpg_name"],
                "zip_member_xml": info["xml_name"],
            }
            manifest_rows.append(row)
            source_pairs.append({
                "page_id": page_id,
                "source": SOURCE,
                "image_path": str(stage_dir / img_rel),
                "truth_path": str(stage_dir / txt_rel),
                "image_sha256": img_sha,
                "truth_sha256": txt_sha,
            })

    (stage_dir / "manifest-rows.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in manifest_rows),
        encoding="utf-8",
    )
    (stage_dir / "source-pairs.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in source_pairs),
        encoding="utf-8",
    )
    summary = {
        "stratum": stratum,
        "eligible_pool": len(candidates),
        "selected": len(chosen),
        "total_lines": total_lines,
        "total_chars": total_chars,
        "draw_sha256": draw_hasher.hexdigest(),
    }
    (stage_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--zip", type=Path, required=True, help="Path to SA-418 (13th cent).zip")
    ap.add_argument("--download", action="store_true", help="Download zip from Zenodo if missing")
    ap.add_argument("--stage", type=Path, required=True, help="Output stage directory")
    ap.add_argument("--stratum", default="N81")
    ap.add_argument("--count", type=int, default=40)
    args = ap.parse_args()
    if args.download:
        _download_zip(args.zip)
    summary = stage(args.zip, args.stage, stratum=args.stratum, count=args.count)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
