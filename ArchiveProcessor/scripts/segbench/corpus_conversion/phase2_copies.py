"""Compare the copied new-material folders as pictures, and choose the one copy of each page Stage 4 converts.

Many Cold Storage folders repeat a folder in `JPEGS/` with different image bytes. `phase2_segment.link_twins` pairs
the pages by file name and OCR text; the owner's rule (2026-12-23) is that this is not enough to skip a page. Here
each pair's upright kit images are laid over each other and compared as pictures; one of them has often been cropped
and straightened by scanning software. Where they show the same page, one file keeps its place in
the archive and takes the larger image of the two, and the other is listed as skipped. The place that is kept is
always the original strip's (or the main corpus's), so a document's pages are never divided between two folders, and a
main-corpus file is never skipped. Where the pictures differ, an image cannot be read, or the larger image crops away
part of what another shows, both files are converted.

    uv run --with pymupdf --with pillow --with numpy --with opencv-python-headless python phase2_copies.py run        # resumable
    uv run --with pymupdf --with pillow --with numpy --with opencv-python-headless python phase2_copies.py summary

It writes `stage3/copied-pages.jsonl` (one measurement per pair) and `stage3/copied-pages.json` (the decisions, for
Stage 4 to fold into its manifest). Sources are only read; nothing is deleted.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import fcntl
import io
import json
import os
from pathlib import Path
import sys

import cv2
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from inventory import atomic_json, private_destination  # noqa: E402
from phase2_metadata import (  # noqa: E402
    DEFAULT_KIT, DEFAULT_STAGE1, DEFAULT_STAGE2, DEFAULT_STAGE3, _drain_requested, _touch_heartbeat, load_kit_doc_pages,
)
from phase2_segment import Reader, Strip, link_twins, load_targets  # noqa: E402

EDGE = 1000
TILE = 80
REACH = 20               # pixels a part may sit from where the page's alignment puts it (a flattened page curl)
FEATURES = 3000
AGREE_MIN = 15           # details that must sit in the same arrangement in both pictures
TILE_DETAIL = 6.0        # grey-level spread below which a part is blank paper
CONTRAST_MIN = 0.25      # a part this much fainter in one picture than in the other is not the same part
FILL_MAX = 0.20          # filled corners are never more of the picture than this
MEASURE = [EDGE, TILE, REACH, FEATURES, AGREE_MIN, TILE_DETAIL, CONTRAST_MIN, FILL_MAX]   # a measurement made any other way is made again
TILE_MIN = 0.70          # correlation of every part that holds any detail, so a slip or a note over the page fails
COVER_MIN = 0.97         # share of each picture the image that is used must show
cv2.setNumThreads(1)     # the pages themselves run in parallel


def load(raw: bytes) -> tuple[np.ndarray, np.ndarray]:
    """The picture in grey, and a mask that leaves out what scanning software filled in when it straightened it."""
    with Image.open(io.BytesIO(raw)) as image:
        image.draft("RGB", (EDGE, EDGE))
        image = image.convert("RGB")
    image.thumbnail((EDGE, EDGE), Image.Resampling.LANCZOS)
    colour = np.asarray(image)
    height, width = colour.shape[:2]
    neutral = np.ptp(colour.astype(np.int16), axis=2) <= 3
    green = colour[..., 1].astype(np.int16)
    fill = np.zeros((height, width), np.uint8)
    for y, x in ((0, 0), (0, width - 1), (height - 1, 0), (height - 1, width - 1)):
        if neutral[y, x] and 60 <= green[y, x] <= 235:
            flat = (neutral & (np.abs(green - green[y, x]) <= 3)).astype(np.uint8)
            labels = cv2.connectedComponents(flat, connectivity=4)[1]
            fill |= (labels == labels[y, x]).astype(np.uint8)
    if fill.mean() > FILL_MAX:   # a flat scan's own paper, not a filled corner
        fill[:] = 0
    return cv2.cvtColor(colour, cv2.COLOR_RGB2GRAY), 1 - cv2.dilate(fill, np.ones((7, 7), np.uint8))


def starts(length: int) -> list[int]:
    """Where the parts begin along one side. The last one reaches the edge, overlapping its neighbour if it must."""
    return sorted({*range(0, length - TILE + 1, TILE), max(0, length - TILE)})


def verdict(row: dict) -> str | None:
    """Why the two pictures are not the same page, or None when they are."""
    if row.get("reason"):
        return row["reason"]
    if not row["detail"]:
        return "blank pages"
    return None if row["part"] >= TILE_MIN else "different pictures"


def align(a: np.ndarray, mask_a: np.ndarray, b: np.ndarray, mask_b: np.ndarray) -> tuple[np.ndarray | None, int]:
    """The transform that lays `b` over `a`, from details both show in the same arrangement, and how many agree."""
    sift = cv2.SIFT_create(FEATURES)
    (points_a, marks_a), (points_b, marks_b) = sift.detectAndCompute(a, mask_a), sift.detectAndCompute(b, mask_b)
    if min(len(points_a), len(points_b)) < AGREE_MIN:
        return None, 0
    found = [m[0] for m in cv2.BFMatcher().knnMatch(marks_b, marks_a, k=2)
             if len(m) == 2 and m[0].distance < 0.75 * m[1].distance]
    if len(found) < AGREE_MIN:
        return None, len(found)
    onto, agree = cv2.findHomography(np.float32([points_b[m.queryIdx].pt for m in found]),
                                     np.float32([points_a[m.trainIdx].pt for m in found]),
                                     cv2.USAC_MAGSAC, 3.0, maxIters=5000, confidence=0.999)
    count = int(agree.sum()) if onto is not None else 0
    return (onto if count >= AGREE_MIN and abs(np.linalg.det(onto)) > 1e-3 else None), count


def compare(raw_a: bytes, raw_b: bytes) -> dict:
    """Lay the second picture over the first. How much of each the other shows, and how alike the least alike part is.

    One copy is often cropped, straightened or flattened by scanning software, so the pictures are aligned first."""
    (a, mask_a), (b, mask_b) = load(raw_a), load(raw_b)
    onto, agree = align(a, mask_a, b, mask_b)
    if onto is None:
        return {"agree": agree, "reason": "too little detail in common"}
    height, width = a.shape
    laid = cv2.warpPerspective(b, onto, (width, height), borderMode=cv2.BORDER_REPLICATE)
    shared = mask_a & cv2.warpPerspective(mask_b, onto, (width, height), flags=cv2.INTER_NEAREST)
    back = mask_b & cv2.warpPerspective(mask_a, np.linalg.inv(onto), b.shape[::-1], flags=cv2.INTER_NEAREST)
    inside = cv2.erode(shared, np.ones((13, 13), np.uint8), borderType=cv2.BORDER_REPLICATE)
    first, second = (cv2.GaussianBlur(x, (0, 0), 2).astype(np.float32) for x in (a, laid))
    room = cv2.copyMakeBorder(second, REACH, REACH, REACH, REACH, cv2.BORDER_REPLICATE)
    parts = []
    for y in starts(height):
        for x in starts(width):
            here = np.s_[y:y + TILE, x:x + TILE]
            seen, p, q = inside[here].astype(bool), first[here], second[here]
            if seen.mean() < 0.3:
                continue
            fainter, stronger = sorted((float(p[seen].std()), float(q[seen].std())))
            if stronger < TILE_DETAIL:
                continue
            if fainter < CONTRAST_MIN * stronger:
                parts.append(0.0)
                continue
            found = cv2.matchTemplate(room[y:y + TILE + 2 * REACH, x:x + TILE + 2 * REACH], p, cv2.TM_CCOEFF_NORMED,
                                      mask=seen.astype(np.float32))
            parts.append(min(1.0, float(np.where(np.isfinite(found), found, -1).max())))
    return {"agree": agree, "part": round(min(parts, default=-1.0), 4), "detail": len(parts),
            "turn": round(float(np.degrees(np.arctan2(onto[1, 0], onto[0, 0]))) / 90) % 4 * 90,
            "originalShown": round(float(shared.sum() / max(1, mask_a.sum())), 4),
            "copyShown": round(float(back.sum() / max(1, mask_b.sum())), 4)}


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
        if not sizes:
            from pages import pixels
            sizes = [pixels(path, 0).size]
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
    """(copy, its original) for every page link_twins matched. A near-blank page can be linked to a page that is a copy
    itself; it is compared with the first original, so an original is never listed as a copy."""
    pairs = []
    for strip in (u for target in targets for u in target.units if isinstance(u, Strip)):
        for i, (other, j) in sorted(strip.twins.items()):
            while j in other.twins:
                other, j = other.twins[j]
            pairs.append((strip.pages[i], other.pages[j]))
    return pairs


def measure(copy, original, reader: Reader) -> dict:
    row = {"copySHA": copy.sha, "originalSHA": original.sha, "measure": MEASURE}
    if copy.sha == original.sha:
        return {**row, "part": 1.0, "turn": 0, "detail": 1, "originalShown": 1.0, "copyShown": 1.0}
    try:
        pictures = [reader.image(original.sha), reader.image(copy.sha)]
    except OSError:   # the disk, not the picture: stop, and a rerun measures the pair again
        raise
    except Exception as error:
        return {**row, "reason": f"{type(error).__name__}: {error}"[:200]}
    try:
        return {**row, **compare(*pictures)}
    except Exception as error:   # an unreadable picture is not a match: both files are converted
        return {**row, "reason": f"{type(error).__name__}: {error}"[:200]}


def read_rows(path: Path) -> dict[tuple[str, str], dict]:
    rows = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8").split("\n"):
            try:
                row = json.loads(line)
            except ValueError:   # blank or cut off
                continue
            if row.get("measure") == MEASURE:
                rows[row["copySHA"], row["originalSHA"]] = row
    return rows


def decide(manifest: dict, pairs: list[tuple], rows: dict, size=image_size) -> dict:
    """One place is kept for each page's matching files, and the largest of their images fills it."""
    entries = {e["documentUUID"]: e for e in manifest["entries"] if e.get("documentUUID")}
    groups: dict[str, list[tuple[str, dict]]] = defaultdict(list)
    skipped, both, images = [], [], []

    def convert_both(uuid: str, original: str, row: dict, reason: str) -> None:
        both.append({"documentUUID": uuid, "derivedRelativePath": entries[uuid]["derivedRelativePath"],
                     "originalUUID": original, "originalPath": entries[original]["derivedRelativePath"],
                     "reason": reason, **{k: row.get(k) for k in ("part", "originalShown", "copyShown")}})

    def described(uuid: str) -> dict:
        path, item = source_of(manifest, entries[uuid])
        return {"documentUUID": uuid, "derivedRelativePath": entries[uuid]["derivedRelativePath"],
                "manifestPath": item["manifestPath"], "pixels": size(path), "bytes": item["bytes"]}

    for copy, original in pairs:
        row = rows[copy.sha, original.sha]
        if reason := verdict(row):
            convert_both(copy.uuid, original.uuid, row, reason)
        else:
            groups[original.uuid].append((copy.uuid, row))
    for original, matches in groups.items():
        measured = dict(matches)
        for uuid in (original, *measured):
            source_of(manifest, entries[uuid])[0].stat()   # a missing volume stops the run
        try:
            members = [described(uuid) for uuid in (original, *measured)]
        except Exception as error:   # a file that cannot be measured is never a reason to drop another
            if isinstance(error, OSError) and error.errno:   # the disk's fault, not the file's
                raise
            for uuid, row in matches:
                convert_both(uuid, original, row, f"{type(error).__name__}: {error}"[:200])
            continue
        kept = next((m for m in members if not entries[m["documentUUID"]].get("newMaterial")), members[0])
        larger = max(members, key=lambda m: (m["pixels"][0] * m["pixels"][1], m["bytes"], m is kept))
        # A copy is only ever measured against the original, so what one copy shows of another goes through it.
        shown = {uuid: row["copyShown"] for uuid, row in matches} | {original: 1.0}
        if larger["documentUUID"] != original:
            through = measured[larger["documentUUID"]]["originalShown"]
            shown = {uuid: through if uuid == original else through + part - 1 for uuid, part in shown.items()}
            shown[larger["documentUUID"]] = 1.0
        if min(shown.values()) < COVER_MIN:
            for uuid, row in matches:
                convert_both(uuid, original, row, "the larger image leaves part of the page out")
            continue
        if larger is not kept:
            images.append({"documentUUID": kept["documentUUID"], "derivedRelativePath": kept["derivedRelativePath"],
                           "pixels": kept["pixels"], "imageFrom": larger})
        for member in members:
            uuid = member["documentUUID"]
            if member is kept or not entries[uuid].get("newMaterial"):
                continue
            row = measured.get(uuid) or measured[kept["documentUUID"]]
            skipped.append({
                **member, "keptUUID": kept["documentUUID"], "keptDerivedRelativePath": kept["derivedRelativePath"],
                "keptManifestPath": kept["manifestPath"], "keptPixels": larger["pixels"],
                "tagsOnlyOnSkipped": sorted(set(entries[uuid].get("tags") or [])
                                            - set(entries[kept["documentUUID"]].get("tags") or [])),
                **{k: row[k] for k in ("part", "turn", "originalShown", "copyShown")},
            })
    return {name: sorted(found, key=lambda r: r["derivedRelativePath"])
            for name, found in (("skipped", skipped), ("largerImages", images), ("convertBoth", both))}


def run(state: Path, stage2: Path, kit: Path, stage3: Path, *, limit: int | None = None, workers: int = 4) -> dict:
    manifest = json.loads((state / "phase2-manifest.json").read_bytes())
    reader = Reader(stage2, kit)
    targets = load_targets(manifest, load_kit_doc_pages(kit))
    link_twins(targets, reader.text)
    pairs = pairs_of(targets)
    path = stage3 / "copied-pages.jsonl"
    lock = (stage3 / "copied-pages.lock").open("w")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)   # a second run stops here; released when this one exits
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
              "rule": {"partMin": TILE_MIN, "shownMin": COVER_MIN, "measure": MEASURE},
              "pairs": len(pairs), **decide(manifest, pairs, rows)}
    atomic_json(stage3 / "copied-pages.json", result)
    return summary(stage3)


def summary(stage3: Path) -> dict:
    result = json.loads((stage3 / "copied-pages.json").read_bytes())
    return {"pairs": result["pairs"], "skipped": len(result["skipped"]), "convertBoth": len(result["convertBoth"]),
            "why": dict(Counter(r["reason"] for r in result["convertBoth"])),
            "skippedBytes": sum(r["bytes"] for r in result["skipped"]),
            "largerImages": len(result["largerImages"]),
            "turned": sum(bool(r["turn"]) for r in result["skipped"]),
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
