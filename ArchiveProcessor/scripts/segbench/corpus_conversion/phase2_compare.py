"""W49.colab-corpus-convert-full Stage 2 (Mac side): compare the two open-weight readings and rank the frontier queue.

The Sherlock kit is read twice with `cluster_ocr.py bulk`: Qwen3.6-35B-A3B (the primary reading) and Qwen3.5-9B
(the disagreement checker), each into its own output folder or `.tar` archive (`<packed sha>.jpg.txt`,
`_meta/<…>.json` with the page kind, `escalate-*.jsonl` for pages with no transcript). This compares them page
by page with normalized Levenshtein similarity and writes `frontier-queue.jsonl`, the durable, difficulty-ranked
list (§9.2) that spare $0 subscription capacity walks over weeks: pages the primary failed on first, then the
lowest similarity, ties broken handwritten > mixed > printed > typed. Every page is listed, so the queue can run
until the whole corpus has a frontier reading; `belowThreshold` marks the ones under the escalation threshold
(default 0.85). Passing `--db ocr.sqlite` also stores every page's primary and checker text, metadata and rank
in a single indexed SQLite database so Stage 3 and Stage 4 can look up OCR text without unpacking ~860k tiny files.

    python3 phase2_compare.py --kit KIT --primary OUT-35B[.tar] --checker OUT-9B[.tar] --out STATE [--db ocr.sqlite] [--threshold 0.85]
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sqlite3
import sys
import tarfile

from rapidfuzz.distance import Levenshtein

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inventory import atomic_json

KIND_RANK = {"handwritten": 0, "mixed": 1, "printed": 2, "typed": 3, "typewritten": 3}


def kit_pages(kit: Path) -> dict[str, dict]:
    """packed sha -> the kit's page row (the first one that stores it; duplicates share the reading)."""
    pages: dict[str, dict] = {}
    for rows in sorted(kit.glob("pages-*.jsonl")):
        for line in rows.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if "packedSHA256" in row:
                pages.setdefault(row["packedSHA256"], {"rows": []})["rows"].append(row)
    return pages


def _load_output_dir(out: Path) -> tuple[dict[str, str], dict[str, tuple[str | None, bool | None]], dict[str, str]]:
    texts: dict[str, str] = {}
    meta: dict[str, tuple[str | None, bool | None]] = {}
    reasons: dict[str, str] = {}
    for path in out.iterdir():
        name = path.name
        if name.endswith(".jpg.txt") and path.is_file():
            key = name[:-4]  # <sha>.jpg
            texts[key] = path.read_text(encoding="utf-8")
        elif name.startswith("escalate-") and name.endswith(".jsonl") and path.is_file():
            for line in path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                row = json.loads(line)
                reasons[row["image"]] = row.get("reason") or "failed"
    meta_dir = out / "_meta"
    if meta_dir.is_dir():
        for path in meta_dir.iterdir():
            name = path.name
            if name.endswith(".jpg.json") and path.is_file():
                key = name[:-5]  # <sha>.jpg
                info = json.loads(path.read_text(encoding="utf-8"))
                meta[key] = (info.get("kind"), info.get("table"))
    return texts, meta, reasons


def _load_output_tar(archive: Path) -> tuple[dict[str, str], dict[str, tuple[str | None, bool | None]], dict[str, str]]:
    texts: dict[str, str] = {}
    meta: dict[str, tuple[str | None, bool | None]] = {}
    reasons: dict[str, str] = {}
    with tarfile.open(archive, "r|") as tf:
        for member in tf:
            if not member.isfile():
                continue
            parts = member.name.split("/")
            base = parts[-1]
            if len(parts) == 2 and base.endswith(".jpg.txt"):
                handle = tf.extractfile(member)
                if handle is not None:
                    texts[base[:-4]] = handle.read().decode("utf-8")
            elif len(parts) == 3 and parts[1] == "_meta" and base.endswith(".jpg.json"):
                handle = tf.extractfile(member)
                if handle is not None:
                    info = json.loads(handle.read().decode("utf-8"))
                    meta[base[:-5]] = (info.get("kind"), info.get("table"))
            elif len(parts) == 2 and base.startswith("escalate-") and base.endswith(".jsonl"):
                handle = tf.extractfile(member)
                if handle is not None:
                    for line in handle.read().decode("utf-8").splitlines():
                        if not line.strip():
                            continue
                        row = json.loads(line)
                        reasons[row["image"]] = row.get("reason") or "failed"
    return texts, meta, reasons


def load_output(source: Path) -> tuple[dict[str, str], dict[str, tuple[str | None, bool | None]], dict[str, str]]:
    if source.is_file():
        return _load_output_tar(source)
    return _load_output_dir(source)


def _write_ocr_db(
    db_path: Path,
    queue: list[dict],
    primary_texts: dict[str, str],
    primary_meta: dict[str, tuple[str | None, bool | None]],
    primary_failed: dict[str, str],
    checker_texts: dict[str, str],
    checker_meta: dict[str, tuple[str | None, bool | None]],
    checker_failed: dict[str, str],
    summary: dict,
) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = db_path.with_suffix(".sqlite.tmp")
    if tmp.exists():
        tmp.unlink()
    conn = sqlite3.connect(tmp)
    try:
        conn.execute("PRAGMA journal_mode=OFF")
        conn.execute("PRAGMA synchronous=OFF")
        conn.execute(
            """
            CREATE TABLE pages (
                packed_sha256 TEXT PRIMARY KEY,
                primary_text TEXT,
                primary_kind TEXT,
                primary_table INTEGER,
                primary_reason TEXT,
                checker_text TEXT,
                checker_kind TEXT,
                checker_table INTEGER,
                checker_reason TEXT,
                kind TEXT,
                tier INTEGER NOT NULL,
                similarity REAL,
                below_threshold INTEGER NOT NULL,
                rank INTEGER NOT NULL
            )
            """
        )
        conn.execute("CREATE TABLE run_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        rows = []
        for r in queue:
            sha = r["packedSHA256"]
            key = f"{sha}.jpg"
            p_kind, p_table = primary_meta.get(key, (None, None))
            c_kind, c_table = checker_meta.get(key, (None, None))
            rows.append((
                sha,
                primary_texts.get(key),
                p_kind,
                None if p_table is None else int(bool(p_table)),
                primary_failed.get(key),
                checker_texts.get(key),
                c_kind,
                None if c_table is None else int(bool(c_table)),
                checker_failed.get(key),
                r["kind"],
                r["tier"],
                r["similarity"],
                int(bool(r["belowThreshold"])),
                r["rank"],
            ))
        conn.executemany(
            "INSERT INTO pages VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            rows,
        )
        conn.execute("CREATE INDEX idx_pages_rank ON pages(rank)")
        conn.execute("CREATE INDEX idx_pages_tier_below ON pages(tier, below_threshold)")
        conn.execute("INSERT INTO run_meta VALUES (?, ?)", ("summary", json.dumps(summary, sort_keys=True)))
        conn.commit()
    finally:
        conn.close()
    tmp.replace(db_path)


def compare(
    kit: Path,
    primary: Path,
    checker: Path,
    out: Path,
    *,
    threshold: float = 0.85,
    db_path: Path | None = None,
) -> dict:
    pages = kit_pages(kit)
    primary_texts, primary_meta, primary_failed = load_output(primary)
    checker_texts, checker_meta, checker_failed = load_output(checker)
    queue = []
    kind_counts: Counter[str] = Counter()
    below_by_kind: Counter[str] = Counter()
    for sha, info in pages.items():
        key = f"{sha}.jpg"
        first = primary_texts.get(key)
        second = checker_texts.get(key)
        p_kind = primary_meta.get(key, (None, None))[0]
        c_kind = checker_meta.get(key, (None, None))[0]
        kind = p_kind or c_kind
        row = {"packedSHA256": sha, "kind": kind,
               "sources": [{"sourceSHA256": r["sourceSHA256"], "page": r["page"],
                            "documentUUIDs": [d["documentUUID"] for d in r["documents"]]} for r in info["rows"]]}
        if first is None:
            row.update(tier=0, similarity=None, reason=primary_failed.get(key, "no primary reading"))
        elif second is None:
            row.update(tier=1, similarity=None, reason=checker_failed.get(key, "no checker reading"))
        else:
            similarity = Levenshtein.normalized_similarity(first, second)
            row.update(tier=2, similarity=round(similarity, 4), reason=None)
        row["belowThreshold"] = row["similarity"] is None or row["similarity"] < threshold
        k_label = (kind or "unknown").lower()
        kind_counts[k_label] += 1
        if row["belowThreshold"]:
            below_by_kind[k_label] += 1
        queue.append(row)
    queue.sort(key=lambda r: (r["tier"], r["similarity"] if r["similarity"] is not None else -1.0,
                              KIND_RANK.get((r["kind"] or "").lower(), 4), r["packedSHA256"]))
    for rank, row in enumerate(queue, 1):
        row["rank"] = rank
    out.mkdir(parents=True, exist_ok=True)
    target = out / "frontier-queue.jsonl"
    tmp = target.with_suffix(".jsonl.tmp")
    with tmp.open("w", encoding="utf-8") as handle:
        for r in queue:
            handle.write(json.dumps(r, sort_keys=True) + "\n")
    tmp.replace(target)
    summary = {
        "pages": len(queue),
        "primaryFailed": sum(r["tier"] == 0 for r in queue),
        "checkerMissing": sum(r["tier"] == 1 for r in queue),
        "compared": sum(r["tier"] == 2 for r in queue),
        "belowThreshold": sum(r["belowThreshold"] for r in queue),
        "threshold": threshold,
        "escalationShare": round(sum(r["belowThreshold"] for r in queue) / max(1, len(queue)), 4),
        "byKind": dict(sorted(kind_counts.items())),
        "belowThresholdByKind": dict(sorted(below_by_kind.items())),
    }
    atomic_json(out / "frontier-queue-summary.json", summary)
    if db_path is not None:
        _write_ocr_db(
            db_path, queue,
            primary_texts, primary_meta, primary_failed,
            checker_texts, checker_meta, checker_failed,
            summary,
        )
    return summary


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("--kit", type=Path, required=True)
    cli.add_argument("--primary", type=Path, required=True)
    cli.add_argument("--checker", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--db", type=Path, default=None, help="Optional SQLite DB to store all primary/checker OCR text and ranks")
    cli.add_argument("--threshold", type=float, default=0.85)
    args = cli.parse_args()
    print(json.dumps(compare(args.kit, args.primary, args.checker, args.out, threshold=args.threshold, db_path=args.db), indent=2))


if __name__ == "__main__":
    main()
