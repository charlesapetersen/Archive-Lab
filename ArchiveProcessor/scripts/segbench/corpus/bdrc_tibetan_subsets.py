#!/usr/bin/env python3
"""Stage Tibetan subsets from BDRC/tibetan-ocr-benchmark (CC0-1.0).

Supports:
  - blockprint-uchen: N216 (bo-type-xylograph) — 40 Good/Excellent woodblock pecha prints (height >= 350 px).
  - ms-gyuyig:        N217 (bo-hw-khyugyig-archival) — 25 Gyuyig (Khyugyig) cursive manuscripts (height >= 350 px).
"""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import unicodedata

from PIL import Image
import pyarrow.parquet as pq

HF_REPO = "BDRC/tibetan-ocr-benchmark"
HF_COMMIT = "a85ca425ba9fcb9c93e3e9fc934ae5bfad118e0f"
PARQUET_SIZE = 121619456
PARQUET_SHA256 = "989bc9658825a9d648ccbbeb9fd69d34dbb37df40ba26af2ef6b14ec110b6de6"
ITEM_URL = f"https://huggingface.co/datasets/{HF_REPO}"
REF_URL = f"https://huggingface.co/datasets/{HF_REPO}/tree/{HF_COMMIT}"

LICENCE = (
    "BDRC Tibetan OCR Evaluation Benchmark (open-access subset; BDRC & Dharmaduta, "
    f"Hugging Face {HF_REPO}@{HF_COMMIT}): Creative Commons CC0 1.0 Universal (public domain dedication). "
    "Images cataloged by Pentsok W. Rtsang / Buddhist Digital Resource Center (BDRC); "
    "human transcriptions produced by Dharmaduta (dharmaduta.in). "
    "Per BDRC's image-rights disclaimer, bench images stay outside the published bench (publish_image: false)."
)

CONFIGS = {
    "blockprint-uchen": {
        "item_url": f"https://huggingface.co/datasets/{HF_REPO}?subset=blockprints-uchen",
        "source": "bdrc-tibetan-ocr-benchmark-uchen-bp",
        "collection": "BDRC Tibetan OCR Evaluation Benchmark (open-access subset, CC0-1.0) — Uchen woodblock prints (blockprints), Medieval (15)-present",
        "era": "Medieval to Early Modern (15th c.–present)",
        "kind": "Woodblock pecha print (Uchen xylograph)",
        "document_date": "Medieval (15)-present",
        "document_type": "Tibetan woodblock pecha print (Uchen)",
        "convention": (
            "Full landscape pecha woodblock print (xylograph / par ma) leaf in Tibetan Uchen script (bod / Tibt) "
            "from BDRC/tibetan-ocr-benchmark (technology='blockprints', script='Uchen', script_4='Uchen', "
            "period='Medieval (15)-present', legibility in {'4 - Excellent', '3 - Good'}, height >= 350 px, "
            "deterministic draw of 40 pages: all 9 Excellent + first 31 Good by row ID). "
            "Original-script Tibetan Unicode (U+0F00–U+0FFF) only (no transliteration, >= 200 chars), "
            "NFC-normalized with trailing whitespace trimmed per line. "
            "Main text box only (marginalia and pagination excluded per BDRC/Dharmaduta convention). "
            "Original embedded JPEG/PNG bytes preserved without re-encoding."
        ),
        "audit_file": "n216-bdrc-tibetan-blockprint-churro-audit.json",
        "cap": 40,
        "min_height": 350,
    },
    "ms-gyuyig": {
        "item_url": f"https://huggingface.co/datasets/{HF_REPO}?subset=manuscripts-ume-gyuyig",
        "source": "bdrc-tibetan-ocr-benchmark-gyuyig-ms",
        "collection": "BDRC Tibetan OCR Evaluation Benchmark (open-access subset, CC0-1.0) — Ume/Gyuyig (Khyugyig) cursive manuscripts",
        "era": "Early Modern to Modern (15th c.–present; 20 of 25 dated 17th–present)",
        "kind": "Handwritten cursive manuscript (Tibetan Ume / Gyuyig)",
        "document_date": "15th c.–present (predominantly 18th c.–present)",
        "document_type": "Tibetan cursive manuscript (Gyuyig / Khyugyig)",
        "convention": (
            "Full-page Tibetan cursive manuscript (Ume / Gyuyig = Khyugyig rapid cursive) leaf (bod / Tibt) "
            "from BDRC/tibetan-ocr-benchmark (technology='manuscripts', script='Ume', script_4='Gyuyig', "
            "height >= 350 px, all 25 eligible pages). "
            "Original-script Tibetan Unicode (U+0F00–U+0FFF) only (no transliteration, >= 200 chars), "
            "NFC-normalized with trailing whitespace trimmed per line. "
            "Main text box only (marginalia and pagination excluded per BDRC/Dharmaduta convention). "
            "Original embedded JPEG/PNG bytes preserved without re-encoding."
        ),
        "audit_file": "n217-bdrc-tibetan-gyuyig-churro-audit.json",
        "cap": None,
        "min_height": 350,
    },
}


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _is_tibetan_or_ws(ch: str) -> bool:
    return ("\u0f00" <= ch <= "\u0fff") or ch.isspace()


def _clean_text(raw: str) -> str:
    txt = unicodedata.normalize("NFC", (raw or "").replace("\r\n", "\n").replace("\r", "\n"))
    lines = [ln.rstrip() for ln in txt.split("\n")]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines)


def _select(rows: list[dict], subset: str, min_height: int) -> list[tuple[str, dict, str, int, int, str]]:
    out = []
    for r in rows:
        if subset == "blockprint-uchen":
            if r.get("technology") != "blockprints":
                continue
            if r.get("script") != "Uchen" or r.get("script_4") != "Uchen":
                continue
            if r.get("legibility") not in ("4 - Excellent", "3 - Good"):
                continue
        elif subset == "ms-gyuyig":
            if r.get("technology") != "manuscripts":
                continue
            if r.get("script") != "Ume" or r.get("script_4") != "Gyuyig":
                continue
        else:
            raise ValueError(f"Unknown subset: {subset}")

        txt = _clean_text(r.get("transcription") or "")
        if len(txt) < 200 or not all(_is_tibetan_or_ws(c) for c in txt):
            continue

        raw_img = r["image"]["bytes"]
        with Image.open(BytesIO(raw_img)) as im:
            fmt = (im.format or "").upper()
            width, height = im.size
        if height < min_height:
            continue
        if fmt == "JPEG":
            ext = "jpg"
        elif fmt == "PNG":
            ext = "png"
        else:
            raise ValueError(f"Row {r['id']}: unexpected image format {fmt!r}")
        out.append((str(r["id"]), r, txt, width, height, ext))

    if subset == "blockprint-uchen":
        leg_rank = {"4 - Excellent": 0, "3 - Good": 1}
        out.sort(key=lambda item: (leg_rank.get(item[1].get("legibility"), 9), item[0]))
        out = out[:40]
        out.sort(key=lambda item: item[0])
    else:
        out.sort(key=lambda item: item[0])
    return out


def stage(parquet_path: Path, stage_dir: Path, subset: str, stratum: str) -> dict:
    if parquet_path.stat().st_size != PARQUET_SIZE:
        raise ValueError(f"Unexpected parquet size: {parquet_path.stat().st_size} != {PARQUET_SIZE}")
    actual_sha = _sha256_file(parquet_path)
    if actual_sha != PARQUET_SHA256:
        raise ValueError(f"Unexpected parquet sha256: {actual_sha} != {PARQUET_SHA256}")

    cfg = CONFIGS[subset]
    contamination = (
        "Dedicated hand-transcribed test evaluation benchmark (BDRC/tibetan-ocr-benchmark), "
        "distinct from the BDRC/ALL-BDRC-alignments training split. "
        f"Disjoint from N85 (Uchen manuscripts) by row ID and image SHA-256. "
        f"CHURRO-DS cbeaba69 audit recorded in {cfg['audit_file']}. "
        "Exclude BDRC/tibetan-ocr / Yigdzin checkpoints or any model trained or tuned on BDRC/tibetan-ocr-benchmark."
    )

    rows = pq.read_table(parquet_path).to_pylist()
    eligible = _select(rows, subset, cfg["min_height"])

    img_dir = stage_dir / "images"
    txt_dir = stage_dir / "truth"
    img_dir.mkdir(parents=True, exist_ok=True)
    txt_dir.mkdir(parents=True, exist_ok=True)

    manifest_rows = []
    source_pairs = []
    draw_hasher = hashlib.sha256()
    total_lines = 0
    total_chars = 0

    for row_id, r, txt, width, height, ext in eligible:
        raw_img = r["image"]["bytes"]
        page_id = f"bdrc-tibbench-{row_id}"
        img_rel = f"images/{page_id}.{ext}"
        txt_rel = f"truth/{page_id}.txt"
        txt_bytes = (txt + "\n").encode("utf-8")

        (stage_dir / img_rel).write_bytes(raw_img)
        (stage_dir / txt_rel).write_bytes(txt_bytes)

        img_sha = _sha256(raw_img)
        txt_sha = _sha256(txt_bytes)
        n_lines = len(txt.splitlines())
        n_chars = len(txt)
        total_lines += n_lines
        total_chars += n_chars

        draw_hasher.update(f"{page_id}\t{img_sha}\t{txt_sha}\n".encode("utf-8"))

        manifest_rows.append({
            "stratum": stratum,
            "track": "breadth",
            "source": cfg["source"],
            "page_id": page_id,
            "iso_639_3": "bod",
            "language": "Tibetan",
            "script": "Tibt",
            "era": cfg["era"],
            "kind": cfg["kind"],
            "document_date": r.get("period") or cfg["document_date"],
            "document_type": cfg["document_type"],
            "shelfmark": f"BDRC/tibetan-ocr-benchmark #{row_id}",
            "library": "Buddhist Digital Resource Center (BDRC)",
            "collection": cfg["collection"],
            "item_url": cfg["item_url"],
            "reference_url": REF_URL,
            "licence": LICENCE,
            "licence_permits_images": False,
            "convention": cfg["convention"],
            "contamination": contamination,
            "image_sha256": img_sha,
            "truth_sha256": txt_sha,
            "truth_tier": "external-human-verified",
            "truth_lines": n_lines,
            "truth_chars": n_chars,
            "width": width,
            "height": height,
            "publish_image": False,
            "legibility": r.get("legibility") or "",
            "rarity": r.get("rarity") or "",
            "parquet_row_id": row_id,
        })
        source_pairs.append({
            "page_id": page_id,
            "source": cfg["source"],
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
        "subset": subset,
        "selected": len(eligible),
        "total_lines": total_lines,
        "total_chars": total_chars,
        "draw_sha256": draw_hasher.hexdigest(),
    }
    (stage_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--parquet", type=Path, required=True)
    ap.add_argument("--stage", type=Path, required=True)
    ap.add_argument("--subset", choices=sorted(CONFIGS.keys()), required=True)
    ap.add_argument("--stratum", required=True)
    args = ap.parse_args()
    summary = stage(args.parquet, args.stage, subset=args.subset, stratum=args.stratum)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
