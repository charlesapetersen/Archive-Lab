#!/usr/bin/env python3
"""Lightweight streaming CHURRO-DS pre-freeze overlap & hygiene audit.

Streams the pinned CHURRO-DS cbeaba69179d5de122fbbc9e97b2a7d97942f688 inventory
(107 shards, 99,491 records) one record and one image at a time — preferring the
local internal-SSD mirror (`~/Library/Caches/ArchiveSuiteRehearsal/churro-index`,
synced via `--sync-index`) and falling back to `/Volumes/Archive Test` — keeping
peak RSS well below ~300 MB so strata-expansion workers never trip the Agent
Manager memory guard.

Checks performed:
  1. Shard integrity against pinned `churro-tree.json` LFS OIDs and release SHA.
  2. Language counts, optional script-regex counts, and metadata/text identifier hits.
  3. Normalized passage-anchor matching (bounded anchor set streamed through `rg -F`).
  4. Exact image byte SHA-256 comparison against all 99,491 CHURRO-DS pages (O(N_candidates) RAM).
  5. Optional held-out (`dev` + `test`, 2,340 pages) perceptual image audit streamed
     with `batch_size=1`, `memory_map=True`, and periodic `pa.default_memory_pool().release_unused()`.
  6. Intra-draw perceptual duplicate check across the candidate pages.
  7. Manifest duplicate check against `manifest.jsonl` and `manifest-ext-v1.jsonl`.

`--precheck` runs before a draw is built: it takes a text sample instead of staged pages, reads only the local
fast index, looks the work up in the dead-end ledger and the manifests, and prints a verdict.
"""
from __future__ import annotations

import argparse
from collections import Counter
import gc
import gzip
import hashlib
from itertools import combinations
import json
import os
from pathlib import Path
import re
import resource
import shutil
import subprocess
import sys
import tempfile
import unicodedata

from PIL import Image

from churro_overlap import classify_match, image_fingerprints

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
RESULTS = REPO / "ArchiveProcessor" / "segbench-results" / "bench-corpus"
DEFAULT_LOCAL_INDEX_ROOT = Path.home() / "Library" / "Caches" / "ArchiveSuiteRehearsal" / "churro-index"
DEFAULT_ARCHIVE_ROOT = Path("/Volumes/Archive Test/ArchiveSuiteRehearsal-offload")
DEFAULT_META_DIRNAME = "W52.bench-lang-script-expand-20261214-n20"
DEFAULT_SHA_DIRNAME = "W52.bench-lang-script-expand-20261214-next3"
PINNED_RELEASE = "cbeaba69179d5de122fbbc9e97b2a7d97942f688"
EXPECTED_SHARDS = 107
EXPECTED_SPLITS = {"train": 97151, "dev": 1170, "test": 1170}
IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp")

FAST_INDEX_META_NAME = "churro-fast-index-meta.json"
FAST_NORM_TEXT_NAME = "churro-norm-text.txt"
FAST_CLEAN_TEXT_NAME = "churro-clean-text.txt"
FAST_META_INDEX_NAME = "churro-meta-index.tsv"
FAST_IMAGE_SHA_NAME = "churro-image-sha256.tsv"
HELDOUT_FP_JSON_NAME = "heldout-fingerprints.json"
HELDOUT_VEC64_BIN_NAME = "heldout-vec64.bin"
VEC64_DIM = 4096
# heavy-run.py runs this script and freeze_stratum.py without the lock; a scan above this peaked at 1 GB.
MAX_UNLOCKED_MEGAPIXELS = 60


def peak_rss_mb() -> float:
    """Return process peak resident set size in MiB (macOS reports bytes, Linux KiB)."""
    ru = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    divisor = 1024 * 1024 if sys.platform == "darwin" else 1024
    return round(ru / divisor, 2)


def require_heavy_lock(why: str) -> None:
    """Refuse a memory-heavy path in a process that holds no heavy lock."""
    if not (os.environ.get("MAC_HEAVY_HELD") or os.environ.get("ARCHIVE_HEAVY_TOKEN")):
        raise RuntimeError(f"{why}; rerun it under the heavy lock: "
                           "python3 ops/autonomous/heavy-run.py --no-exempt run -- <same command>")


def normalize_text(text: str) -> str:
    """NFKD casefolded alnum-only normalization (drops combining marks, punctuation, spaces, tatweel)."""
    decomposed = unicodedata.normalize("NFKD", (text or "").casefold())
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"[^\w]|_|ـ", "", stripped)


def file_sha256_streaming(path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Compute SHA-256 of a file in fixed-size chunks without reading it into RAM."""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def load_stage_rows(stage_dir: Path, pairs_path: Path | None = None) -> list[dict]:
    """Load staged candidate page rows from `source-pairs.jsonl`."""
    path = pairs_path or (stage_dir / "source-pairs.jsonl")
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rows:
        raise ValueError(f"no candidate rows found in {path}")
    return rows


def find_page_file(pages_dir: Path, row: dict, exts: tuple[str, ...]) -> Path:
    """Locate a staged page image or text file for a candidate row."""
    prefix = f"{row['source']}__{row['page_id']}"
    for ext in exts:
        cand = pages_dir / f"{prefix}{ext}"
        if cand.is_file():
            return cand
    for ext in exts:
        cand = pages_dir / f"{row['page_id']}{ext}"
        if cand.is_file():
            return cand
    raise FileNotFoundError(f"missing staged file for {prefix} (extensions {exts}) in {pages_dir}")


def build_passage_anchors(
    texts: list[str],
    anchor_len: int = 48,
    stride: int = 20,
    max_anchors: int = 4000,
) -> tuple[list[str], int]:
    """Build bounded sorted normalized passage anchors, auto-widening stride if needed."""
    normalized = [normalize_text(t) for t in texts]
    effective_stride = max(1, stride)
    while True:
        anchors: set[str] = set()
        for text in normalized:
            if len(text) < anchor_len:
                continue
            for offset in range(0, len(text) - anchor_len + 1, effective_stride):
                anchors.add(text[offset : offset + anchor_len])
        if len(anchors) <= max_anchors or effective_stride >= anchor_len * 4:
            return sorted(anchors), effective_stride
        effective_stride = max(effective_stride + 8, int(effective_stride * 1.5))


class _PassageMatcher:
    """Streams normalized transcriptions against a bounded fixed-string anchor set."""

    def __init__(self, anchors: list[str], temp_dir: Path):
        self.anchors = anchors
        self.anchors_path = temp_dir / "anchors.txt"
        self.hits_path = temp_dir / "passage-hits.txt"
        self.rg_bin = shutil.which("rg")
        self._proc = None
        self._hits_fh = None
        self._py_hits: set[str] = set()
        self._prefix_index: dict[str, list[str]] = {}
        self._prefix_len = 6

        if not anchors:
            return
        if self.rg_bin:
            self.anchors_path.write_text("\n".join(anchors) + "\n", encoding="utf-8")
            self._hits_fh = self.hits_path.open("w", encoding="utf-8")
            self._proc = subprocess.Popen(
                [self.rg_bin, "-a", "-F", "-o", "-f", str(self.anchors_path), "-"],
                stdin=subprocess.PIPE,
                stdout=self._hits_fh,
                text=True,
                encoding="utf-8",
            )
        else:
            for anchor in anchors:
                key = anchor[: self._prefix_len]
                self._prefix_index.setdefault(key, []).append(anchor)

    def feed(self, normalized_text: str) -> None:
        if not self.anchors or not normalized_text:
            return
        if self._proc is not None and self._proc.stdin is not None:
            self._proc.stdin.write(normalized_text + "\n")
            return
        # Pure-Python fallback when ripgrep is absent: prefix-filtered substring scan.
        plen = self._prefix_len
        seen_keys = {normalized_text[i : i + plen] for i in range(0, max(0, len(normalized_text) - plen + 1))}
        for key in seen_keys:
            cands = self._prefix_index.get(key)
            if not cands:
                continue
            for anchor in cands:
                if anchor in normalized_text:
                    self._py_hits.add(anchor)

    def finish(self) -> list[str]:
        if not self.anchors:
            return []
        if self._proc is not None:
            assert self._proc.stdin is not None
            self._proc.stdin.close()
            rc = self._proc.wait()
            if self._hits_fh is not None:
                self._hits_fh.close()
            if rc not in (0, 1):
                raise RuntimeError(f"ripgrep passage matcher exited with rc={rc}")
            lines = self.hits_path.read_text(encoding="utf-8").splitlines()
            return sorted(set(lines))
        return sorted(self._py_hits)


def check_manifest_duplicates(
    rows: list[dict],
    manifests: list[Path],
    ignore_stratum: str | None = None,
) -> dict[str, list[dict]]:
    """Stream existing manifests to detect duplicate image_sha256, truth_sha256, or page_id."""
    cand_images = {r["image_sha256"]: r["page_id"] for r in rows if r.get("image_sha256")}
    cand_truths = {r["truth_sha256"]: r["page_id"] for r in rows if r.get("truth_sha256")}
    cand_pages = {(r["source"], r["page_id"]) for r in rows if r.get("source") and r.get("page_id")}
    dups: dict[str, list[dict]] = {"image": [], "truth": [], "page_id": []}

    for mpath in manifests:
        if not mpath.is_file():
            continue
        with mpath.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                if ignore_stratum and rec.get("stratum") == ignore_stratum:
                    continue
                img = rec.get("image_sha256")
                if img and img in cand_images:
                    dups["image"].append({
                        "candidate_page_id": cand_images[img],
                        "existing_stratum": rec.get("stratum"),
                        "existing_page_id": rec.get("page_id"),
                        "manifest": mpath.name,
                    })
                tr = rec.get("truth_sha256")
                if tr and tr in cand_truths:
                    dups["truth"].append({
                        "candidate_page_id": cand_truths[tr],
                        "existing_stratum": rec.get("stratum"),
                        "existing_page_id": rec.get("page_id"),
                        "manifest": mpath.name,
                    })
                key = (rec.get("source"), rec.get("page_id"))
                if key in cand_pages:
                    dups["page_id"].append({
                        "source": key[0],
                        "page_id": key[1],
                        "existing_stratum": rec.get("stratum"),
                        "manifest": mpath.name,
                    })
    return dups


def audit_intradraw(fingerprints: dict[str, dict]) -> tuple[int, list[list], int]:
    """Check all pairs inside the candidate draw for exact or perceptual duplicates."""
    matches = []
    borderline = 0
    keys = sorted(fingerprints.keys())
    pair_count = len(keys) * (len(keys) - 1) // 2
    for left, right in combinations(keys, 2):
        res = classify_match(fingerprints[left], fingerprints[right])
        if res is None:
            continue
        kind, dh64, dh256, r_val = res
        if kind == "borderline":
            borderline += 1
        else:
            matches.append([left, right, kind, dh64, dh256, r_val])
    return pair_count, matches, borderline


def audit_heldout_perceptual(
    shards: list[dict],
    dev_test_dir: Path,
    fingerprints: dict[str, dict],
    verify_shard_sha: bool = True,
) -> dict:
    """Stream dev/test parquet shards one row at a time and release PyArrow pool memory."""
    import pyarrow as pa
    from pyarrow import parquet

    pool = pa.default_memory_pool()
    held_counts: Counter[str] = Counter()
    confirmed: list[list] = []
    borderline: list[list] = []

    for shard in shards:
        path = Path(shard["path"])
        split = path.name.split("-")[0]
        if split == "train":
            continue
        dest = dev_test_dir / path.name
        if not dest.is_file():
            raise FileNotFoundError(f"missing held-out parquet shard: {dest}")
        if verify_shard_sha:
            actual_sha = file_sha256_streaming(dest)
            expected_sha = shard["lfs"]["oid"]
            if actual_sha != expected_sha:
                raise ValueError(f"shard SHA mismatch for {path.name}: {actual_sha} != {expected_sha}")

        pf = parquet.ParquetFile(dest, memory_map=True)
        row_idx = 0
        for batch in pf.iter_batches(batch_size=1, columns=["image"]):
            img_col = batch.column(0)
            cell = img_col[0].as_py()
            raw_bytes = cell["bytes"] if isinstance(cell, dict) else bytes(cell)
            current = image_fingerprints(raw_bytes)
            del raw_bytes, cell, img_col, batch
            held_counts[split] += 1
            row_idx += 1
            for label, cand_fp in fingerprints.items():
                res = classify_match(current, cand_fp)
                if res is None:
                    continue
                kind, dh64, dh256, r_val = res
                entry = [path.name, held_counts[split], label, kind, dh64, dh256, r_val]
                if kind == "borderline":
                    borderline.append(entry)
                else:
                    confirmed.append(entry)
            if row_idx % 32 == 0:
                pool.release_unused()
        del pf
        gc.collect()
        pool.release_unused()

    borderline.sort(key=lambda item: -item[-1])
    return {
        "heldout_pages": dict(held_counts),
        "heldout_pairs": sum(held_counts.values()) * len(fingerprints),
        "heldout_matches": confirmed,
        "heldout_borderline_count": len(borderline),
        "heldout_borderline_top": borderline[:20],
    }


def _sanitize_single_line(text: str, *, replace_tabs: bool = False) -> str:
    """Flatten line breaks (and optionally tabs) so one record occupies one line."""
    s = (text or "").replace("\r", " ").replace("\n", " ")
    if replace_tabs:
        s = s.replace("\t", " ")
    return s


def _atomic_swap_files(dest_dir: Path, staged_files: list[tuple[str, Path]], backup_dir: Path) -> None:
    """Atomically swap a set of staged files/dirs into dest_dir with rollback on failure."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    backup_dir.mkdir(parents=True, exist_ok=True)
    backed_up: list[str] = []
    swapped: list[str] = []
    try:
        for name, staged in staged_files:
            target = dest_dir / name
            if target.exists():
                os.replace(target, backup_dir / name)
                backed_up.append(name)
            os.replace(staged, target)
            swapped.append(name)
    except Exception:
        for name in reversed(swapped):
            target = dest_dir / name
            if target.is_dir():
                shutil.rmtree(target, ignore_errors=True)
            elif target.exists():
                target.unlink(missing_ok=True)
        for name in reversed(backed_up):
            backup_path = backup_dir / name
            if backup_path.exists():
                os.replace(backup_path, dest_dir / name)
        raise


def build_heldout_fingerprint_cache(
    shards: list[dict],
    dev_test_dir: Path,
    out_dir: Path,
    *,
    verify_shard_sha: bool = True,
) -> dict:
    """Precompute held-out (dev+test) fingerprints into JSON + raw uint8 vec64 binary."""
    import pyarrow as pa
    from pyarrow import parquet

    pool = pa.default_memory_pool()
    held_counts: Counter[str] = Counter()
    pinned_shards: list[dict] = []
    records: list[dict] = []

    out_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix=".churro-heldout-build-", dir=str(out_dir.parent)))
    try:
        stage_bin = tmp_dir / HELDOUT_VEC64_BIN_NAME
        stage_json = tmp_dir / HELDOUT_FP_JSON_NAME
        vec_hasher = hashlib.sha256()

        with stage_bin.open("wb") as bin_fh:
            for shard in shards:
                path = Path(shard["path"])
                split = path.name.split("-")[0]
                if split == "train":
                    continue
                dest = dev_test_dir / path.name
                if not dest.is_file():
                    raise FileNotFoundError(f"missing held-out parquet shard: {dest}")
                expected_sha = shard["lfs"]["oid"]
                if verify_shard_sha:
                    actual_sha = file_sha256_streaming(dest)
                    if actual_sha != expected_sha:
                        raise ValueError(f"shard SHA mismatch for {path.name}: {actual_sha} != {expected_sha}")
                pinned_shards.append({"path": shard["path"], "name": path.name, "oid": expected_sha})

                pf = parquet.ParquetFile(dest, memory_map=True)
                row_idx = 0
                for batch in pf.iter_batches(batch_size=1, columns=["image"]):
                    img_col = batch.column(0)
                    cell = img_col[0].as_py()
                    raw_bytes = cell["bytes"] if isinstance(cell, dict) else bytes(cell)
                    fp = image_fingerprints(raw_bytes)
                    del raw_bytes, cell, img_col, batch
                    vec_bytes = bytes(fp["vec64"])
                    if len(vec_bytes) != VEC64_DIM:
                        raise ValueError(f"unexpected vec64 length {len(vec_bytes)} != {VEC64_DIM}")
                    bin_fh.write(vec_bytes)
                    vec_hasher.update(vec_bytes)
                    held_counts[split] += 1
                    row_idx += 1
                    records.append({
                        "shard": path.name,
                        "split": split,
                        "row_index": row_idx,
                        "split_index": held_counts[split],
                        "byte_sha256": fp["byte_sha256"],
                        "pixel_sha256": fp["pixel_sha256"],
                        "dhash64": fp["dhash64"],
                        "dhash256": fp["dhash256"],
                    })
                    if row_idx % 32 == 0:
                        pool.release_unused()
                del pf
                gc.collect()
                pool.release_unused()

        doc = {
            "schema_version": 1,
            "release": PINNED_RELEASE,
            "vec64_file": HELDOUT_VEC64_BIN_NAME,
            "vec64_sha256": vec_hasher.hexdigest(),
            "vec64_dim": VEC64_DIM,
            "shards": pinned_shards,
            "heldout_pages": dict(held_counts),
            "records": records,
        }
        stage_json.write_text(json.dumps(doc, separators=(",", ":")) + "\n", encoding="utf-8")

        _atomic_swap_files(
            out_dir,
            [(HELDOUT_VEC64_BIN_NAME, stage_bin), (HELDOUT_FP_JSON_NAME, stage_json)],
            tmp_dir / "backup",
        )
        return {
            "status": "ok",
            "heldout_pages": dict(held_counts),
            "records": len(records),
            "vec64_bytes": len(records) * VEC64_DIM,
            "vec64_sha256": doc["vec64_sha256"],
            "shards": len(pinned_shards),
        }
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def build_fast_index(
    local_index_root: Path = DEFAULT_LOCAL_INDEX_ROOT,
    *,
    dev_test_dir: Path | None = None,
    build_heldout: bool = True,
    verify_shard_sha: bool = True,
) -> dict:
    """Build immutable flat fast-index files (and held-out fingerprint cache when available)."""
    tree_path = local_index_root / "churro-tree.json"
    meta_dir = local_index_root / "churro-metadata"
    sha_dir = local_index_root / "churro-image-sha256"
    for req in (tree_path, meta_dir, sha_dir):
        if not req.exists():
            raise FileNotFoundError(f"cannot build fast index; missing {req}")

    shards = json.loads(tree_path.read_text(encoding="utf-8"))
    if not isinstance(shards, list) or not shards:
        raise ValueError(f"invalid or empty churro-tree.json: {tree_path}")
    tree_sha256 = file_sha256_streaming(tree_path)

    tmp_dir = Path(tempfile.mkdtemp(prefix=".churro-fast-build-", dir=str(local_index_root.parent)))
    try:
        stage_norm = tmp_dir / FAST_NORM_TEXT_NAME
        stage_clean = tmp_dir / FAST_CLEAN_TEXT_NAME
        stage_meta = tmp_dir / FAST_META_INDEX_NAME
        stage_sha = tmp_dir / FAST_IMAGE_SHA_NAME
        stage_info = tmp_dir / FAST_INDEX_META_NAME

        split_rows: Counter[str] = Counter()
        languages: Counter[str] = Counter()
        total_images = 0

        with (
            stage_norm.open("w", encoding="utf-8") as norm_fh,
            stage_clean.open("w", encoding="utf-8") as clean_fh,
            stage_meta.open("w", encoding="utf-8") as meta_fh,
            stage_sha.open("w", encoding="utf-8") as sha_fh,
        ):
            for shard in shards:
                stem = Path(shard["path"]).stem
                split = stem.split("-")[0]
                receipt = json.loads((sha_dir / f"{stem}.json").read_text(encoding="utf-8"))
                if receipt.get("release") != PINNED_RELEASE:
                    raise ValueError(f"receipt release mismatch in {stem}.json: {receipt.get('release')}")
                if receipt.get("shard_sha256") != shard["lfs"]["oid"]:
                    raise ValueError(f"receipt shard_sha256 mismatch in {stem}.json")
                shard_hashes = receipt["image_sha256"]
                expected_count = len(shard_hashes)
                total_images += expected_count
                for idx, h in enumerate(shard_hashes):
                    sha_fh.write(f"{h}\t{stem}\t{idx}\n")
                del receipt, shard_hashes

                shard_rows = 0
                with gzip.open(meta_dir / f"{stem}.jsonl.gz", "rt", encoding="utf-8") as data:
                    for line in data:
                        record = json.loads(line)
                        shard_rows += 1
                        lang = _sanitize_single_line(str(record.get("main_language") or ""), replace_tabs=True)
                        languages[lang] += 1
                        cleaned = record.get("cleaned_transcription") or ""
                        norm_fh.write(normalize_text(cleaned) + "\n")
                        clean_fh.write(_sanitize_single_line(cleaned) + "\n")
                        ds_id = _sanitize_single_line(str(record.get("dataset_id") or ""), replace_tabs=True)
                        ex_id = _sanitize_single_line(str(record.get("example_id") or ""), replace_tabs=True)
                        img_name = _sanitize_single_line(str(record.get("image") or ""), replace_tabs=True)
                        meta_fh.write(f"{stem}\t{split}\t{lang}\t{ds_id}\t{ex_id}\t{img_name}\n")
                if shard_rows != expected_count:
                    raise ValueError(f"row count mismatch in {stem}: {shard_rows} != {expected_count}")
                split_rows[split] += shard_rows

        files_meta = {}
        for name, path in (
            (FAST_NORM_TEXT_NAME, stage_norm),
            (FAST_CLEAN_TEXT_NAME, stage_clean),
            (FAST_META_INDEX_NAME, stage_meta),
            (FAST_IMAGE_SHA_NAME, stage_sha),
        ):
            files_meta[name] = {
                "sha256": file_sha256_streaming(path),
                "bytes": path.stat().st_size,
            }

        meta_doc = {
            "schema_version": 1,
            "release": PINNED_RELEASE,
            "shards": len(shards),
            "tree_sha256": tree_sha256,
            "split_rows": dict(split_rows),
            "total_images": total_images,
            "languages": dict(languages),
            "files": files_meta,
        }
        stage_info.write_text(json.dumps(meta_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

        _atomic_swap_files(
            local_index_root,
            [
                (FAST_NORM_TEXT_NAME, stage_norm),
                (FAST_CLEAN_TEXT_NAME, stage_clean),
                (FAST_META_INDEX_NAME, stage_meta),
                (FAST_IMAGE_SHA_NAME, stage_sha),
                (FAST_INDEX_META_NAME, stage_info),
            ],
            tmp_dir / "backup",
        )
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    heldout_summary: dict = {"status": "skipped", "reason": "disabled"}
    if build_heldout:
        has_heldout_shards = any(Path(s["path"]).name.split("-")[0] != "train" for s in shards)
        if not has_heldout_shards:
            heldout_summary = {"status": "skipped", "reason": "no dev/test shards in churro-tree.json"}
        elif dev_test_dir is None or not dev_test_dir.is_dir() or not any(dev_test_dir.glob("*.parquet")):
            heldout_summary = {"status": "skipped", "reason": "churro-dev-test parquet directory unavailable"}
        else:
            try:
                heldout_summary = build_heldout_fingerprint_cache(
                    shards, dev_test_dir, local_index_root, verify_shard_sha=verify_shard_sha
                )
            except ModuleNotFoundError as exc:
                heldout_summary = {"status": "skipped", "reason": f"optional dependency missing: {exc}"}

    return {
        "status": "ok",
        "local_index_root": str(local_index_root),
        "release": PINNED_RELEASE,
        "shards": len(shards),
        "split_rows": dict(split_rows),
        "total_images": total_images,
        "files": files_meta,
        "heldout_cache": heldout_summary,
    }


def _load_valid_fast_index(local_index_root: Path, tree_path: Path, shards: list[dict]) -> dict | None:
    """Return fast-index metadata dict if present, pinned to tree_path, and intact; else None."""
    meta_path = local_index_root / FAST_INDEX_META_NAME
    if not meta_path.is_file():
        return None
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return None
    if not isinstance(meta, dict):
        return None
    if meta.get("schema_version") != 1 or meta.get("release") != PINNED_RELEASE:
        return None
    if meta.get("shards") != len(shards):
        return None
    if meta.get("tree_sha256") != file_sha256_streaming(tree_path):
        return None
    files = meta.get("files")
    if not isinstance(files, dict):
        return None
    for name in (FAST_NORM_TEXT_NAME, FAST_CLEAN_TEXT_NAME, FAST_META_INDEX_NAME, FAST_IMAGE_SHA_NAME):
        entry = files.get(name)
        fpath = local_index_root / name
        if not isinstance(entry, dict) or not fpath.is_file():
            return None
        if fpath.stat().st_size != entry.get("bytes"):
            return None
    return meta


def _load_valid_heldout_cache(local_index_root: Path, shards: list[dict]) -> tuple[dict, Path] | None:
    """Return (heldout_doc, vec64_bin_path) if precomputed cache matches pinned held-out shards."""
    json_path = local_index_root / HELDOUT_FP_JSON_NAME
    bin_path = local_index_root / HELDOUT_VEC64_BIN_NAME
    if not json_path.is_file() or not bin_path.is_file():
        return None
    try:
        doc = json.loads(json_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return None
    if not isinstance(doc, dict):
        return None
    if doc.get("schema_version") != 1 or doc.get("release") != PINNED_RELEASE:
        return None
    if doc.get("vec64_dim") != VEC64_DIM:
        return None
    expected_heldout = [
        (Path(s["path"]).name, s["lfs"]["oid"])
        for s in shards
        if Path(s["path"]).name.split("-")[0] != "train"
    ]
    cached_shards = doc.get("shards")
    if not isinstance(cached_shards, list):
        return None
    actual_heldout = [(s.get("name"), s.get("oid")) for s in cached_shards if isinstance(s, dict)]
    if actual_heldout != expected_heldout:
        return None
    records = doc.get("records")
    if not isinstance(records, list):
        return None
    if bin_path.stat().st_size != len(records) * VEC64_DIM:
        return None
    return doc, bin_path


def audit_heldout_perceptual_cached(
    heldout_doc: dict,
    vec64_path: Path,
    fingerprints: dict[str, dict],
) -> dict:
    """Pure-Python held-out perceptual audit against precomputed JSON + raw uint8 vec64 binary."""
    records = heldout_doc["records"]
    held_pages = dict(heldout_doc.get("heldout_pages") or {})
    confirmed: list[list] = []
    borderline: list[list] = []

    cand_items = [
        (label, fp["byte_sha256"], fp["pixel_sha256"], fp["dhash64"], fp["dhash256"], fp)
        for label, fp in fingerprints.items()
    ]

    with vec64_path.open("rb") as bin_fh:
        for idx, rec in enumerate(records):
            r_byte = rec["byte_sha256"]
            r_pix = rec["pixel_sha256"]
            r_dh64 = rec["dhash64"]
            r_dh256 = rec["dhash256"]
            vec64_loaded: bytes | None = None

            for label, c_byte, c_pix, c_dh64, c_dh256, cand_fp in cand_items:
                if r_byte == c_byte:
                    kind, dh64, dh256, r_val = "exact_bytes", 0, 0, 1.0
                elif r_pix == c_pix:
                    kind, dh64, dh256, r_val = "exact_pixels", 0, 0, 1.0
                else:
                    dh64 = (r_dh64 ^ c_dh64).bit_count()
                    dh256 = (r_dh256 ^ c_dh256).bit_count()
                    if dh64 > 8 and dh256 > 44:
                        continue
                    if vec64_loaded is None:
                        bin_fh.seek(idx * VEC64_DIM)
                        vec64_loaded = bin_fh.read(VEC64_DIM)
                    res = classify_match(
                        {
                            "byte_sha256": r_byte,
                            "pixel_sha256": r_pix,
                            "dhash64": r_dh64,
                            "dhash256": r_dh256,
                            "vec64": vec64_loaded,
                        },
                        cand_fp,
                    )
                    if res is None:
                        continue
                    kind, dh64, dh256, r_val = res

                entry = [rec["shard"], rec["split_index"], label, kind, dh64, dh256, r_val]
                if kind == "borderline":
                    borderline.append(entry)
                else:
                    confirmed.append(entry)

    borderline.sort(key=lambda item: -item[-1])
    total_held = sum(held_pages.values()) if held_pages else len(records)
    return {
        "heldout_pages": held_pages,
        "heldout_pairs": total_held * len(fingerprints),
        "heldout_matches": confirmed,
        "heldout_borderline_count": len(borderline),
        "heldout_borderline_top": borderline[:20],
    }


def _match_passage_anchors_file(anchors: list[str], norm_text_path: Path, temp_dir: Path) -> list[str]:
    """Match bounded normalized passage anchors directly against churro-norm-text.txt."""
    if not anchors:
        return []
    rg_bin = shutil.which("rg")
    if rg_bin:
        anchors_path = temp_dir / "anchors.txt"
        anchors_path.write_text("\n".join(anchors) + "\n", encoding="utf-8")
        proc = subprocess.run(
            [rg_bin, "-a", "-F", "-o", "-f", str(anchors_path), str(norm_text_path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        if proc.returncode not in (0, 1):
            raise RuntimeError(f"ripgrep passage matcher exited with rc={proc.returncode}: {proc.stderr.strip()}")
        return sorted(set(proc.stdout.splitlines()))
    matcher = _PassageMatcher(anchors, temp_dir)
    with norm_text_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            matcher.feed(line.rstrip("\n"))
    return matcher.finish()


def _lookup_image_sha256_file(candidate_shas: dict[str, str], sha_tsv_path: Path, temp_dir: Path) -> list[dict]:
    """Lookup candidate image SHA-256 hashes against churro-image-sha256.tsv."""
    if not candidate_shas:
        return []
    hits: list[dict] = []
    rg_bin = shutil.which("rg")
    if rg_bin:
        shas_path = temp_dir / "candidate-shas.txt"
        shas_path.write_text("\n".join(sorted(candidate_shas)) + "\n", encoding="utf-8")
        proc = subprocess.run(
            [rg_bin, "-a", "-F", "-f", str(shas_path), str(sha_tsv_path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        if proc.returncode not in (0, 1):
            raise RuntimeError(f"ripgrep image-sha matcher exited with rc={proc.returncode}: {proc.stderr.strip()}")
        for line in proc.stdout.splitlines():
            parts = line.split("\t")
            if len(parts) >= 3 and parts[0] in candidate_shas:
                hits.append({
                    "shard": parts[1],
                    "row_index": int(parts[2]),
                    "image_sha256": parts[0],
                    "candidate_page_id": candidate_shas[parts[0]],
                })
        return hits

    with sha_tsv_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 3 and parts[0] in candidate_shas:
                hits.append({
                    "shard": parts[1],
                    "row_index": int(parts[2]),
                    "image_sha256": parts[0],
                    "candidate_page_id": candidate_shas[parts[0]],
                })
    return hits


def _rg_matching_line_numbers(pattern: str, target_path: Path, *, ignore_case: bool = False) -> list[int] | None:
    """Return sorted 1-based matching line numbers using rg, or None if rg is absent/incompatible."""
    rg_bin = shutil.which("rg")
    if not rg_bin:
        return None
    cmd = [rg_bin, "-a", "-n", "--no-heading", "--color", "never"]
    if ignore_case:
        cmd.append("-i")
    cmd.extend(["-e", pattern, str(target_path)])
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", check=False)
    if proc.returncode == 1:
        return []
    if proc.returncode != 0:
        return None
    lines: list[int] = []
    for raw in proc.stdout.splitlines():
        colon = raw.find(":")
        if colon > 0:
            lines.append(int(raw[:colon]))
    return lines


def _scan_identifiers_and_script_fast(
    meta_tsv_path: Path,
    clean_text_path: Path,
    id_re: re.Pattern[str] | None,
    sc_re: re.Pattern[str] | None,
    identifiers_pattern: str,
    script_regex: str,
) -> tuple[list[list], int, list[list], int]:
    """Run metadata/text identifier and script regex checks on fast-index files."""
    metadata_id_hits: list[list] = []
    text_id_hit_count = 0
    text_id_samples: list[list] = []
    script_record_count = 0

    if id_re is not None:
        meta_hit_lines: set[int] = set()
        with meta_tsv_path.open("r", encoding="utf-8") as fh:
            for lineno, line in enumerate(fh, start=1):
                parts = line.rstrip("\n").split("\t")
                stem = parts[0] if len(parts) > 0 else ""
                lang = parts[2] if len(parts) > 2 else ""
                ds_id = parts[3] if len(parts) > 3 else ""
                ex_id = parts[4] if len(parts) > 4 else ""
                img = parts[5] if len(parts) > 5 else ""
                meta_str = f"{ds_id} {ex_id} {img} {lang}"
                if id_re.search(meta_str):
                    meta_hit_lines.add(lineno)
                    metadata_id_hits.append([stem, ds_id or None, ex_id or None])

        rg_lines = _rg_matching_line_numbers(identifiers_pattern, clean_text_path, ignore_case=True)
        if rg_lines is not None:
            non_meta = [ln for ln in rg_lines if ln not in meta_hit_lines]
            text_id_hit_count = len(non_meta)
            sample_targets = set(non_meta[:20])
        else:
            sample_targets = set()
            with clean_text_path.open("r", encoding="utf-8") as fh:
                for lineno, line in enumerate(fh, start=1):
                    if lineno in meta_hit_lines:
                        continue
                    if id_re.search(line):
                        text_id_hit_count += 1
                        if len(sample_targets) < 20:
                            sample_targets.add(lineno)

        if sample_targets:
            with meta_tsv_path.open("r", encoding="utf-8") as fh:
                for lineno, line in enumerate(fh, start=1):
                    if lineno in sample_targets:
                        parts = line.rstrip("\n").split("\t")
                        stem = parts[0] if len(parts) > 0 else ""
                        ds_id = parts[3] if len(parts) > 3 else ""
                        ex_id = parts[4] if len(parts) > 4 else ""
                        text_id_samples.append([stem, ds_id or None, ex_id or None])
                        if len(text_id_samples) >= len(sample_targets):
                            break

    if sc_re is not None:
        rg_lines = _rg_matching_line_numbers(script_regex, clean_text_path, ignore_case=False)
        if rg_lines is not None:
            script_record_count = len(rg_lines)
        else:
            with clean_text_path.open("r", encoding="utf-8") as fh:
                for line in fh:
                    if sc_re.search(line):
                        script_record_count += 1

    return metadata_id_hits, text_id_hit_count, text_id_samples, script_record_count


def resolve_inventory_paths(
    local_index_root: Path | None = DEFAULT_LOCAL_INDEX_ROOT,
    archive_root: Path = DEFAULT_ARCHIVE_ROOT,
    meta_dirname: str = DEFAULT_META_DIRNAME,
    sha_dirname: str = DEFAULT_SHA_DIRNAME,
    expected_shards: int | None = EXPECTED_SHARDS,
) -> dict:
    """Resolve CHURRO-DS inventory paths, preferring local_index_root over archive_root."""
    min_shards = expected_shards if expected_shards is not None else 1
    inventory_source = ""
    inventory_root: Path | None = None
    tree_path: Path | None = None
    meta_dir: Path | None = None
    sha_dir: Path | None = None

    if local_index_root is not None:
        local_tree = local_index_root / "churro-tree.json"
        local_meta = local_index_root / "churro-metadata"
        local_sha = local_index_root / "churro-image-sha256"
        if local_tree.is_file() and local_meta.is_dir() and local_sha.is_dir():
            tree_valid = False
            try:
                if local_tree.stat().st_size > 0:
                    parsed_tree = json.loads(local_tree.read_text(encoding="utf-8"))
                    tree_valid = isinstance(parsed_tree, list) and len(parsed_tree) > 0
            except (OSError, ValueError, UnicodeDecodeError):
                tree_valid = False
            if tree_valid:
                meta_count = sum(1 for _ in local_meta.glob("*.jsonl.gz"))
                sha_count = sum(1 for _ in local_sha.glob("*.json"))
                if meta_count >= min_shards and sha_count >= min_shards:
                    inventory_source = "local_index"
                    inventory_root = local_index_root
                    tree_path = local_tree
                    meta_dir = local_meta
                    sha_dir = local_sha

    if not inventory_source:
        meta_root = archive_root / meta_dirname
        tree_path = meta_root / "churro-tree.json"
        meta_dir = meta_root / "churro-metadata"
        sha_dir = archive_root / sha_dirname / "churro-image-sha256"
        for req in (tree_path, meta_dir, sha_dir):
            if not req.exists():
                local_hint = f" (local index checked: {local_index_root})" if local_index_root is not None else ""
                raise FileNotFoundError(
                    f"CHURRO-DS inventory path not available: {req}{local_hint}. "
                    "Sync the local index with --sync-index or ensure /Volumes/Archive Test is mounted."
                )
        inventory_source = "archive_root"
        inventory_root = archive_root

    dev_test_dir: Path | None = None
    dev_test_candidates: list[Path] = []
    if local_index_root is not None:
        dev_test_candidates.append(local_index_root / "churro-dev-test")
    dev_test_candidates.append(archive_root / meta_dirname / "churro-dev-test")
    for cand in dev_test_candidates:
        if cand.is_dir() and any(cand.glob("*.parquet")):
            dev_test_dir = cand
            break

    return {
        "inventory_source": inventory_source,
        "inventory_root": inventory_root,
        "tree_path": tree_path,
        "meta_dir": meta_dir,
        "sha_dir": sha_dir,
        "dev_test_dir": dev_test_dir,
    }


def validate_index_integrity(tree_path: Path, meta_dir: Path, sha_dir: Path) -> dict:
    """Validate all shard metadata files and image-SHA-256 receipts against churro-tree.json."""
    shards = json.loads(tree_path.read_text(encoding="utf-8"))
    if not isinstance(shards, list) or not shards:
        raise ValueError(f"invalid or empty churro-tree.json: {tree_path}")
    total_images = 0
    for shard in shards:
        stem = Path(shard["path"]).stem
        meta_file = meta_dir / f"{stem}.jsonl.gz"
        sha_file = sha_dir / f"{stem}.json"
        if not meta_file.is_file() or meta_file.stat().st_size == 0:
            raise FileNotFoundError(f"missing or empty metadata shard: {meta_file}")
        if not sha_file.is_file():
            raise FileNotFoundError(f"missing image-SHA-256 receipt: {sha_file}")
        receipt = json.loads(sha_file.read_text(encoding="utf-8"))
        if receipt.get("release") != PINNED_RELEASE:
            raise ValueError(f"receipt release mismatch in {stem}.json: {receipt.get('release')}")
        if receipt.get("shard_sha256") != shard["lfs"]["oid"]:
            raise ValueError(f"receipt shard_sha256 mismatch in {stem}.json")
        total_images += len(receipt["image_sha256"])
    return {
        "release": PINNED_RELEASE,
        "shards": len(shards),
        "metadata_files": len(shards),
        "sha256_files": len(shards),
        "total_images": total_images,
    }


def sync_local_index(
    archive_root: Path = DEFAULT_ARCHIVE_ROOT,
    local_index_root: Path = DEFAULT_LOCAL_INDEX_ROOT,
    meta_dirname: str = DEFAULT_META_DIRNAME,
    sha_dirname: str = DEFAULT_SHA_DIRNAME,
    build_fast: bool = True,
) -> dict:
    """Mirror churro-tree.json, churro-metadata/*.jsonl.gz, and churro-image-sha256/*.json to local_index_root."""
    meta_root = archive_root / meta_dirname
    src_tree = meta_root / "churro-tree.json"
    src_meta = meta_root / "churro-metadata"
    src_sha = archive_root / sha_dirname / "churro-image-sha256"
    for req in (src_tree, src_meta, src_sha):
        if not req.exists():
            raise FileNotFoundError(
                f"CHURRO-DS archive source path not available: {req}. "
                "Ensure /Volumes/Archive Test is mounted."
            )

    shards = json.loads(src_tree.read_text(encoding="utf-8"))
    if not isinstance(shards, list) or not shards:
        raise ValueError(f"invalid or empty churro-tree.json: {src_tree}")

    local_index_root.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix=".churro-index-sync-", dir=str(local_index_root.parent)))
    try:
        stage_tree = tmp_dir / "churro-tree.json"
        stage_meta = tmp_dir / "churro-metadata"
        stage_sha = tmp_dir / "churro-image-sha256"
        stage_meta.mkdir()
        stage_sha.mkdir()

        shutil.copy2(src_tree, stage_tree)
        if stage_tree.stat().st_size != src_tree.stat().st_size:
            raise IOError(f"size mismatch copying {src_tree}")
        total_bytes = stage_tree.stat().st_size

        for shard in shards:
            stem = Path(shard["path"]).stem
            s_meta = src_meta / f"{stem}.jsonl.gz"
            d_meta = stage_meta / f"{stem}.jsonl.gz"
            s_sha = src_sha / f"{stem}.json"
            d_sha = stage_sha / f"{stem}.json"
            if not s_meta.is_file():
                raise FileNotFoundError(f"missing source metadata shard: {s_meta}")
            if not s_sha.is_file():
                raise FileNotFoundError(f"missing source image-SHA-256 receipt: {s_sha}")
            shutil.copy2(s_meta, d_meta)
            shutil.copy2(s_sha, d_sha)
            if d_meta.stat().st_size != s_meta.stat().st_size:
                raise IOError(f"size mismatch copying {s_meta}")
            if d_sha.stat().st_size != s_sha.stat().st_size:
                raise IOError(f"size mismatch copying {s_sha}")
            total_bytes += d_meta.stat().st_size + d_sha.stat().st_size

        integrity = validate_index_integrity(stage_tree, stage_meta, stage_sha)

        local_index_root.mkdir(parents=True, exist_ok=True)
        backup_dir = tmp_dir / "backup"
        backup_dir.mkdir()
        swap_items = (
            ("churro-metadata", stage_meta),
            ("churro-image-sha256", stage_sha),
            ("churro-tree.json", stage_tree),
        )
        backed_up: list[str] = []
        swapped: list[str] = []
        try:
            for name, staged in swap_items:
                target = local_index_root / name
                if target.exists():
                    os.replace(target, backup_dir / name)
                    backed_up.append(name)
                os.replace(staged, target)
                swapped.append(name)
        except Exception:
            for name in reversed(swapped):
                target = local_index_root / name
                if target.is_dir():
                    shutil.rmtree(target, ignore_errors=True)
                elif target.exists():
                    target.unlink(missing_ok=True)
            for name in reversed(backed_up):
                backup_path = backup_dir / name
                if backup_path.exists():
                    os.replace(backup_path, local_index_root / name)
            raise

        out_summary = {
            "status": "ok",
            "source_archive_root": str(archive_root),
            "local_index_root": str(local_index_root),
            **integrity,
            "bytes_copied": total_bytes,
        }
        if build_fast:
            dev_test_candidate = archive_root / meta_dirname / "churro-dev-test"
            if not (dev_test_candidate.is_dir() and any(dev_test_candidate.glob("*.parquet"))):
                local_dev = local_index_root / "churro-dev-test"
                dev_test_candidate = local_dev if (local_dev.is_dir() and any(local_dev.glob("*.parquet"))) else None
            out_summary["fast_index"] = build_fast_index(
                local_index_root,
                dev_test_dir=dev_test_candidate,
                build_heldout=True,
            )
        return out_summary
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def run_local_audit(
    stage_dir: Path,
    *,
    stratum: str = "",
    draw_sha256: str = "",
    identifiers_pattern: str = "",
    language_name: str = "",
    script_regex: str = "",
    extra_image_sha256: list[str] | None = None,
    local_index_root: Path | None = None,
    archive_root: Path = DEFAULT_ARCHIVE_ROOT,
    meta_dirname: str = DEFAULT_META_DIRNAME,
    sha_dirname: str = DEFAULT_SHA_DIRNAME,
    anchor_len: int = 48,
    anchor_stride: int = 20,
    max_anchors: int = 4000,
    skip_heldout_perceptual: bool = False,
    require_heldout_perceptual: bool = False,
    manifests: list[Path] | None = None,
    pairs_path: Path | None = None,
    verify_shard_sha: bool = True,
    expected_shards: int | None = EXPECTED_SHARDS,
) -> dict:
    """Run the full streaming CHURRO-DS audit against local_index_root or Archive Test."""
    effective_local_root = (
        local_index_root
        if local_index_root is not None
        else (DEFAULT_LOCAL_INDEX_ROOT if archive_root == DEFAULT_ARCHIVE_ROOT else None)
    )
    inv = resolve_inventory_paths(
        local_index_root=effective_local_root,
        archive_root=archive_root,
        meta_dirname=meta_dirname,
        sha_dirname=sha_dirname,
        expected_shards=expected_shards,
    )
    tree_path: Path = inv["tree_path"]
    meta_dir: Path = inv["meta_dir"]
    sha_dir: Path = inv["sha_dir"]
    dev_test_dir: Path | None = inv["dev_test_dir"]
    inventory_source: str = inv["inventory_source"]
    inventory_root: Path = inv["inventory_root"]

    shards = json.loads(tree_path.read_text(encoding="utf-8"))
    rows = load_stage_rows(stage_dir, pairs_path=pairs_path)
    pages_dir = stage_dir / "pages"
    for r in rows:
        try:
            with Image.open(find_page_file(pages_dir, r, IMAGE_EXTS)) as im:
                megapixels = im.width * im.height / 1e6
        except OSError:
            continue  # the fingerprint step below reports a missing or unreadable image
        if megapixels > MAX_UNLOCKED_MEGAPIXELS:
            require_heavy_lock(f"{r['page_id']} is {megapixels:.0f} megapixels")

    texts = [find_page_file(pages_dir, r, (".txt",)).read_text(encoding="utf-8") for r in rows]
    anchors, effective_stride = build_passage_anchors(
        texts, anchor_len=anchor_len, stride=anchor_stride, max_anchors=max_anchors
    )
    del texts

    id_re = re.compile(identifiers_pattern, re.I) if identifiers_pattern else None
    sc_re = re.compile(script_regex) if script_regex else None

    candidate_shas: dict[str, str] = {}
    for r in rows:
        if r.get("image_sha256"):
            candidate_shas[r["image_sha256"]] = r["page_id"]
    for extra in extra_image_sha256 or []:
        if extra:
            candidate_shas[extra] = f"extra:{extra[:12]}"

    split_rows: Counter[str] = Counter()
    languages: Counter[str] = Counter()
    metadata_id_hits: list[list] = []
    text_id_hit_count = 0
    text_id_samples: list[list] = []
    script_record_count = 0
    image_hits: list[dict] = []
    total_churro_images = 0

    fast_index_meta = (
        _load_valid_fast_index(inventory_root, tree_path, shards)
        if inventory_source == "local_index"
        else None
    )
    fast_index_used = fast_index_meta is not None

    with tempfile.TemporaryDirectory(prefix="churro-stream-") as tmp:
        tmp_path = Path(tmp)
        if fast_index_meta is not None:
            split_rows = Counter(fast_index_meta["split_rows"])
            languages = Counter(fast_index_meta["languages"])
            total_churro_images = int(fast_index_meta["total_images"])
            passage_hits = _match_passage_anchors_file(
                anchors, inventory_root / FAST_NORM_TEXT_NAME, tmp_path
            )
            image_hits = _lookup_image_sha256_file(
                candidate_shas, inventory_root / FAST_IMAGE_SHA_NAME, tmp_path
            )
            if id_re is not None or sc_re is not None:
                (
                    metadata_id_hits,
                    text_id_hit_count,
                    text_id_samples,
                    script_record_count,
                ) = _scan_identifiers_and_script_fast(
                    inventory_root / FAST_META_INDEX_NAME,
                    inventory_root / FAST_CLEAN_TEXT_NAME,
                    id_re,
                    sc_re,
                    identifiers_pattern,
                    script_regex,
                )
        else:
            matcher = _PassageMatcher(anchors, tmp_path)
            for shard in shards:
                stem = Path(shard["path"]).stem
                split = stem.split("-")[0]

                # 1) Exact image byte SHA-256 check (O(candidate_pages) RAM).
                receipt = json.loads((sha_dir / f"{stem}.json").read_text(encoding="utf-8"))
                if receipt.get("release") != PINNED_RELEASE:
                    raise ValueError(f"receipt release mismatch in {stem}.json: {receipt.get('release')}")
                if receipt.get("shard_sha256") != shard["lfs"]["oid"]:
                    raise ValueError(f"receipt shard_sha256 mismatch in {stem}.json")
                shard_hashes = receipt["image_sha256"]
                total_churro_images += len(shard_hashes)
                for idx, h in enumerate(shard_hashes):
                    if h in candidate_shas:
                        image_hits.append({
                            "shard": stem,
                            "row_index": idx,
                            "image_sha256": h,
                            "candidate_page_id": candidate_shas[h],
                        })
                expected_count = len(shard_hashes)
                del receipt, shard_hashes

                # 2) Stream metadata + cleaned_transcription line by line.
                shard_rows = 0
                with gzip.open(meta_dir / f"{stem}.jsonl.gz", "rt", encoding="utf-8") as data:
                    for line in data:
                        record = json.loads(line)
                        shard_rows += 1
                        languages[str(record.get("main_language") or "")] += 1
                        cleaned = record.get("cleaned_transcription") or ""
                        if sc_re is not None and sc_re.search(cleaned):
                            script_record_count += 1
                        if id_re is not None:
                            meta_str = " ".join(
                                str(record.get(f) or "")
                                for f in ("dataset_id", "example_id", "image", "main_language")
                            )
                            if id_re.search(meta_str):
                                metadata_id_hits.append([stem, record.get("dataset_id"), record.get("example_id")])
                            elif id_re.search(cleaned):
                                text_id_hit_count += 1
                                if len(text_id_samples) < 20:
                                    text_id_samples.append([stem, record.get("dataset_id"), record.get("example_id")])
                        matcher.feed(normalize_text(cleaned))
                if shard_rows != expected_count:
                    raise ValueError(f"row count mismatch in {stem}: {shard_rows} != {expected_count}")
                split_rows[split] += shard_rows

            passage_hits = matcher.finish()

    # 3) Candidate fingerprints + intra-draw perceptual check.
    fingerprints = {
        r["page_id"]: image_fingerprints(find_page_file(pages_dir, r, IMAGE_EXTS).read_bytes())
        for r in rows
    }
    intradraw_pairs, intradraw_matches, intradraw_borderline = audit_intradraw(fingerprints)

    # 4) Optional held-out (dev+test) perceptual check: prefer precomputed fingerprint cache,
    #    falling back to streaming Parquet shards only if the cache is absent or invalid.
    heldout_cache = (
        _load_valid_heldout_cache(effective_local_root, shards)
        if effective_local_root is not None
        else None
    )
    if skip_heldout_perceptual:
        heldout_info = {
            "heldout_perceptual_skipped": True,
            "heldout_perceptual": {
                "checked": False,
                "skipped": True,
                "reason": "skipped by --skip-heldout-perceptual",
            },
            "heldout_pages": {},
            "heldout_pairs": 0,
            "heldout_matches": [],
            "heldout_borderline_count": 0,
        }
    elif heldout_cache is not None:
        heldout_doc, vec64_path = heldout_cache
        heldout_info = {
            "heldout_perceptual_skipped": False,
            "heldout_perceptual": {
                "checked": True,
                "skipped": False,
                "source": "precomputed_cache",
                "cache_dir": str(effective_local_root),
            },
            **audit_heldout_perceptual_cached(heldout_doc, vec64_path, fingerprints),
        }
    elif dev_test_dir is None:
        if require_heldout_perceptual:
            raise FileNotFoundError(
                "CHURRO-DS held-out perceptual directory churro-dev-test/ is unavailable "
                "(Archive Test offline) and --require-heldout-perceptual was specified."
            )
        heldout_info = {
            "heldout_perceptual_skipped": True,
            "heldout_perceptual": {
                "checked": False,
                "skipped": True,
                "reason": "churro-dev-test unavailable (Archive Test offline)",
            },
            "heldout_pages": {},
            "heldout_pairs": 0,
            "heldout_matches": [],
            "heldout_borderline_count": 0,
        }
    else:
        require_heavy_lock("the held-out fingerprint cache is missing or stale, so this audit would stream the "
                           "Parquet shards (one such run reached the 12.8 GB memory guard)")
        heldout_info = {
            "heldout_perceptual_skipped": False,
            "heldout_perceptual": {
                "checked": True,
                "skipped": False,
                "source": "parquet_stream",
                "dir": str(dev_test_dir),
            },
            **audit_heldout_perceptual(
                shards, dev_test_dir, fingerprints, verify_shard_sha=verify_shard_sha
            ),
        }

    # 5) Manifest duplicate check.
    manifest_paths = manifests if manifests is not None else [
        RESULTS / "manifest.jsonl",
        RESULTS / "manifest-ext-v1.jsonl",
    ]
    manifest_dups = check_manifest_duplicates(rows, manifest_paths, ignore_stratum=stratum or None)

    source_label = "local internal-SSD index" if inventory_source == "local_index" else "Archive Test"
    index_mode_label = "precomputed fast index" if fast_index_used else "streaming shard snapshots"
    result: dict = {
        "stratum": stratum,
        "draw_sha256": draw_sha256,
        "release": PINNED_RELEASE,
        "inventory_source": inventory_source,
        "inventory_root": str(inventory_root),
        "fast_index_used": fast_index_used,
        "shards": len(shards),
        "split_rows": dict(split_rows),
        "anchors": len(anchors),
        "anchor_len": anchor_len,
        "anchor_stride": effective_stride,
        "metadata_identifier_hits": metadata_id_hits,
        "text_identifier_hits": text_id_hit_count,
        "text_identifier_samples": text_id_samples,
        "passage_hits": passage_hits[:50],
        "passage_hit_count": len(passage_hits),
        "image_byte_sha256_checked": total_churro_images,
        "image_byte_sha256_hits": image_hits,
        "intradraw_pairs": intradraw_pairs,
        "intradraw_matches": intradraw_matches,
        "intradraw_borderline_count": intradraw_borderline,
        "manifest_duplicates": manifest_dups,
        **heldout_info,
        "peak_rss_mb": peak_rss_mb(),
        "method": (
            f"All {len(shards)} pinned shards ({sum(split_rows.values()):,} records) audited locally "
            f"via churro_audit_stream.py ({index_mode_label}) against verified metadata/text snapshots "
            f"and image-SHA-256 receipts on {source_label}; NFKD alnum-folded {anchor_len}-char passage "
            f"anchors (stride {effective_stride})."
        ),
    }
    if language_name:
        key = f"{re.sub(r'[^a-z0-9]+', '_', language_name.lower()).strip('_')}_language_records"
        result[key] = sum(v for k, v in languages.items() if k.lower() == language_name.lower())
    if script_regex:
        result["script_regex_records"] = script_record_count
    return result


DEAD_ENDS = REPO / "execution-plans" / "items" / "W52.bench-expand-slices" / "dead-ends.jsonl"
MANIFEST_URL_FIELDS = ("item_url", "work_url", "edition_url", "reference_url")


def _bare_url(url: str) -> str:
    return re.sub(r"^[a-z]+://(www\.)?", "", url.strip().lower()).rstrip("/")


def _find_known_work(id_re: re.Pattern[str] | None, source_url: str, manifests: list[Path], dead_ends: Path,
                     ignore_stratum: str) -> tuple[list[str], list[str], list[str]]:
    """(manifest strata that may be this work, other strata or ledger entries at the same URL, dead-end entries).

    One deposit can hold many works, so with identifiers a URL match alone is only reported, not held against
    the draw; without identifiers it is all there is to go on.
    """
    url = _bare_url(source_url)
    same_work: dict[str, str] = {}
    same_deposit: set[str] = set()
    for path in manifests:
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            stratum = str(row.get("stratum") or "")
            if stratum == ignore_stratum or stratum in same_work:
                continue
            urls = [_bare_url(str(row[f])) for f in MANIFEST_URL_FIELDS if row.get(f)]
            named = " ".join(str(row.get(f) or "") for f in ("collection", "source", *MANIFEST_URL_FIELDS))
            at_url = bool(url) and any(u == url or u.startswith((url + "/", url + "?", url + "#")) for u in urls)
            if (id_re is not None and id_re.search(named)) or (id_re is None and at_url):
                same_work[stratum] = str(row.get("collection") or row.get("source") or "")
            elif at_url:
                same_deposit.add(stratum)
    ledger: list[str] = []
    if dead_ends.is_file():
        for line in dead_ends.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            named = " ".join(str(row.get(f) or "") for f in ("portal_or_work", "source", "url", "reason"))
            title = str(row.get("portal_or_work") or row.get("source") or row.get("url") or "")
            at_url = bool(url) and url in named.lower()
            if (id_re is not None and id_re.search(named)) or (id_re is None and at_url):
                ledger.append(f"{title}: {str(row.get('reason') or '')[:240]}")
            elif at_url:
                same_deposit.add(f"dead end '{title}'")
    return ([f"{k}: {v}" for k, v in same_work.items()], sorted(same_deposit - set(same_work)), ledger)


def _passage_hits_by_record(anchors: list[str], norm_text_path: Path, temp_dir: Path) -> list[tuple[int, str]]:
    """(1-based record line, anchor) for every passage hit; record lines match churro-meta-index.tsv."""
    if not anchors:
        return []
    rg_bin = shutil.which("rg")
    if not rg_bin:
        with norm_text_path.open("r", encoding="utf-8") as fh:
            return [(n, a) for n, line in enumerate(fh, start=1) for a in anchors if a in line]
    anchors_path = temp_dir / "anchors.txt"
    anchors_path.write_text("\n".join(anchors) + "\n", encoding="utf-8")
    proc = subprocess.run([rg_bin, "-a", "-n", "-o", "-F", "-f", str(anchors_path), str(norm_text_path)],
                          capture_output=True, text=True, encoding="utf-8", check=False)
    if proc.returncode not in (0, 1):
        raise RuntimeError(f"ripgrep passage matcher exited with rc={proc.returncode}: {proc.stderr.strip()}")
    return [(int(n), a) for n, _, a in (line.partition(":") for line in proc.stdout.splitlines())]


def run_precheck(
    texts: list[str],
    *,
    identifiers_pattern: str = "",
    language_name: str = "",
    source_url: str = "",
    stratum: str = "",
    local_index_root: Path | None = None,
    manifests: list[Path] | None = None,
    dead_ends: Path | None = None,
    expected_shards: int | None = EXPECTED_SHARDS,
) -> dict:
    """Judge a text sample against the local CHURRO-DS fast index, the manifests and the dead-end ledger."""
    root = local_index_root or DEFAULT_LOCAL_INDEX_ROOT
    tree_path = root / "churro-tree.json"
    shards = json.loads(tree_path.read_text(encoding="utf-8")) if tree_path.is_file() else []
    meta = _load_valid_fast_index(root, tree_path, shards) if shards else None
    if meta is None or (expected_shards is not None and len(shards) != expected_shards):
        raise FileNotFoundError(f"no valid CHURRO-DS fast index in {root}; build it with --sync-index")
    anchors, _ = build_passage_anchors(texts)
    id_re = re.compile(identifiers_pattern, re.I) if identifiers_pattern else None

    with tempfile.TemporaryDirectory(prefix="churro-precheck-") as tmp:
        hits = _passage_hits_by_record(anchors, root / FAST_NORM_TEXT_NAME, Path(tmp))
    id_hits: list[list] = []
    text_id_hits = 0
    if id_re is not None:
        id_hits, text_id_hits, _, _ = _scan_identifiers_and_script_fast(
            root / FAST_META_INDEX_NAME, root / FAST_CLEAN_TEXT_NAME, id_re, None, identifiers_pattern, "")
    wanted = {n for n, _ in hits}
    subset_of: dict[int, str] = {}
    if wanted:
        with (root / FAST_META_INDEX_NAME).open("r", encoding="utf-8") as fh:
            for n, line in enumerate(fh, start=1):
                if n in wanted:
                    subset_of[n] = (line.rstrip("\n").split("\t") + [""] * 4)[3]
    passages = sorted({a for _, a in hits})
    subsets = Counter(subset_of.get(n, "?") for n in {n for n, _ in hits})
    samples: dict[str, str] = {}
    for n, a in hits:
        samples.setdefault(a, subset_of.get(n, "?"))

    same_work, same_deposit, ledger = _find_known_work(
        id_re, source_url,
        manifests if manifests is not None else [RESULTS / "manifest.jsonl", RESULTS / "manifest-ext-v1.jsonl"],
        dead_ends or DEAD_ENDS, stratum)
    id_subsets = Counter(str(h[1]) for h in id_hits)
    overlap = bool(passages or id_hits)
    aggregator = bool(re.search(r"huggingface\.co/.*churro", source_url, re.I))

    reasons: list[str] = []
    if not anchors:
        reasons.append("the sample is under 48 letters and digits, so no passage could be compared")
    if same_work:
        reasons.append("the manifests may already hold this work (check 3)")
    if ledger:
        reasons.append("the dead-end ledger names it; read why before going on")
    if overlap and not source_url:
        reasons.append("overlap found and no --source-url names the deposit the draw would come from")
    if id_hits and not passages:
        reasons.append("CHURRO-DS metadata matches the identifiers although the sample's passages do not")

    if overlap and aggregator:
        verdict = "reject"
        reasons = ["the source is a CHURRO-DS bundle, whose text is model-cleaned (checks 2 and 5)"]
    elif reasons:
        verdict = "needs review"
    elif overlap:
        verdict = "usable with exclusions"
        reasons.append("CHURRO-DS overlaps this text; check 2 allows the draw only on the conditions below")
    else:
        verdict = "clear"
        reasons.append("no CHURRO-DS passage or identifier match, and the work is in neither manifest nor ledger")

    confirm = ["this is a CHURRO-DS pre-check of a sample only: run the full audit on the staged draw, and the "
               "other check 2 corpora and checks 1 to 5"]
    confirm.append("the reference is human-made or human-verified and untouched (this tool cannot tell)")
    if overlap:
        confirm += [
            "scans and text come from the original upstream deposit of these subsets, with a rights record, "
            "never from CHURRO-DS or another aggregator's cleaned bundle",
            "the hits are the deposit itself, not a generic formula (false positive) or a widely mirrored text",
            "the manifest contamination note records the overlap and excludes CHURRO-3B and every other model "
            "trained on CHURRO-DS or the subset, then freeze with --allow-churro-overlap",
        ]
    result = {
        "verdict": verdict,
        "reasons": reasons,
        "anchors": len(anchors),
        "passage_hit_count": len(passages),
        "passage_subsets": dict(subsets.most_common()),
        "passage_samples": [[subset, a] for a, subset in list(samples.items())[:5]],
        "metadata_identifier_hit_count": len(id_hits),
        "metadata_identifier_subsets": dict(id_subsets.most_common()),
        "text_identifier_hits": text_id_hits,
        "manifest_matches": same_work,
        "same_url_entries": same_deposit,
        "dead_end_matches": ledger,
        "confirm": confirm,
    }
    if language_name:
        result["language_records"] = sum(v for k, v in meta["languages"].items() if k.lower() == language_name.lower())
    return result


def _print_precheck(result: dict) -> None:
    print(f"verdict: {result['verdict']}")
    for reason in result["reasons"]:
        print(f"  because {reason}")
    print(f"passage hits: {result['passage_hit_count']} of {result['anchors']} anchors; records by CHURRO subset: "
          f"{result['passage_subsets'] or 'none'}")
    for subset, passage in result["passage_samples"]:
        print(f"  [{subset}] {passage}")
    print(f"identifier matches: metadata {result['metadata_identifier_hit_count']} "
          f"{result['metadata_identifier_subsets'] or ''}, text {result['text_identifier_hits']}")
    if "language_records" in result:
        print(f"CHURRO-DS records in that language: {result['language_records']}")
    for label, key in (("manifest", "manifest_matches"), ("dead end", "dead_end_matches")):
        for entry in result[key][:8]:
            print(f"{label}: {entry}")
    if result["same_url_entries"]:
        print(f"also at that URL (other works of the deposit): {'; '.join(result['same_url_entries'][:8])}")
    print("still to confirm:")
    for line in result["confirm"]:
        print(f"  - {line}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lightweight streaming CHURRO-DS pre-freeze overlap & hygiene audit."
    )
    parser.add_argument("--stage", type=Path, default=None, help="Stage directory containing source-pairs.jsonl and pages/.")
    parser.add_argument("--out", type=Path, default=None, help="Output JSON path for the audit record.")
    parser.add_argument("--stratum", default="", help="Stratum ID (e.g. N53, L37).")
    parser.add_argument("--draw-sha256", default="", help="Draw digest SHA-256 if already computed.")
    parser.add_argument("--identifiers", default="", help="Case-insensitive regex of work/archive/editor identifiers.")
    parser.add_argument("--language", default="", help="Main CHURRO-DS language name to report explicitly (e.g. Arabic).")
    parser.add_argument("--script-regex", default="", help="Optional regex for target-script character hits in cleaned_transcription.")
    parser.add_argument("--extra-image-sha256", action="append", default=[], help="Extra SHA-256 (e.g. source PDF/DjVu) to check.")
    parser.add_argument(
        "--local-index-root",
        type=Path,
        default=None,
        help=f"Local internal-SSD CHURRO-DS index mirror (default: {DEFAULT_LOCAL_INDEX_ROOT}).",
    )
    parser.add_argument("--archive-root", type=Path, default=DEFAULT_ARCHIVE_ROOT, help="Root of ArchiveSuiteRehearsal-offload.")
    parser.add_argument("--anchor-len", type=int, default=48, help="Normalized passage anchor length (default: 48).")
    parser.add_argument("--anchor-stride", type=int, default=20, help="Initial anchor stride (default: 20).")
    parser.add_argument("--max-anchors", type=int, default=4000, help="Cap on anchor count to keep matcher RAM low (default: 4000).")
    parser.add_argument("--skip-heldout-perceptual", action="store_true", help="Skip dev/test parquet perceptual check.")
    parser.add_argument(
        "--require-heldout-perceptual",
        action="store_true",
        help="Fail with FileNotFoundError if churro-dev-test/ is unavailable instead of skipping gracefully.",
    )
    parser.add_argument(
        "--sync-index",
        action="store_true",
        help="Copy churro-tree.json, churro-metadata/*.jsonl.gz, and churro-image-sha256/*.json from --archive-root to --local-index-root, validate receipts, and build the fast index + held-out fingerprint cache.",
    )
    parser.add_argument(
        "--build-fast-index",
        action="store_true",
        help="Build precomputed flat fast-index files and held-out perceptual fingerprint cache inside --local-index-root without re-copying raw shards.",
    )
    parser.add_argument(
        "--no-fast-index",
        action="store_true",
        help="When used with --sync-index, skip building the precomputed fast index.",
    )
    parser.add_argument("--pairs", type=Path, default=None, help="Optional explicit path to source-pairs.jsonl.")
    parser.add_argument("--precheck", action="store_true",
                        help="Judge a text sample before building a draw; uses --sample, --identifiers, --language, --source-url.")
    parser.add_argument("--sample", action="append", default=[], help="UTF-8 text sample for --precheck (repeatable; - for stdin).")
    parser.add_argument("--source-url", default="", help="Deposit or work URL the draw would come from (--precheck).")
    args = parser.parse_args(argv)

    if args.sync_index:
        summary = sync_local_index(
            archive_root=args.archive_root,
            local_index_root=args.local_index_root or DEFAULT_LOCAL_INDEX_ROOT,
            meta_dirname=DEFAULT_META_DIRNAME,
            sha_dirname=DEFAULT_SHA_DIRNAME,
            build_fast=not args.no_fast_index,
        )
        print(json.dumps(summary, indent=2, ensure_ascii=False), flush=True)
        return 0

    if args.build_fast_index:
        local_root = args.local_index_root or DEFAULT_LOCAL_INDEX_ROOT
        dev_test_candidate = args.archive_root / DEFAULT_META_DIRNAME / "churro-dev-test"
        if not (dev_test_candidate.is_dir() and any(dev_test_candidate.glob("*.parquet"))):
            local_dev = local_root / "churro-dev-test"
            dev_test_candidate = local_dev if (local_dev.is_dir() and any(local_dev.glob("*.parquet"))) else None
        summary = build_fast_index(
            local_index_root=local_root,
            dev_test_dir=dev_test_candidate,
            build_heldout=True,
        )
        print(json.dumps(summary, indent=2, ensure_ascii=False), flush=True)
        return 0

    if args.precheck:
        if not args.sample:
            parser.error("--precheck needs --sample FILE (or - for stdin)")
        texts = [sys.stdin.read() if f == "-" else Path(f).read_text(encoding="utf-8") for f in args.sample]
        result = run_precheck(
            texts, identifiers_pattern=args.identifiers, language_name=args.language, source_url=args.source_url,
            stratum=args.stratum, local_index_root=args.local_index_root)
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        _print_precheck(result)
        return 0

    if args.skip_heldout_perceptual and args.require_heldout_perceptual:
        parser.error("--skip-heldout-perceptual and --require-heldout-perceptual are mutually exclusive")

    if args.stage is None or args.out is None:
        parser.error("--stage and --out are required unless --sync-index or --build-fast-index is set")

    result = run_local_audit(
        args.stage,
        stratum=args.stratum,
        draw_sha256=args.draw_sha256,
        identifiers_pattern=args.identifiers,
        language_name=args.language,
        script_regex=args.script_regex,
        extra_image_sha256=args.extra_image_sha256,
        local_index_root=args.local_index_root,
        archive_root=args.archive_root,
        anchor_len=args.anchor_len,
        anchor_stride=args.anchor_stride,
        max_anchors=args.max_anchors,
        skip_heldout_perceptual=args.skip_heldout_perceptual,
        require_heldout_perceptual=args.require_heldout_perceptual,
        pairs_path=args.pairs,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    summary = {k: v for k, v in result.items() if k not in ("heldout_borderline_top", "text_identifier_samples")}
    print(json.dumps(summary, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
