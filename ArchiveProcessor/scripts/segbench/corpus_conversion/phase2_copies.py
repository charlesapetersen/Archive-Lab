"""Compare the copied new-material folders as pictures, and choose the one copy of each page Stage 4 converts.

Many Cold Storage folders repeat a folder in `JPEGS/` with different image bytes. `phase2_segment.link_twins` pairs
the pages by file name and OCR text; the owner's rule (2026-12-23) is that this is not enough to skip a page. Here
each pair's upright kit images are compared as pictures. Where they show the same page, the file with the larger image
is kept and the other is listed as skipped. Where they do not, or an image cannot be read, both are converted.

    uv run --with pymupdf --with pillow --with numpy python phase2_copies.py run        # resumable
    uv run --with pymupdf --with pillow --with numpy python phase2_copies.py summary

It writes `stage3/copied-pages.jsonl` (one measurement per pair) and `stage3/copied-pages.json` (the decisions, for
Stage 4 to fold into its manifest). Sources are only read; nothing is deleted.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import io
import json
import os
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from inventory import atomic_json, private_destination  # noqa: E402
from phase2_metadata import (  # noqa: E402
    DEFAULT_KIT, DEFAULT_STAGE1, DEFAULT_STAGE2, DEFAULT_STAGE3, _drain_requested, _touch_heartbeat, load_kit_doc_pages,
)
from phase2_segment import Reader, Strip, link_twins, load_targets  # noqa: E402

EDGE = 640
TILE = 80
ASPECT = 0.03            # the two pictures' proportions may differ by this much
WHOLE_MIN = 0.90         # correlation over the whole picture
TILE_MIN = 0.60          # and in every part of it that holds any detail, so a slip or a note over the page fails
TILE_DETAIL = 6.0        # grey-level spread below which a part is blank paper
SHIFT = 6                # pixels one copy may be offset from the other at this size


def grey(raw: bytes) -> Image.Image:
    with Image.open(io.BytesIO(raw)) as image:
        image.draft("L", (EDGE * 2, EDGE * 2))
        image = image.convert("L")
    image.thumbnail((EDGE, EDGE), Image.Resampling.LANCZOS)
    return image


def correlation(a: np.ndarray, b: np.ndarray) -> float:
    a, b = a - a.mean(), b - b.mean()
    size = float(np.sqrt((a * a).sum() * (b * b).sum()))
    return float((a * b).sum() / size) if size else 0.0


def shifted(a: np.ndarray, b: np.ndarray, dy: int, dx: int) -> tuple[np.ndarray, np.ndarray]:
    h, w = a.shape
    return (a[max(0, dy):h + min(0, dy), max(0, dx):w + min(0, dx)],
            b[max(0, -dy):h + min(0, -dy), max(0, -dx):w + min(0, -dx)])


def compare(raw_a: bytes, raw_b: bytes) -> dict:
    """How alike two pictures are: the whole page's correlation and that of its least alike part."""
    first, second = grey(raw_a), grey(raw_b)
    best = {"same": False, "whole": -1.0, "part": -1.0, "turn": 0, "reason": "different proportions"}
    for turn in (0, 90, 180, 270):
        turned = second.rotate(-turn, expand=True) if turn else second
        if abs(turned.width / turned.height * first.height / first.width - 1) > ASPECT:
            continue
        blur = ImageFilter.GaussianBlur(1.2)
        a = np.asarray(first.filter(blur), dtype=np.float32)
        b = np.asarray(turned.resize(first.size, Image.Resampling.LANCZOS).filter(blur), dtype=np.float32)
        offsets = [(dy, dx) for dy in range(-SHIFT, SHIFT + 1, 2) for dx in range(-SHIFT, SHIFT + 1, 2)]
        coarse = max(offsets, key=lambda o: correlation(*(x[::2, ::2] for x in shifted(a, b, *o))))
        near = [(coarse[0] + dy, coarse[1] + dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1)]
        a, b = shifted(a, b, *max(near, key=lambda o: correlation(*shifted(a, b, *o))))
        whole = correlation(a, b)
        if whole <= best["whole"]:
            continue
        parts = [1.0]
        for y in range(0, a.shape[0] - TILE + 1, TILE):
            for x in range(0, a.shape[1] - TILE + 1, TILE):
                p, q = a[y:y + TILE, x:x + TILE], b[y:y + TILE, x:x + TILE]
                if max(p.std(), q.std()) >= TILE_DETAIL:
                    parts.append(correlation(p, q))
        best = {"whole": round(whole, 4), "part": round(min(parts), 4), "turn": turn, "detail": len(parts) - 1}
        best["same"] = whole >= WHOLE_MIN and best["part"] >= TILE_MIN and best["detail"] > 0
        best["reason"] = None if best["same"] else "different pictures" if best["detail"] else "blank pages"
        if whole >= WHOLE_MIN:
            break
    return best


def source_of(manifest: dict, entry: dict) -> tuple[Path, dict]:
    """The file Stage 4 converts, as phase2_rotation.page_sources reads it."""
    if "jpeg" in entry:
        return Path(manifest["backupRoot"]) / entry["jpeg"]["manifestPath"], entry["jpeg"]
    return Path(manifest["sourceRootByTree"][entry["sourceTree"]]) / entry["manifestPath"], entry


def image_size(path: Path) -> list[int]:
    """The scan's own pixels, largest edge first, so a turned copy measures the same."""
    if path.suffix.lower() == ".pdf":
        import pymupdf
        with pymupdf.open(path) as document:
            sizes = [(info["width"], info["height"]) for info in document[0].get_image_info()]
        width, height = max(sizes, key=lambda s: s[0] * s[1])
    else:
        try:
            with Image.open(path) as image:
                width, height = image.size
        except OSError:   # HEIC, which the packer reads through sips
            from pages import pixels
            width, height = pixels(path, 0).size
    return sorted((width, height), reverse=True)


def pairs_of(targets) -> list[tuple]:
    """(copy, its original) for every page link_twins matched; an original is never itself a copy."""
    return [(strip.pages[i], other.pages[j]) for target in targets for strip in target.units if isinstance(strip, Strip)
            for i, (other, j) in sorted(strip.twins.items())]


def measure(copy, original, reader: Reader) -> dict:
    row = {"copy": copy.uuid, "original": original.uuid, "copySHA": copy.sha, "originalSHA": original.sha}
    try:
        if copy.sha == original.sha:
            return {**row, "same": True, "whole": 1.0, "part": 1.0, "turn": 0, "reason": None}
        return {**row, **compare(reader.image(original.sha), reader.image(copy.sha))}
    except Exception as error:   # an unreadable picture is not a match: both files are converted
        return {**row, "same": False, "reason": f"{type(error).__name__}: {error}"[:200]}


def read_rows(path: Path) -> dict[tuple[str, str], dict]:
    rows = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8").split("\n"):
            try:
                row = json.loads(line)
            except ValueError:   # blank or cut off
                continue
            rows[row["copySHA"], row["originalSHA"]] = row
    return rows


def decide(manifest: dict, pairs: list[tuple], rows: dict, size=image_size) -> dict:
    """Keep the largest image of each page's matching files; list the rest with what they are skipped for."""
    entries = {e["documentUUID"]: e for e in manifest["entries"] if e.get("documentUUID")}
    groups: dict[str, list[dict]] = defaultdict(list)
    skipped, both = [], []
    for copy, original in pairs:
        row = {**rows[copy.sha, original.sha], "copy": copy.uuid, "original": original.uuid}
        if row["same"]:
            groups[original.uuid].append(row)
        else:
            both.append({"documentUUID": copy.uuid, "derivedRelativePath": entries[copy.uuid]["derivedRelativePath"],
                         "originalUUID": original.uuid,
                         "originalPath": entries[original.uuid]["derivedRelativePath"],
                         **{k: row.get(k) for k in ("reason", "whole", "part")}})
    for original, matches in groups.items():
        members = []
        for uuid in [original, *(m["copy"] for m in matches)]:
            path, item = source_of(manifest, entries[uuid])
            pixels = size(path)
            members.append((pixels[0] * pixels[1], item["bytes"], uuid == original, uuid, pixels))
        kept = max(members)
        for member in members:
            uuid = member[3]
            if uuid == kept[3]:
                continue
            match = next((m for m in matches if m["copy"] == uuid), matches[0])
            skipped.append({
                "documentUUID": uuid, "manifestPath": source_of(manifest, entries[uuid])[1]["manifestPath"],
                "derivedRelativePath": entries[uuid]["derivedRelativePath"], "pixels": member[4], "bytes": member[1],
                "keptUUID": kept[3], "keptManifestPath": source_of(manifest, entries[kept[3]])[1]["manifestPath"],
                "keptDerivedRelativePath": entries[kept[3]]["derivedRelativePath"],
                "keptPixels": kept[4], "keptBytes": kept[1],
                "tagsOnlyOnSkipped": sorted(set(entries[uuid].get("tags") or []) - set(entries[kept[3]].get("tags") or [])),
                "whole": match["whole"], "part": match["part"],
            })
    return {"skipped": sorted(skipped, key=lambda r: r["derivedRelativePath"]),
            "convertBoth": sorted(both, key=lambda r: r["derivedRelativePath"])}


def run(state: Path, stage2: Path, kit: Path, stage3: Path, *, limit: int | None = None, workers: int = 4) -> dict:
    manifest = json.loads((state / "phase2-manifest.json").read_bytes())
    reader = Reader(stage2, kit)
    targets = load_targets(manifest, load_kit_doc_pages(kit))
    link_twins(targets, reader.text)
    pairs = pairs_of(targets)
    path = stage3 / "copied-pages.jsonl"
    rows = read_rows(path)
    todo = list({(c.sha, o.sha): (c, o) for c, o in pairs if (c.sha, o.sha) not in rows}.values())
    todo.sort(key=lambda p: reader.members.get(p[0].sha, ("", 0, 0))[:2])   # disk order
    todo = todo[:limit]
    with ThreadPoolExecutor(workers) as pool, path.open("a", encoding="utf-8") as out:
        for start in range(0, len(todo), 100):
            if _drain_requested():
                break
            for row in pool.map(lambda p: measure(*p, reader), todo[start:start + 100]):
                rows[row["copySHA"], row["originalSHA"]] = row
                out.write("\n" + json.dumps(row))
            out.flush()
            _touch_heartbeat()
            print(f"[{min(start + 100, len(todo))}/{len(todo)}]", flush=True)
    left = sum((c.sha, o.sha) not in rows for c, o in pairs)
    if left:
        return {"pairs": len(pairs), "left": left}
    result = {"schema": 1, "item": "W49.colab-corpus-convert-full",
              "rule": {"wholeMin": WHOLE_MIN, "partMin": TILE_MIN, "aspect": ASPECT, "edge": EDGE, "tile": TILE},
              "pairs": len(pairs), **decide(manifest, pairs, rows)}
    atomic_json(stage3 / "copied-pages.json", result)
    return summary(stage3)


def summary(stage3: Path) -> dict:
    result = json.loads((stage3 / "copied-pages.json").read_bytes())
    return {"pairs": result["pairs"], "skipped": len(result["skipped"]), "convertBoth": len(result["convertBoth"]),
            "why": dict(Counter(r["reason"] for r in result["convertBoth"])),
            "skippedBytes": sum(r["bytes"] for r in result["skipped"]),
            "keptIsLarger": sum(r["keptPixels"] > r["pixels"] for r in result["skipped"]),
            "withTagsToCarry": sum(bool(r["tagsOnlyOnSkipped"]) for r in result["skipped"])}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("run", "summary"))
    parser.add_argument("--state", type=Path, default=DEFAULT_STAGE1)
    parser.add_argument("--stage2", type=Path, default=DEFAULT_STAGE2)
    parser.add_argument("--kit", type=Path, default=DEFAULT_KIT)
    parser.add_argument("--out", type=Path, default=DEFAULT_STAGE3)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    os.umask(0o077)
    out = private_destination(args.out)
    print(json.dumps(summary(out) if args.command == "summary" else
                     run(args.state, args.stage2, args.kit, out, limit=args.limit, workers=args.workers), indent=1))


if __name__ == "__main__":
    main()
