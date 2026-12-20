#!/usr/bin/env python3
"""W52.colab-sherlock-g4-a100-fallback: stage and verify the G4/A100-only Colab packs for Sherlock.

Bundles `W46.seg-scale-96win-probe` (`seg-scale-96win-20261217`) and `2C-2` in
`W52.colab-jan15-p2-surplus` (`seg-2c2-teacher-20261217`) alongside the W49 full corpus
conversion Sherlock submission.

Commands:
  check  --pack DIR [--pack DIR ...]          Verify staged Colab pack(s) without writing tars.
  build  --out DIR [--pack DIR ...]           Verify and write deterministic .tar, .sha256, and g4-fallback.json.
  verify --dir DIR                            Verify an existing fallback kit directory against g4-fallback.json.

Pure stdlib; never contacts Sherlock or modifies the source Colab packs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tarfile
import tempfile
from typing import Any

DEFAULT_PACKS_ROOT = Path.home() / "Library" / "Application Support" / "Archive Suite" / "ArchiveSuite-Colab" / "packs"
DEFAULT_PACK_NAMES = (
    "seg-scale-96win-20261217",
    "seg-2c2-teacher-20261217",
)
MANIFEST_NAME = "g4-fallback.json"
_SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def safe_component(value: str, label: str) -> str:
    if not isinstance(value, str) or not value or value in (".", "..") or not _SAFE_NAME_RE.fullmatch(value):
        raise ValueError(f"unsafe {label}: {value!r}")
    return value


def ensure_contained(base: Path, target: Path, label: str) -> Path:
    base_r = base.resolve()
    target_r = target.resolve()
    try:
        target_r.relative_to(base_r)
    except ValueError as exc:
        raise ValueError(f"{label} escapes {base_r}: {target_r}") from exc
    return target_r


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _verify_pack(pack_dir: Path) -> dict[str, Any]:
    pack_dir = pack_dir.resolve()
    safe_component(pack_dir.name, "pack name")
    if not pack_dir.is_dir():
        raise ValueError(f"pack directory missing: {pack_dir}")
    meta_path = pack_dir / "pack-type.json"
    if not meta_path.is_file():
        raise ValueError(f"{pack_dir.name}: missing pack-type.json")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if meta.get("pack_type") != "vllm-seg":
        raise ValueError(f"{pack_dir.name}: expected pack_type='vllm-seg', got {meta.get('pack_type')!r}")
    candidates = meta.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise ValueError(f"{pack_dir.name}: pack-type.json has no candidates")
    cluster_seg = ensure_contained(
        pack_dir, pack_dir / "segbench" / "institutional-compute" / "cluster_seg.py", "cluster_seg.py"
    )
    if not cluster_seg.is_file():
        raise ValueError(f"{pack_dir.name}: missing segbench/institutional-compute/cluster_seg.py")
    images_dir = ensure_contained(pack_dir, pack_dir / "images", "images")
    if not images_dir.is_dir():
        raise ValueError(f"{pack_dir.name}: missing images/ directory")

    summary_candidates: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    total_requests = 0
    for cand in candidates:
        key = cand.get("key")
        model = cand.get("model")
        if not key or not model:
            raise ValueError(f"{pack_dir.name}: candidate missing key or model: {cand!r}")
        safe_component(key, "candidate key")
        if key in seen_keys:
            raise ValueError(f"{pack_dir.name}: duplicate candidate key: {key!r}")
        seen_keys.add(key)
        cdir = ensure_contained(pack_dir, pack_dir / key, f"candidate dir {key}")
        pack_json_path = cdir / "pack.json"
        windows_path = cdir / "windows.jsonl"
        if not pack_json_path.is_file() or not windows_path.is_file():
            raise ValueError(f"{pack_dir.name}/{key}: missing pack.json or windows.jsonl")
        pjson = json.loads(pack_json_path.read_text(encoding="utf-8"))
        expected_windows = int(pjson["windows"])
        actual_windows = 0
        with windows_path.open("r", encoding="utf-8") as wf:
            for line in wf:
                if line.strip():
                    actual_windows += 1
        if actual_windows != expected_windows:
            raise ValueError(
                f"{pack_dir.name}/{key}: windows.jsonl has {actual_windows} rows, pack.json says {expected_windows}"
            )
        total_requests += actual_windows

        cand_info: dict[str, Any] = {
            "key": key,
            "model": model,
            "windows": actual_windows,
            "max_model_len": int(cand.get("max_model_len", 32768)),
            "concurrency": int(cand.get("concurrency", 8)),
        }
        adapter_rel = cand.get("adapter_rel")
        if adapter_rel:
            if not isinstance(adapter_rel, str) or Path(adapter_rel).is_absolute():
                raise ValueError(f"{pack_dir.name}/{key}: unsafe adapter_rel: {adapter_rel!r}")
            adapter_dir = ensure_contained(pack_dir, pack_dir / adapter_rel, f"adapter_rel {adapter_rel}")
            if not adapter_dir.is_dir():
                raise ValueError(f"{pack_dir.name}/{key}: adapter directory missing: {adapter_rel}")
            if not (adapter_dir / "adapter_config.json").is_file():
                raise ValueError(f"{pack_dir.name}/{key}: missing adapter_config.json in {adapter_rel}")
            expected_shas = cand.get("adapter_sha256") or {}
            for fname, want_sha in sorted(expected_shas.items()):
                fpath = ensure_contained(adapter_dir, adapter_dir / fname, f"adapter file {fname}")
                if not fpath.is_file():
                    raise ValueError(f"{pack_dir.name}/{key}: adapter file missing: {adapter_rel}/{fname}")
                got_sha = sha256_file(fpath)
                if got_sha != want_sha:
                    raise ValueError(
                        f"{pack_dir.name}/{key}: sha256 mismatch for {adapter_rel}/{fname}: {got_sha} != {want_sha}"
                    )
            cand_info["adapter_rel"] = adapter_rel
            cand_info["base_model"] = cand["base_model"]
            cand_info["base_revision"] = cand.get("base_revision")
        summary_candidates.append(cand_info)

    image_count = sum(1 for p in images_dir.rglob("*") if p.is_file())
    if image_count == 0:
        raise ValueError(f"{pack_dir.name}: images/ contains no files")

    return {
        "name": pack_dir.name,
        "tag": meta.get("tag", ""),
        "pack_type": meta["pack_type"],
        "freeze_sha256": meta.get("freeze_sha256"),
        "quarantine_status": meta.get("quarantine_status"),
        "images": image_count,
        "total_requests": total_requests,
        "candidates": summary_candidates,
        "source_dir": str(pack_dir),
    }


def _collect_pack_dirs(args_packs: list[str] | None) -> list[Path]:
    if args_packs:
        return [Path(p) for p in args_packs]
    return [DEFAULT_PACKS_ROOT / name for name in DEFAULT_PACK_NAMES]


def _write_tar(pack_dir: Path, tar_path: Path) -> tuple[int, str]:
    with tar_path.open("wb") as raw:
        with tarfile.open(fileobj=raw, mode="w") as tf:
            for item in sorted(pack_dir.rglob("*")):
                rel = item.relative_to(pack_dir)
                if "__pycache__" in rel.parts or item.name.endswith(".pyc"):
                    continue
                if item.is_symlink():
                    ensure_contained(pack_dir, item, f"symlink {rel}")
                    continue
                if item.is_file():
                    ensure_contained(pack_dir, item, f"file {rel}")
                    tf.add(item, arcname=str(rel), recursive=False)
    size = tar_path.stat().st_size
    digest = sha256_file(tar_path)
    sha_path = tar_path.with_name(tar_path.name + ".sha256")
    sha_path.write_text(f"{digest}  {tar_path.name}\n", encoding="utf-8")
    return size, digest


def build_manifest(verified: list[dict[str, Any]], tar_meta: dict[str, tuple[int, str]]) -> dict[str, Any]:
    models_needed: list[dict[str, str | None]] = []
    seen_models: set[tuple[str, str | None]] = set()
    packs_out: list[dict[str, Any]] = []
    for entry in verified:
        name = entry["name"]
        size, digest = tar_meta[name]
        packs_out.append({
            "name": name,
            "tag": entry["tag"],
            "tar": f"{name}.tar",
            "bytes": size,
            "sha256": digest,
            "images": entry["images"],
            "total_requests": entry["total_requests"],
            "freeze_sha256": entry["freeze_sha256"],
            "quarantine_status": entry["quarantine_status"],
            "candidates": entry["candidates"],
        })
        for cand in entry["candidates"]:
            if cand.get("adapter_rel"):
                key = (cand["base_model"], cand.get("base_revision"))
            else:
                key = (cand["model"], None)
            if key not in seen_models:
                seen_models.add(key)
                models_needed.append({"model": key[0], "revision": key[1]})
    return {
        "schema": 1,
        "item": "W52.colab-sherlock-g4-a100-fallback",
        "models": models_needed,
        "packs": packs_out,
    }


def cmd_check(args: argparse.Namespace) -> int:
    pack_dirs = _collect_pack_dirs(args.pack)
    verified = [_verify_pack(p) for p in pack_dirs]
    print(json.dumps({"ok": True, "packs": [
        {k: v for k, v in e.items() if k != "source_dir"} for e in verified
    ]}, indent=2))
    return 0


def cmd_build(args: argparse.Namespace) -> int:
    out_dir = Path(args.out).resolve()
    out_dir.parent.mkdir(parents=True, exist_ok=True)
    if out_dir.exists() and any(out_dir.iterdir()):
        raise SystemExit(f"output directory already exists and is non-empty: {out_dir}")
    pack_dirs = _collect_pack_dirs(args.pack)
    verified = [_verify_pack(p) for p in pack_dirs]

    stage_dir = Path(tempfile.mkdtemp(prefix=f".{out_dir.name}.staging-", dir=str(out_dir.parent)))
    try:
        tar_meta: dict[str, tuple[int, str]] = {}
        for entry in verified:
            tar_path = stage_dir / f"{entry['name']}.tar"
            size, digest = _write_tar(Path(entry["source_dir"]), tar_path)
            tar_meta[entry["name"]] = (size, digest)
        manifest = build_manifest(verified, tar_meta)
        (stage_dir / MANIFEST_NAME).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        check = verify_kit_dir(stage_dir)
        if not check["ok"]:
            raise RuntimeError(f"staged kit failed verification: {check['problems']}")
        if out_dir.exists():
            out_dir.rmdir()
        os.rename(stage_dir, out_dir)
    except Exception:
        if stage_dir.exists():
            shutil.rmtree(stage_dir, ignore_errors=True)
        raise

    print(json.dumps({"ok": True, "out": str(out_dir), "manifest": str(out_dir / MANIFEST_NAME),
                      "packs": [{"name": p["name"], "tar": p["tar"], "bytes": p["bytes"],
                                 "total_requests": p["total_requests"]} for p in manifest["packs"]]}, indent=2))
    return 0


def verify_kit_dir(kit_dir: Path) -> dict[str, Any]:
    manifest_path = kit_dir / MANIFEST_NAME
    if not manifest_path.is_file():
        raise ValueError(f"missing {MANIFEST_NAME} in {kit_dir}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    packs = manifest.get("packs")
    if not isinstance(packs, list) or not packs:
        raise ValueError(f"{MANIFEST_NAME} lists no packs")
    problems: list[str] = []
    for p in packs:
        try:
            name = safe_component(p["name"], "pack name")
            tar_name = safe_component(p["tar"], "tar name")
        except ValueError as exc:
            problems.append(str(exc))
            continue
        if tar_name != f"{name}.tar":
            problems.append(f"unexpected tar name {tar_name!r} for pack {name!r}")
            continue
        tar_path = ensure_contained(kit_dir, kit_dir / tar_name, tar_name)
        sha_path = ensure_contained(kit_dir, kit_dir / f"{tar_name}.sha256", f"{tar_name}.sha256")
        if not tar_path.is_file():
            problems.append(f"missing tar: {tar_name}")
            continue
        if not sha_path.is_file():
            problems.append(f"missing sha256 file: {tar_name}.sha256")
            continue
        parts = sha_path.read_text(encoding="utf-8").strip().split()
        if len(parts) < 2 or parts[1] != tar_name:
            problems.append(f"{tar_name}.sha256 does not name {tar_name}")
            continue
        if parts[0] != p["sha256"]:
            problems.append(f"{tar_name}: .sha256 file differs from {MANIFEST_NAME}")
            continue
        got_sha = sha256_file(tar_path)
        if got_sha != p["sha256"]:
            problems.append(f"{tar_name}: sha256 mismatch ({got_sha} != {p['sha256']})")
    return {"ok": not problems, "packs": len(packs), "problems": problems}


def cmd_verify(args: argparse.Namespace) -> int:
    report = verify_kit_dir(Path(args.dir).resolve())
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("check", "build"):
        p = sub.add_parser(name)
        p.add_argument("--pack", action="append", help="Colab pack directory (repeatable; defaults to W46 96win + 2C-2)")
        if name == "build":
            p.add_argument("--out", required=True, help="Output directory for fallback tarballs and g4-fallback.json")
    p = sub.add_parser("verify")
    p.add_argument("--dir", required=True, help="Fallback kit directory containing g4-fallback.json and tarballs")
    args = ap.parse_args()
    if args.cmd == "check":
        return cmd_check(args)
    if args.cmd == "build":
        return cmd_build(args)
    return cmd_verify(args)


if __name__ == "__main__":
    raise SystemExit(main())
