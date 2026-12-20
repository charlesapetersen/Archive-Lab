"""W49.colab-corpus-convert-full Stage 1 Sherlock kit: rotated 2048 px page JPEGs in tar shards, with a page manifest.

Each distinct convert page (source SHA-256 + page index, as in `phase2_rotation.py`) is rendered upright with
Phase 1's `pages.packed_bytes` (2048 px, JPEG q85, turned by its rotation decision) and stored once as
`<packed sha256>.jpg` in a tar shard of about `--shard-bytes`. `cluster_ocr.py bulk` keys pages by their relative
path, so the packed SHA is the page key on the cluster and back on the Mac.

Rotation: a page whose two detectors agree is turned by their answer; an escalated page uses its resolved answer
from the `resolved` table (written by the frontier step) and otherwise stops the build, unless
`--allow-unresolved`, which packs it unturned and marks it.

Resumable by shard: a shard is written as `.partial`, then its page rows (`pages-NNN.jsonl`) and the rename make it
final; a restart skips the pages of finished shards and discards a partial one. Sources are read-only.

    python3 phase2_kit.py build --out KIT [--shard-bytes 10000000000] [--workers 3] [--allow-unresolved]
    python3 phase2_kit.py verify --out KIT      # verify a full kit against the Stage 1 manifest
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack, closing
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import sys
import tarfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inventory import atomic_json, private_destination
from phase2_rotation import DEFAULT_STATE, SCHEMA, page_sources

DEFAULT_KIT = Path("/Volumes/Archive Test/W49.colab-corpus-convert-full/sherlock-kit")
# Deterministic decoder errors that cannot succeed on retry (transient I/O or OOM errors must still block).
PERMANENT_RENDER_ERRORS = (
    "render: UnidentifiedImageError:",
    "render: FileDataError:",
    "render: EmptyFileError:",
)
RESOLVED_SCHEMA = """CREATE TABLE IF NOT EXISTS resolved (
    source_sha TEXT NOT NULL, page INTEGER NOT NULL, clockwise INTEGER NOT NULL, route TEXT NOT NULL,
    at REAL NOT NULL, PRIMARY KEY (source_sha, page))"""


def page_documents(manifest: dict) -> dict[tuple[str, int], list[dict]]:
    """Every convert entry that reads each distinct source page (a shared source serves several entries)."""
    out: dict[tuple[str, int], list[dict]] = defaultdict(list)
    for entry in manifest["entries"]:
        if entry["action"] not in ("convert-pdf", "convert-image"):
            continue
        sha = entry["jpeg"]["sha256"] if "jpeg" in entry else entry["sha256"]
        for page in range(entry["pageCount"]):
            out[(sha, page)].append({
                "documentUUID": entry["documentUUID"],
                "derivedRelativePath": entry["derivedRelativePath"],
                "sourceGroup": entry["sourceGroup"],
                "itemType": entry["itemType"],
            })
    return out


def rotations(state: Path, *, allow_unresolved: bool) -> dict[tuple[str, int], dict]:
    with closing(sqlite3.connect(state / "rotation.sqlite")) as db:
        db.execute(SCHEMA)
        db.execute(RESOLVED_SCHEMA)
        resolved = {(s, p): (c, r) for s, p, c, r in db.execute("SELECT source_sha, page, clockwise, route FROM resolved")}
        out = {}
        for sha, page, vision, lcnet, error in db.execute("SELECT source_sha, page, vision, lcnet, error FROM pages"):
            key = (sha, page)
            if error is None and vision is not None and vision == lcnet:
                out[key] = {"clockwise": vision, "rotationRoute": "vision+lcnet"}
            elif key in resolved:
                out[key] = {"clockwise": resolved[key][0], "rotationRoute": resolved[key][1]}
            elif error is not None and error.startswith(PERMANENT_RENDER_ERRORS):
                out[key] = {"clockwise": 0, "rotationRoute": "rotation-render-error"}
            elif allow_unresolved:
                out[key] = {"clockwise": 0, "rotationRoute": "unresolved"}
        return out


def pack(job: tuple[str, int, str, int, int]) -> tuple[str, int, bytes | None, str | None]:
    from pages import packed_bytes

    path, page, size, clockwise = job[2], job[1], job[3], job[4]
    try:
        source = Path(path)
        if source.is_symlink() or source.stat().st_size != size:
            return job[0], page, None, "source changed since the inventory"
        return job[0], page, packed_bytes(source, page, clockwise), None
    except Exception as error:  # a damaged page is listed in the kit, not fatal
        return job[0], page, None, f"render: {type(error).__name__}: {error}"[:300]


def finished_shards(kit: Path) -> list[Path]:
    return sorted(p for p in kit.glob("pages-*.tar"))


class HashingStream:
    """Check a tar shard in the same sequential pass as its read or write."""

    def __init__(self, stream):
        self.stream = stream
        self.digest = hashlib.sha256()

    def read(self, size):
        data = self.stream.read(size)
        self.digest.update(data)
        return data

    def write(self, data):
        written = self.stream.write(data)
        if written != len(data):
            raise OSError("short write while packing a tar shard")
        self.digest.update(data)
        return written


def build(manifest_file: Path, state: Path, kit: Path, *, shard_bytes: int, workers: int,
          allow_unresolved: bool, limit: int | None = None) -> dict:
    manifest = json.loads(manifest_file.read_bytes())
    documents = page_documents(manifest)
    decided = rotations(state, allow_unresolved=allow_unresolved)
    kit.mkdir(mode=0o700, parents=True, exist_ok=True)
    for partial in kit.glob("*.partial"):
        partial.unlink()

    done: set[tuple[str, int]] = set()
    packed_seen: dict[str, str] = {}  # packed sha -> the shard that stores it
    for rows in sorted(kit.glob("pages-*.jsonl")):
        if not rows.with_suffix(".tar").is_file():
            rows.unlink()  # its tar never became final
            continue
        for line in rows.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            done.add((row["sourceSHA256"], row["page"]))
            if row.get("packedSHA256"):
                packed_seen.setdefault(row["packedSHA256"], row["shard"])

    todo, missing = [], []
    for sha, page, path, size in page_sources(manifest):
        key = (sha, page)
        if key in done:
            continue
        if key not in decided:
            missing.append(key)
            continue
        done.add(key)
        todo.append((sha, page, path, size, decided[key]["clockwise"]))
    if missing:
        raise SystemExit(f"{len(missing)} pages have no rotation decision yet (run phase2_rotation.py, resolve "
                         f"escalations, or pass --allow-unresolved); e.g. {missing[:3]}")
    if limit is not None:
        todo = todo[:limit]

    index = len(finished_shards(kit))
    tar = rows_out = archive = stream = None
    current = 0

    def open_shard():
        nonlocal tar, rows_out, archive, stream, current
        name = f"pages-{index:03d}"
        archive = shard_files.enter_context((kit / f"{name}.tar.partial").open("wb"))
        stream = HashingStream(archive)
        tar = shard_files.enter_context(tarfile.open(fileobj=stream, mode="w|", format=tarfile.PAX_FORMAT,
                                                    bufsize=1024 * 1024))
        rows_out = []
        current = 0

    def close_shard():
        nonlocal tar, rows_out, archive, stream, index
        name = f"pages-{index:03d}"
        tar.close()
        archive.flush()
        os.fsync(archive.fileno())
        digest = stream.digest.hexdigest()
        shard_files.close()
        # The stage job on the cluster checks each uploaded shard against this before unpacking it.
        with (kit / f"{name}.tar.sha256").open("w", encoding="ascii") as checksum:
            checksum.write(f"{digest}  {name}.tar\n")
            checksum.flush()
            os.fsync(checksum.fileno())
        with (kit / f"{name}.jsonl").open("w", encoding="utf-8") as pages:
            for row in rows_out:
                pages.write(json.dumps(row, sort_keys=True) + "\n")
            pages.flush()
            os.fsync(pages.fileno())
        os.replace(kit / f"{name}.tar.partial", kit / f"{name}.tar")
        directory = os.open(kit, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
        print(f"Finished {name}: {len(rows_out)} page rows", file=sys.stderr, flush=True)
        index += 1
        tar = rows_out = archive = stream = None

    with ExitStack() as shard_files, ProcessPoolExecutor(max_workers=workers) as pool:
        window = workers * 128  # bound queued results while the parent flushes a shard
        batches = (todo[start:start + window] for start in range(0, len(todo), window))
        packed_pages = (result for batch in batches for result in pool.map(pack, batch, chunksize=8))
        for sha, page, data, error in packed_pages:
            row = {"sourceSHA256": sha, "page": page, **decided[(sha, page)], "documents": documents[(sha, page)]}
            rotation_render_error = row["rotationRoute"] == "rotation-render-error"
            if error is not None and not (rotation_render_error and error.startswith(PERMANENT_RENDER_ERRORS)):
                if tar is not None:
                    close_shard()
                raise SystemExit(f"could not pack source {(sha, page)}: {error}; retry build after checking the error")
            if error is None and rotation_render_error:
                if tar is not None:
                    close_shard()
                raise SystemExit(f"source {(sha, page)} failed rotation render earlier but rendered now; "
                                 f"run phase2_rotation.py run --retry-errors before packing")
            if tar is None:
                open_shard()
            if error is not None:
                row["error"] = error
            else:
                digest = hashlib.sha256(data).hexdigest()
                if digest not in packed_seen:  # identical renders are stored once
                    packed_seen[digest] = f"pages-{index:03d}.tar"
                    info = tarfile.TarInfo(f"{digest}.jpg")
                    info.size, info.mtime, info.mode = len(data), 0, 0o644
                    tar.addfile(info, io.BytesIO(data))
                    current += len(data)
                else:
                    row["duplicateRender"] = True
                row.update(packedSHA256=digest, bytes=len(data), shard=packed_seen[digest])
            rows_out.append(row)
            if current >= shard_bytes:
                close_shard()
        if tar is not None:
            close_shard()
    return summarize(manifest_file, kit)


def summarize(manifest_file: Path, kit: Path) -> dict:
    shards, pages, errors, members, by_route, turned, total = [], 0, 0, 0, defaultdict(int), 0, 0
    for tar_path in finished_shards(kit):
        rows = [json.loads(l) for l in tar_path.with_suffix(".jsonl").read_text(encoding="utf-8").splitlines()]
        pages += len(rows)
        errors += sum("error" in r for r in rows)
        stored = sum(1 for r in rows if "packedSHA256" in r and not r.get("duplicateRender"))
        members += stored
        for r in rows:
            by_route[r["rotationRoute"]] += 1
            turned += r["clockwise"] != 0
        size = tar_path.stat().st_size
        total += size
        checksum = tar_path.with_suffix(".tar.sha256")
        shards.append({"tar": tar_path.name, "bytes": size, "pages": len(rows), "members": stored,
                       "sha256": checksum.read_text(encoding="ascii").split()[0] if checksum.is_file() else None})
    result = {"manifest": str(manifest_file), "shards": shards, "pages": pages, "members": members,
              "errors": errors, "turned": turned, "byRotationRoute": dict(by_route), "bytes": total}
    atomic_json(kit / "kit.json", result)
    return result


SEGBENCH = Path(__file__).resolve().parent.parent
PACK_CODE = {  # what cluster_ocr.py bulk imports, at the paths it expects (it puts its parent folder on sys.path)
    "institutional-compute/cluster_ocr.py": "institutional-compute/cluster_ocr.py",
    "institutional-compute/models.sh": "institutional-compute/models.sh",
    "ocr_panel.py": "ocr_panel.py",
    "ocr_truth.py": "ocr_truth.py",
    "corpus_survey.py": "corpus_survey.py",
}


def assemble_pack(kit: Path, pack: Path, manifest_file: Path) -> dict:
    """The small Sherlock pack folder: support scripts, the reader code, kit.json and the page rows (no images;
    the owner uploads the tar shards through the DTN)."""
    import shutil

    summary = json.loads((kit / "kit.json").read_text(encoding="utf-8"))
    expected_pages = len(page_documents(json.loads(manifest_file.read_bytes())))
    if summary["pages"] != expected_pages:
        raise SystemExit(f"kit has {summary['pages']} page rows, expected {expected_pages}; finish building first")
    if not summary["shards"] or any(not s.get("sha256") for s in summary["shards"]):
        raise SystemExit("every finished shard needs its SHA-256 (rebuild with this version)")
    missing = [s["tar"] for s in summary["shards"]
               if not (kit / s["tar"]).is_file() or not (kit / f"{s['tar']}.sha256").is_file()]
    if missing:
        raise SystemExit(f"kit.json lists shards that are not in the kit: {missing[:3]}")
    if pack.exists():
        raise SystemExit(f"{pack} exists: a pack is frozen once made")
    (pack / "support").mkdir(parents=True)
    shutil.copytree(SEGBENCH / "sherlock" / "corpus-phase2", pack / "support" / "corpus-phase2")
    (pack / "support" / "sherlock").mkdir()
    shutil.copy2(SEGBENCH / "sherlock" / "sh.env", pack / "support" / "sherlock" / "sh.env")
    shutil.copytree(SEGBENCH / "sherlock" / "bin", pack / "support" / "sherlock" / "bin")
    for source, target in PACK_CODE.items():
        (pack / "code" / target).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SEGBENCH / source, pack / "code" / target)
    shutil.copy2(kit / "kit.json", pack / "kit.json")
    for rows in sorted(kit.glob("pages-*.jsonl")):
        shutil.copy2(rows, pack / rows.name)
    return {"pack": str(pack), "shards": len(summary["shards"]), "pages": summary["pages"],
            "members": summary["members"], "upload": [s["tar"] for s in summary["shards"]]}


def verify(kit: Path, manifest_file: Path) -> dict:
    """Check complete source-page coverage, document mappings and uploaded tar checksums."""
    manifest = json.loads(manifest_file.read_bytes())
    expected = page_documents(manifest)
    expected_pages = len(expected)
    summary = json.loads((kit / "kit.json").read_text(encoding="utf-8"))
    tar_paths = finished_shards(kit)
    if [path.name for path in tar_paths] != [shard["tar"] for shard in summary["shards"]]:
        raise SystemExit("kit.json does not list exactly the finished tar shards")
    stored: dict[str, tuple[str, int]] = {}
    bad_members = bad_shards = 0
    for tar_path, shard in zip(tar_paths, summary["shards"], strict=True):
        with tar_path.open("rb") as source:
            reader = HashingStream(source)
            members_before = len(stored)
            with tarfile.open(fileobj=reader, mode="r|", bufsize=1024 * 1024) as tar:
                for member in tar:
                    if not member.isfile():
                        bad_members += 1
                        continue
                    with tar.extractfile(member) as payload:
                        digest = hashlib.sha256(payload.read()).hexdigest()
                    if member.name != f"{digest}.jpg" or digest in stored:
                        bad_members += 1
                    stored[digest] = (tar_path.name, member.size)
            while reader.read(1024 * 1024):  # include the tar's terminating blocks in the shard digest
                pass
        checksum = reader.digest.hexdigest()
        sidecar = tar_path.with_suffix(".tar.sha256").read_text(encoding="ascii").split()
        if (sidecar != [checksum, tar_path.name] or shard["sha256"] != checksum
                or shard["bytes"] != tar_path.stat().st_size or shard["members"] != len(stored) - members_before):
            bad_shards += 1
        print(f"Checked archive {tar_path.name}", file=sys.stderr, flush=True)

    referenced = set()
    rows = known_render_errors = bad_rows = missing_members = 0
    for tar_path, shard in zip(tar_paths, summary["shards"], strict=True):
        rows_before = rows
        with tar_path.with_suffix(".jsonl").open(encoding="utf-8") as page_rows:
            for line in page_rows:
                rows += 1
                row = json.loads(line)
                key = (row["sourceSHA256"], row["page"])
                if expected.pop(key, None) != row["documents"] or row["rotationRoute"] == "unresolved":
                    bad_rows += 1
                digest = row.get("packedSHA256")
                if "error" in row:
                    if (digest is None and row["rotationRoute"] == "rotation-render-error"
                            and row["error"].startswith(PERMANENT_RENDER_ERRORS)):
                        known_render_errors += 1
                    else:
                        bad_rows += 1
                elif digest is None or stored.get(digest) != (row.get("shard"), row.get("bytes")):
                    missing_members += 1
                else:
                    referenced.add(digest)
        if rows - rows_before != shard["pages"]:
            bad_shards += 1

    unreferenced_members = len(stored) - len(referenced)
    summary_ok = (rows == expected_pages == summary["pages"] and len(stored) == summary["members"]
                  and known_render_errors == summary["errors"])
    ok = summary_ok and not (expected or bad_rows or bad_shards or bad_members or missing_members or unreferenced_members)
    return {"pages": rows, "expectedPages": expected_pages, "missingPages": len(expected), "badRows": bad_rows,
            "knownRenderErrors": known_render_errors, "members": len(stored), "badShards": bad_shards,
            "badMembers": bad_members, "rowsWithoutMember": missing_members,
            "membersWithoutRows": unreferenced_members, "summaryOK": summary_ok, "ok": ok}


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("command", choices=("build", "verify", "pack"))
    cli.add_argument("--pack", type=Path, help="pack: the folder to create")
    cli.add_argument("--state", type=Path, default=DEFAULT_STATE)
    cli.add_argument("--manifest", type=Path, default=None, help="default: STATE/phase2-manifest.json")
    cli.add_argument("--out", type=Path, default=DEFAULT_KIT)
    cli.add_argument("--shard-bytes", type=int, default=10_000_000_000)
    cli.add_argument("--workers", type=int, default=3)
    cli.add_argument("--limit", type=int, default=None)
    cli.add_argument("--allow-unresolved", action="store_true")
    args = cli.parse_args()
    os.umask(0o077)
    manifest = args.manifest or args.state / "phase2-manifest.json"
    roots = json.loads(manifest.read_bytes())["sourceRootByTree"].values()
    kit = private_destination(args.out, *roots)
    if args.command == "build":
        print(json.dumps(build(manifest, args.state, kit, shard_bytes=args.shard_bytes, workers=args.workers,
                               allow_unresolved=args.allow_unresolved, limit=args.limit), indent=2))
    elif args.command == "pack":
        if args.pack is None:
            raise SystemExit("pack needs --pack DIR")
        pack_dir = private_destination(args.pack, *roots)
        print(json.dumps(assemble_pack(kit, pack_dir, manifest), indent=2))
    else:
        result = verify(kit, manifest)
        print(json.dumps(result, indent=2))
        if not result["ok"]:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
