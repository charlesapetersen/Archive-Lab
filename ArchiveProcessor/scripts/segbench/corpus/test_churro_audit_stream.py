"""Unit tests for churro_audit_stream.py on synthetic shards and images (no network)."""
from __future__ import annotations

import fcntl
import gzip
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from PIL import Image, ImageDraw

import churro_audit_stream as cas
import churro_overlap

_HEAVY_RUN = Path(__file__).resolve().parents[4] / "ops" / "autonomous" / "heavy-run.py"


def _make_jpeg(seed: int) -> bytes:
    im = Image.new("RGB", (240, 320), (242, 236, 224))
    draw = ImageDraw.Draw(im)
    for idx in range(14):
        y = 20 + idx * 20
        x0 = 20 + ((seed * 19 + idx * 11) % 35)
        x1 = 210 - ((seed * 13 + idx * 7) % 35)
        draw.rectangle([x0, y, x1, y + 6], fill=(30 + (seed * 7) % 40, 25, 20))
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=92)
    return buf.getvalue()


def _build_synthetic_inventory(
    root: Path,
    churro_records: list[dict],
    churro_shas: list[str],
    shard_oid: str = "a" * 64,
) -> Path:
    meta_root = root / cas.DEFAULT_META_DIRNAME
    meta_dir = meta_root / "churro-metadata"
    sha_dir = root / cas.DEFAULT_SHA_DIRNAME / "churro-image-sha256"
    meta_dir.mkdir(parents=True, exist_ok=True)
    sha_dir.mkdir(parents=True, exist_ok=True)

    tree = [{"path": "data/train-00000-of-00001.parquet", "lfs": {"oid": shard_oid}}]
    (meta_root / "churro-tree.json").write_text(json.dumps(tree), encoding="utf-8")

    with gzip.open(meta_dir / "train-00000-of-00001.jsonl.gz", "wt", encoding="utf-8") as fh:
        for rec in churro_records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    receipt = {
        "release": cas.PINNED_RELEASE,
        "shard_sha256": shard_oid,
        "image_sha256": churro_shas,
    }
    (sha_dir / "train-00000-of-00001.json").write_text(json.dumps(receipt), encoding="utf-8")
    return root


def _build_synthetic_local_index(
    root: Path,
    churro_records: list[dict],
    churro_shas: list[str],
    shard_oid: str = "a" * 64,
) -> Path:
    meta_dir = root / "churro-metadata"
    sha_dir = root / "churro-image-sha256"
    meta_dir.mkdir(parents=True, exist_ok=True)
    sha_dir.mkdir(parents=True, exist_ok=True)

    tree = [{"path": "data/train-00000-of-00001.parquet", "lfs": {"oid": shard_oid}}]
    (root / "churro-tree.json").write_text(json.dumps(tree), encoding="utf-8")

    with gzip.open(meta_dir / "train-00000-of-00001.jsonl.gz", "wt", encoding="utf-8") as fh:
        for rec in churro_records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    receipt = {
        "release": cas.PINNED_RELEASE,
        "shard_sha256": shard_oid,
        "image_sha256": churro_shas,
    }
    (sha_dir / "train-00000-of-00001.json").write_text(json.dumps(receipt), encoding="utf-8")
    return root


def _make_minimal_stage(root: Path, seed: int = 11, text: str = "Chronicle of the archival guild.") -> tuple[Path, str]:
    stage = root / "stage"
    pages = stage / "pages"
    pages.mkdir(parents=True, exist_ok=True)
    img = _make_jpeg(seed)
    sha = hashlib.sha256(img).hexdigest()
    tsha = hashlib.sha256(text.encode("utf-8")).hexdigest()
    (pages / "src__p1.jpg").write_bytes(img)
    (pages / "src__p1.txt").write_text(text, encoding="utf-8")
    (stage / "source-pairs.jsonl").write_text(
        json.dumps({"source": "src", "page_id": "p1", "image_sha256": sha, "truth_sha256": tsha}) + "\n",
        encoding="utf-8",
    )
    return stage, sha


class HeavyLockExemptionTests(unittest.TestCase):
    """The two freeze-time checks skip the queue; their memory-heavy paths do not."""

    def _run_while_locked(self, state: Path, command: list[str]) -> int | None:
        """Exit code of `heavy-run.py run -- command` while another job holds heavy.lock; None if it queued."""
        env = {k: v for k, v in os.environ.items() if k not in ("ARCHIVE_HEAVY_TOKEN", "MAC_HEAVY_HELD")}
        env.update(MAC_HEAVY_LOCK=str(state / "mac.lock"), AGENT_MANAGER_HEAVY_LOCK="")
        with (state / "heavy.lock").open("a+") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                return subprocess.run([sys.executable, str(_HEAVY_RUN), "--state", str(state), "run", "--", *command],
                                      env=env, capture_output=True, timeout=8).returncode
            except subprocess.TimeoutExpired:
                return None

    def test_exempt_scripts_run_while_the_lock_is_held(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("churro_audit_stream.py", "freeze_stratum.py"):
                script = str(Path(__file__).resolve().parent / name)
                self.assertEqual(self._run_while_locked(Path(tmp), ["python3", script, "--help"]), 0, name)

    def test_shell_strings_pipelines_and_index_builds_still_queue(self):
        heavy = _load_heavy_run()
        script = str(Path(__file__).resolve().parent / "churro_audit_stream.py")
        for command in (["bash", "-c", f"python3 {script} --help"],
                        ["python3", "-c", "pass", script],
                        ["python3", "-u", script],
                        ["python3", "build.py", script],
                        ["python3", "/tmp/freeze_stratum.py"],
                        ["python3", script, "--sync-index"],
                        ["python3", script, "--build-fast"],
                        ["echo", script]):
            self.assertFalse(heavy.exempt(command), command)
        self.assertTrue(heavy.exempt(["/usr/bin/python3", script, "--stage", "x", "--skip-heldout-perceptual"]))

    def test_heavy_paths_refuse_without_a_lock(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {}, clear=True):
            root = Path(tmp)
            stage, _ = _make_minimal_stage(root)
            archive = _build_synthetic_inventory(root / "archive", [{"cleaned_transcription": "x"}], ["b" * 64])
            kwargs = dict(archive_root=archive, expected_shards=1, manifests=[])
            with mock.patch.object(cas, "MAX_UNLOCKED_MEGAPIXELS", 0.01):
                with self.assertRaisesRegex(RuntimeError, "megapixels.*--no-exempt"):
                    cas.run_local_audit(stage, **kwargs)
            dev_test = archive / cas.DEFAULT_META_DIRNAME / "churro-dev-test"
            dev_test.mkdir()
            (dev_test / "dev-00000-of-00001.parquet").write_bytes(b"PAR1")
            with self.assertRaisesRegex(RuntimeError, "Parquet shards.*--no-exempt"):
                cas.run_local_audit(stage, **kwargs)

    def test_strip_hashing_matches_a_whole_image_hash(self):
        im = Image.new("RGB", (40, 700), (1, 2, 3))
        ImageDraw.Draw(im).rectangle([3, 250, 30, 600], fill=(200, 10, 10))
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        self.assertEqual(churro_overlap.image_fingerprints(buf.getvalue())["pixel_sha256"],
                         hashlib.sha256(im.tobytes()).hexdigest())


def _load_heavy_run():
    spec = importlib.util.spec_from_file_location("heavy_run_under_test", _HEAVY_RUN)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ChurroAuditStreamTests(unittest.TestCase):
    def test_anchor_stride_auto_widens_under_cap(self):
        long_text = " ".join(f"word{i:04d}alpha" for i in range(600))
        anchors, stride = cas.build_passage_anchors([long_text], anchor_len=48, stride=4, max_anchors=150)
        self.assertLessEqual(len(anchors), 150)
        self.assertGreater(stride, 4)

    def test_streaming_audit_detects_clean_and_overlapping_cases(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            stage = tmp_path / "stage"
            pages = stage / "pages"
            pages.mkdir(parents=True)

            img1 = _make_jpeg(1)
            img2 = _make_jpeg(2)
            sha1 = hashlib.sha256(img1).hexdigest()
            sha2 = hashlib.sha256(img2).hexdigest()
            txt1 = "Chronicle of the coastal caravan trade written at Constantine in eighteen hundred ninety."
            txt2 = "Another independent archival folio describing regional irrigation customs and harvest taxes."
            tsha1 = hashlib.sha256(txt1.encode("utf-8")).hexdigest()
            tsha2 = hashlib.sha256(txt2.encode("utf-8")).hexdigest()

            (pages / "src__p1.jpg").write_bytes(img1)
            (pages / "src__p1.txt").write_text(txt1, encoding="utf-8")
            (pages / "src__p2.jpg").write_bytes(img2)
            (pages / "src__p2.txt").write_text(txt2, encoding="utf-8")

            rows = [
                {"source": "src", "page_id": "p1", "image_sha256": sha1, "truth_sha256": tsha1},
                {"source": "src", "page_id": "p2", "image_sha256": sha2, "truth_sha256": tsha2},
            ]
            (stage / "source-pairs.jsonl").write_text(
                "\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8"
            )

            # Build synthetic CHURRO-DS inventory with 1 image match, 1 passage match, 1 metadata ID hit.
            archive_root = _build_synthetic_inventory(
                tmp_path / "archive",
                churro_records=[
                    {
                        "dataset_id": "tarima_bulac",
                        "example_id": "ex_001",
                        "image": "ms410_001.jpg",
                        "main_language": "Arabic",
                        "cleaned_transcription": "Unrelated medieval Arabic deed without matching text.",
                    },
                    {
                        "dataset_id": "other_ds",
                        "example_id": "ex_002",
                        "image": "other.jpg",
                        "main_language": "French",
                        "cleaned_transcription": txt1,
                    },
                ],
                churro_shas=[sha1, "0" * 64],
            )

            manifest = tmp_path / "manifest-ext-v1.jsonl"
            manifest.write_text(
                json.dumps({"stratum": "OLD1", "source": "other", "page_id": "x1", "image_sha256": sha2, "truth_sha256": "f" * 64})
                + "\n",
                encoding="utf-8",
            )

            res = cas.run_local_audit(
                stage,
                stratum="N99",
                identifiers_pattern=r"tarima|bulac",
                language_name="Arabic",
                archive_root=archive_root,
                skip_heldout_perceptual=True,
                manifests=[manifest],
            )
            self.assertEqual(res["shards"], 1)
            self.assertEqual(res["split_rows"], {"train": 2})
            self.assertEqual(res["arabic_language_records"], 1)
            self.assertEqual(len(res["metadata_identifier_hits"]), 1)
            self.assertGreater(res["passage_hit_count"], 0)
            self.assertEqual(len(res["image_byte_sha256_hits"]), 1)
            self.assertEqual(res["image_byte_sha256_hits"][0]["candidate_page_id"], "p1")
            self.assertEqual(res["intradraw_pairs"], 1)
            self.assertEqual(res["intradraw_matches"], [])
            self.assertEqual(len(res["manifest_duplicates"]["image"]), 1)
            self.assertGreater(res["peak_rss_mb"], 0)

    def test_intradraw_exact_duplicate_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            stage = tmp_path / "stage"
            pages = stage / "pages"
            pages.mkdir(parents=True)

            img1 = _make_jpeg(7)
            sha1 = hashlib.sha256(img1).hexdigest()
            txt = "Short archival line."
            tsha = hashlib.sha256(txt.encode("utf-8")).hexdigest()
            for pid in ("p1", "p2"):
                (pages / f"src__{pid}.jpg").write_bytes(img1)
                (pages / f"src__{pid}.txt").write_text(txt, encoding="utf-8")

            rows = [
                {"source": "src", "page_id": "p1", "image_sha256": sha1, "truth_sha256": tsha},
                {"source": "src", "page_id": "p2", "image_sha256": sha1, "truth_sha256": tsha},
            ]
            (stage / "source-pairs.jsonl").write_text(
                "\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8"
            )
            archive_root = _build_synthetic_inventory(
                tmp_path / "archive",
                churro_records=[{"dataset_id": "none", "example_id": "1", "image": "a.jpg", "main_language": "Latin", "cleaned_transcription": "abc"}],
                churro_shas=["1" * 64],
            )
            res = cas.run_local_audit(
                stage,
                stratum="N98",
                archive_root=archive_root,
                skip_heldout_perceptual=True,
                manifests=[],
            )
            self.assertEqual(len(res["intradraw_matches"]), 1)
            self.assertEqual(res["intradraw_matches"][0][2], "exact_bytes")

    def test_release_mismatch_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            stage = tmp_path / "stage"
            pages = stage / "pages"
            pages.mkdir(parents=True)
            img1 = _make_jpeg(3)
            (pages / "src__p1.jpg").write_bytes(img1)
            (pages / "src__p1.txt").write_text("Some text", encoding="utf-8")
            (stage / "source-pairs.jsonl").write_text(
                json.dumps({"source": "src", "page_id": "p1", "image_sha256": hashlib.sha256(img1).hexdigest(), "truth_sha256": "0" * 64}) + "\n",
                encoding="utf-8",
            )
            archive_root = _build_synthetic_inventory(
                tmp_path / "archive",
                churro_records=[{"dataset_id": "x", "example_id": "1", "image": "a.jpg", "main_language": "Latin", "cleaned_transcription": "abc"}],
                churro_shas=["1" * 64],
            )
            rec_path = archive_root / cas.DEFAULT_SHA_DIRNAME / "churro-image-sha256" / "train-00000-of-00001.json"
            rec = json.loads(rec_path.read_text(encoding="utf-8"))
            rec["release"] = "deadbeef"
            rec_path.write_text(json.dumps(rec), encoding="utf-8")
            with self.assertRaises(ValueError):
                cas.run_local_audit(stage, archive_root=archive_root, skip_heldout_perceptual=True, manifests=[])

    def test_local_index_preferred_over_offline_archive_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            stage, sha1 = _make_minimal_stage(
                tmp_path,
                text="Chronicle of the coastal caravan trade written at Constantine in eighteen hundred ninety.",
            )
            local_idx = _build_synthetic_local_index(
                tmp_path / "local-index",
                churro_records=[
                    {
                        "dataset_id": "local_ds",
                        "example_id": "ex_1",
                        "image": "a.jpg",
                        "main_language": "Arabic",
                        "cleaned_transcription": "Unrelated archival deed.",
                    }
                ],
                churro_shas=[sha1],
            )
            missing_archive = tmp_path / "offline-archive-root"

            inv = cas.resolve_inventory_paths(
                local_index_root=local_idx,
                archive_root=missing_archive,
                meta_dirname=cas.DEFAULT_META_DIRNAME,
                sha_dirname=cas.DEFAULT_SHA_DIRNAME,
                expected_shards=1,
            )
            self.assertEqual(inv["inventory_source"], "local_index")
            self.assertEqual(inv["inventory_root"], local_idx)
            self.assertIsNone(inv["dev_test_dir"])

            res = cas.run_local_audit(
                stage,
                stratum="N97",
                local_index_root=local_idx,
                archive_root=missing_archive,
                expected_shards=1,
                skip_heldout_perceptual=True,
                manifests=[],
            )
            self.assertEqual(res["inventory_source"], "local_index")
            self.assertEqual(res["inventory_root"], str(local_idx))
            self.assertEqual(res["shards"], 1)
            self.assertEqual(len(res["image_byte_sha256_hits"]), 1)

    def test_fallback_to_archive_root_when_local_index_missing_or_incomplete(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            stage, _ = _make_minimal_stage(tmp_path)
            archive_root = _build_synthetic_inventory(
                tmp_path / "archive",
                churro_records=[
                    {
                        "dataset_id": "arch_ds",
                        "example_id": "ex_1",
                        "image": "a.jpg",
                        "main_language": "Latin",
                        "cleaned_transcription": "Unrelated text.",
                    }
                ],
                churro_shas=["2" * 64],
            )

            # Case 1: local_index_root does not exist at all.
            missing_local = tmp_path / "no-such-local-index"
            inv_missing = cas.resolve_inventory_paths(
                local_index_root=missing_local,
                archive_root=archive_root,
                meta_dirname=cas.DEFAULT_META_DIRNAME,
                sha_dirname=cas.DEFAULT_SHA_DIRNAME,
                expected_shards=1,
            )
            self.assertEqual(inv_missing["inventory_source"], "archive_root")
            self.assertEqual(inv_missing["inventory_root"], archive_root)

            # Case 2: local_index_root exists with 1 shard, but expected_shards=2 (incomplete).
            incomplete_local = _build_synthetic_local_index(
                tmp_path / "incomplete-local-index",
                churro_records=[{"dataset_id": "x", "example_id": "1", "image": "a.jpg", "main_language": "Latin", "cleaned_transcription": "abc"}],
                churro_shas=["3" * 64],
            )
            res = cas.run_local_audit(
                stage,
                stratum="N96",
                local_index_root=incomplete_local,
                archive_root=archive_root,
                expected_shards=2,
                skip_heldout_perceptual=True,
                manifests=[],
            )
            self.assertEqual(res["inventory_source"], "archive_root")
            self.assertEqual(res["inventory_root"], str(archive_root))
            self.assertEqual(res["shards"], 1)

    def test_heldout_perceptual_graceful_skip_vs_require(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            stage, sha1 = _make_minimal_stage(tmp_path)
            local_idx = _build_synthetic_local_index(
                tmp_path / "local-index",
                churro_records=[
                    {
                        "dataset_id": "local_ds",
                        "example_id": "ex_1",
                        "image": "a.jpg",
                        "main_language": "French",
                        "cleaned_transcription": "Unrelated archival folio.",
                    }
                ],
                churro_shas=[sha1],
            )
            missing_archive = tmp_path / "offline-archive"

            # Graceful skip when churro-dev-test/ is absent and require_heldout_perceptual is False.
            res = cas.run_local_audit(
                stage,
                stratum="N95",
                local_index_root=local_idx,
                archive_root=missing_archive,
                expected_shards=1,
                skip_heldout_perceptual=False,
                require_heldout_perceptual=False,
                manifests=[],
            )
            self.assertTrue(res["heldout_perceptual_skipped"])
            self.assertEqual(
                res["heldout_perceptual"],
                {
                    "checked": False,
                    "skipped": True,
                    "reason": "churro-dev-test unavailable (Archive Test offline)",
                },
            )
            # Metadata, text, and exact image-SHA-256 checks still ran.
            self.assertEqual(res["split_rows"], {"train": 1})
            self.assertEqual(res["image_byte_sha256_checked"], 1)
            self.assertEqual(len(res["image_byte_sha256_hits"]), 1)

            # Raises FileNotFoundError when require_heldout_perceptual=True.
            with self.assertRaises(FileNotFoundError):
                cas.run_local_audit(
                    stage,
                    stratum="N95",
                    local_index_root=local_idx,
                    archive_root=missing_archive,
                    expected_shards=1,
                    skip_heldout_perceptual=False,
                    require_heldout_perceptual=True,
                    manifests=[],
                )

    def test_sync_local_index_copies_and_validates(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            stage, sha1 = _make_minimal_stage(tmp_path)
            archive_root = _build_synthetic_inventory(
                tmp_path / "archive",
                churro_records=[
                    {
                        "dataset_id": "sync_ds",
                        "example_id": "ex_1",
                        "image": "a.jpg",
                        "main_language": "Arabic",
                        "cleaned_transcription": "Archival deed from Fez.",
                    }
                ],
                churro_shas=[sha1],
            )
            local_idx = tmp_path / "fresh-local-index"

            summary = cas.sync_local_index(
                archive_root=archive_root,
                local_index_root=local_idx,
                meta_dirname=cas.DEFAULT_META_DIRNAME,
                sha_dirname=cas.DEFAULT_SHA_DIRNAME,
            )
            self.assertEqual(summary["status"], "ok")
            self.assertEqual(summary["release"], cas.PINNED_RELEASE)
            self.assertEqual(summary["shards"], 1)
            self.assertEqual(summary["metadata_files"], 1)
            self.assertEqual(summary["sha256_files"], 1)
            self.assertEqual(summary["total_images"], 1)
            self.assertGreater(summary["bytes_copied"], 0)
            self.assertTrue((local_idx / "churro-tree.json").is_file())
            self.assertTrue((local_idx / "churro-metadata" / "train-00000-of-00001.jsonl.gz").is_file())
            self.assertTrue((local_idx / "churro-image-sha256" / "train-00000-of-00001.json").is_file())

            # Audit works against the synced local index even with archive_root offline.
            res = cas.run_local_audit(
                stage,
                stratum="N94",
                local_index_root=local_idx,
                archive_root=tmp_path / "now-offline-archive",
                expected_shards=1,
                skip_heldout_perceptual=False,
                manifests=[],
            )
            self.assertEqual(res["inventory_source"], "local_index")
            self.assertEqual(len(res["image_byte_sha256_hits"]), 1)

            # CLI --sync-index mode returns 0 without requiring --stage/--out.
            cli_dest = tmp_path / "cli-local-index"
            rc = cas.main(["--sync-index", "--archive-root", str(archive_root), "--local-index-root", str(cli_dest)])
            self.assertEqual(rc, 0)
            self.assertTrue((cli_dest / "churro-tree.json").is_file())

    def test_ds_store_only_dev_test_dir_gracefully_skips(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            stage, sha1 = _make_minimal_stage(tmp_path)
            local_idx = _build_synthetic_local_index(
                tmp_path / "local-index",
                churro_records=[{"dataset_id": "ds", "example_id": "1", "image": "a.jpg", "main_language": "Latin", "cleaned_transcription": "abc"}],
                churro_shas=[sha1],
            )
            # Create churro-dev-test/ containing only .DS_Store (no .parquet shards).
            dev_test = local_idx / "churro-dev-test"
            dev_test.mkdir()
            (dev_test / ".DS_Store").write_bytes(b"macOS Finder metadata")

            inv = cas.resolve_inventory_paths(
                local_index_root=local_idx,
                archive_root=tmp_path / "offline-archive",
                expected_shards=1,
            )
            self.assertIsNone(inv["dev_test_dir"])

            res = cas.run_local_audit(
                stage,
                stratum="N93",
                local_index_root=local_idx,
                archive_root=tmp_path / "offline-archive",
                expected_shards=1,
                skip_heldout_perceptual=False,
                require_heldout_perceptual=False,
                manifests=[],
            )
            self.assertTrue(res["heldout_perceptual_skipped"])
            self.assertEqual(res["heldout_perceptual"]["reason"], "churro-dev-test unavailable (Archive Test offline)")

    def test_corrupt_local_tree_json_falls_back_to_archive_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            archive_root = _build_synthetic_inventory(
                tmp_path / "archive",
                churro_records=[{"dataset_id": "arch", "example_id": "1", "image": "a.jpg", "main_language": "Latin", "cleaned_transcription": "abc"}],
                churro_shas=["4" * 64],
            )
            corrupt_local = _build_synthetic_local_index(
                tmp_path / "corrupt-local",
                churro_records=[{"dataset_id": "loc", "example_id": "1", "image": "a.jpg", "main_language": "Latin", "cleaned_transcription": "abc"}],
                churro_shas=["5" * 64],
            )
            # Truncate/corrupt churro-tree.json in local_index_root.
            (corrupt_local / "churro-tree.json").write_text("{not valid json", encoding="utf-8")

            inv = cas.resolve_inventory_paths(
                local_index_root=corrupt_local,
                archive_root=archive_root,
                expected_shards=1,
            )
            self.assertEqual(inv["inventory_source"], "archive_root")
            self.assertEqual(inv["inventory_root"], archive_root)

            # Empty list JSON also falls back.
            (corrupt_local / "churro-tree.json").write_text("[]", encoding="utf-8")
            inv_empty = cas.resolve_inventory_paths(
                local_index_root=corrupt_local,
                archive_root=archive_root,
                expected_shards=1,
            )
            self.assertEqual(inv_empty["inventory_source"], "archive_root")

    def test_mutually_exclusive_heldout_cli_flags_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            with self.assertRaises(SystemExit) as ctx:
                cas.main([
                    "--stage", str(tmp_path / "stage"),
                    "--out", str(tmp_path / "out.json"),
                    "--skip-heldout-perceptual",
                    "--require-heldout-perceptual",
                ])
            self.assertEqual(ctx.exception.code, 2)

    def test_sync_local_index_rolls_back_on_mid_swap_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            archive_root = _build_synthetic_inventory(
                tmp_path / "archive",
                churro_records=[{"dataset_id": "new", "example_id": "1", "image": "a.jpg", "main_language": "Latin", "cleaned_transcription": "new"}],
                churro_shas=["a" * 64],
                shard_oid="b" * 64,
            )
            local_idx = _build_synthetic_local_index(
                tmp_path / "local-index",
                churro_records=[{"dataset_id": "old", "example_id": "1", "image": "a.jpg", "main_language": "Latin", "cleaned_transcription": "old"}],
                churro_shas=["1" * 64],
                shard_oid="c" * 64,
            )
            orig_tree = (local_idx / "churro-tree.json").read_text(encoding="utf-8")
            orig_receipt = (local_idx / "churro-image-sha256" / "train-00000-of-00001.json").read_text(encoding="utf-8")

            real_replace = os.replace
            calls = {"n": 0}

            def flaky_replace(src, dst):
                calls["n"] += 1
                # Fail on the 3rd replace (after churro-metadata was backed up & swapped, and churro-image-sha256 backed up).
                if calls["n"] == 4:
                    raise OSError("simulated mid-swap I/O failure")
                return real_replace(src, dst)

            with mock.patch("churro_audit_stream.os.replace", side_effect=flaky_replace):
                with self.assertRaises(OSError):
                    cas.sync_local_index(archive_root=archive_root, local_index_root=local_idx)

            # Verify previous local index was restored intact.
            self.assertEqual((local_idx / "churro-tree.json").read_text(encoding="utf-8"), orig_tree)
            self.assertEqual(
                (local_idx / "churro-image-sha256" / "train-00000-of-00001.json").read_text(encoding="utf-8"),
                orig_receipt,
            )
            self.assertTrue((local_idx / "churro-metadata" / "train-00000-of-00001.jsonl.gz").is_file())

    def test_fast_index_matches_streaming_audit_results_exactly(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            stage = tmp_path / "stage"
            pages = stage / "pages"
            pages.mkdir(parents=True)

            img1 = _make_jpeg(21)
            img2 = _make_jpeg(22)
            sha1 = hashlib.sha256(img1).hexdigest()
            sha2 = hashlib.sha256(img2).hexdigest()
            txt1 = "Chronicle of the coastal caravan trade written at Constantine in eighteen hundred ninety."
            txt2 = "Independent manuscript folio from Samarkand describing orchard water shares."
            tsha1 = hashlib.sha256(txt1.encode("utf-8")).hexdigest()
            tsha2 = hashlib.sha256(txt2.encode("utf-8")).hexdigest()

            (pages / "src__p1.jpg").write_bytes(img1)
            (pages / "src__p1.txt").write_text(txt1, encoding="utf-8")
            (pages / "src__p2.jpg").write_bytes(img2)
            (pages / "src__p2.txt").write_text(txt2, encoding="utf-8")
            (stage / "source-pairs.jsonl").write_text(
                "\n".join([
                    json.dumps({"source": "src", "page_id": "p1", "image_sha256": sha1, "truth_sha256": tsha1}),
                    json.dumps({"source": "src", "page_id": "p2", "image_sha256": sha2, "truth_sha256": tsha2}),
                ]) + "\n",
                encoding="utf-8",
            )

            records = [
                {
                    "dataset_id": "tarima_bulac",
                    "example_id": "ex_001",
                    "image": "ms410_001.jpg",
                    "main_language": "Arabic",
                    "cleaned_transcription": "وثيقة عربية قديمة في قسنطينة",
                },
                {
                    "dataset_id": "other_ds",
                    "example_id": "ex_002",
                    "image": "other.jpg",
                    "main_language": "French",
                    "cleaned_transcription": "Mentions Bulac archive.\n" + txt1,
                },
            ]
            local_idx = _build_synthetic_local_index(
                tmp_path / "local-index",
                churro_records=records,
                churro_shas=[sha1, "0" * 64],
            )

            # 1) Streaming baseline (no fast index yet)
            res_stream = cas.run_local_audit(
                stage,
                stratum="N90",
                identifiers_pattern=r"tarima|bulac",
                language_name="Arabic",
                script_regex=r"[\u0600-\u06FF]",
                local_index_root=local_idx,
                archive_root=tmp_path / "offline-archive",
                expected_shards=1,
                skip_heldout_perceptual=True,
                manifests=[],
            )
            self.assertFalse(res_stream["fast_index_used"])

            # 2) Build fast index via CLI --build-fast-index
            rc = cas.main(["--build-fast-index", "--local-index-root", str(local_idx), "--archive-root", str(tmp_path / "offline-archive")])
            self.assertEqual(rc, 0)
            for fname in (
                cas.FAST_INDEX_META_NAME,
                cas.FAST_NORM_TEXT_NAME,
                cas.FAST_CLEAN_TEXT_NAME,
                cas.FAST_META_INDEX_NAME,
                cas.FAST_IMAGE_SHA_NAME,
            ):
                self.assertTrue((local_idx / fname).is_file(), f"missing {fname}")

            # 3) Fast-index audit should match streaming results field-for-field
            res_fast = cas.run_local_audit(
                stage,
                stratum="N90",
                identifiers_pattern=r"tarima|bulac",
                language_name="Arabic",
                script_regex=r"[\u0600-\u06FF]",
                local_index_root=local_idx,
                archive_root=tmp_path / "offline-archive",
                expected_shards=1,
                skip_heldout_perceptual=True,
                manifests=[],
            )
            self.assertTrue(res_fast["fast_index_used"])
            for key in (
                "shards",
                "split_rows",
                "arabic_language_records",
                "script_regex_records",
                "metadata_identifier_hits",
                "text_identifier_hits",
                "text_identifier_samples",
                "passage_hits",
                "passage_hit_count",
                "image_byte_sha256_checked",
                "image_byte_sha256_hits",
            ):
                self.assertEqual(res_fast[key], res_stream[key], f"mismatch on {key}")
            self.assertEqual(res_fast["script_regex_records"], 1)
            self.assertEqual(res_fast["text_identifier_hits"], 1)

            # 4) Tampered fast-index file size falls back cleanly to streaming
            (local_idx / cas.FAST_NORM_TEXT_NAME).write_text("truncated\n", encoding="utf-8")
            res_fallback = cas.run_local_audit(
                stage,
                stratum="N90",
                local_index_root=local_idx,
                archive_root=tmp_path / "offline-archive",
                expected_shards=1,
                skip_heldout_perceptual=True,
                manifests=[],
            )
            self.assertFalse(res_fallback["fast_index_used"])

    def test_precomputed_heldout_fingerprint_cache_runs_pure_python_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            stage, sha1 = _make_minimal_stage(tmp_path, seed=31, text="Archival folio text for heldout cache test.")
            img_bytes = (stage / "pages" / "src__p1.jpg").read_bytes()
            fp1 = cas.image_fingerprints(img_bytes)
            fp_other = cas.image_fingerprints(_make_jpeg(99))

            dev_oid = "d" * 64
            local_idx = tmp_path / "local-index"
            meta_dir = local_idx / "churro-metadata"
            sha_dir = local_idx / "churro-image-sha256"
            meta_dir.mkdir(parents=True)
            sha_dir.mkdir(parents=True)
            tree = [
                {"path": "data/train-00000-of-00001.parquet", "lfs": {"oid": "a" * 64}},
                {"path": "data/dev-00000-of-00001.parquet", "lfs": {"oid": dev_oid}},
            ]
            (local_idx / "churro-tree.json").write_text(json.dumps(tree), encoding="utf-8")
            for stem, oid in (("train-00000-of-00001", "a" * 64), ("dev-00000-of-00001", dev_oid)):
                with gzip.open(meta_dir / f"{stem}.jsonl.gz", "wt", encoding="utf-8") as fh:
                    fh.write(json.dumps({"dataset_id": "d", "example_id": "1", "image": "a.jpg", "main_language": "Latin", "cleaned_transcription": "abc"}) + "\n")
                (sha_dir / f"{stem}.json").write_text(
                    json.dumps({"release": cas.PINNED_RELEASE, "shard_sha256": oid, "image_sha256": ["0" * 64]}),
                    encoding="utf-8",
                )

            # Write precomputed heldout-fingerprints.json + heldout-vec64.bin with 2 records (1 exact match, 1 unrelated)
            vec_bytes = bytes(fp_other["vec64"]) + bytes(fp1["vec64"])
            (local_idx / cas.HELDOUT_VEC64_BIN_NAME).write_bytes(vec_bytes)
            heldout_doc = {
                "schema_version": 1,
                "release": cas.PINNED_RELEASE,
                "vec64_file": cas.HELDOUT_VEC64_BIN_NAME,
                "vec64_sha256": hashlib.sha256(vec_bytes).hexdigest(),
                "vec64_dim": cas.VEC64_DIM,
                "shards": [{"path": "data/dev-00000-of-00001.parquet", "name": "dev-00000-of-00001.parquet", "oid": dev_oid}],
                "heldout_pages": {"dev": 2},
                "records": [
                    {
                        "shard": "dev-00000-of-00001.parquet",
                        "split": "dev",
                        "row_index": 1,
                        "split_index": 1,
                        "byte_sha256": fp_other["byte_sha256"],
                        "pixel_sha256": fp_other["pixel_sha256"],
                        "dhash64": fp_other["dhash64"],
                        "dhash256": fp_other["dhash256"],
                    },
                    {
                        "shard": "dev-00000-of-00001.parquet",
                        "split": "dev",
                        "row_index": 2,
                        "split_index": 2,
                        "byte_sha256": "9" * 64,  # force perceptual path rather than exact_bytes
                        "pixel_sha256": "8" * 64,
                        "dhash64": fp1["dhash64"],
                        "dhash256": fp1["dhash256"],
                    },
                ],
            }
            (local_idx / cas.HELDOUT_FP_JSON_NAME).write_text(json.dumps(heldout_doc), encoding="utf-8")

            res = cas.run_local_audit(
                stage,
                stratum="N89",
                local_index_root=local_idx,
                archive_root=tmp_path / "offline-archive",
                expected_shards=2,
                skip_heldout_perceptual=False,
                require_heldout_perceptual=True,
                manifests=[],
            )
            self.assertFalse(res["heldout_perceptual_skipped"])
            self.assertEqual(res["heldout_perceptual"]["source"], "precomputed_cache")
            self.assertEqual(res["heldout_pages"], {"dev": 2})
            self.assertEqual(res["heldout_pairs"], 2)
            self.assertEqual(len(res["heldout_matches"]), 1)
            self.assertEqual(res["heldout_matches"][0][2], "p1")
            self.assertEqual(res["heldout_matches"][0][3], "perceptual")


class PrecheckTests(unittest.TestCase):
    """--precheck judges a text sample before any page is downloaded or staged."""

    KEPT = "The orchard committee of the upper valley resolved to share the spring water by turns."
    CLEAN = "Accounts of a harbour pilot, noting tides, cargoes of salt and the price of new rope."

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        record = {"dataset_id": "valleyset", "example_id": "v1", "image": "v1.jpg", "main_language": "English",
                  "cleaned_transcription": self.KEPT}
        other = dict(record, dataset_id="otherset", cleaned_transcription="Unrelated parish minutes of a vestry.")
        self.index = _build_synthetic_local_index(self.root / "index", [other, record], ["0" * 64, "1" * 64])
        self.assertEqual(cas.main(["--build-fast-index", "--local-index-root", str(self.index),
                                   "--archive-root", str(self.root / "offline")]), 0)
        self.manifest = self.root / "manifest.jsonl"
        self.manifest.write_text(json.dumps({
            "stratum": "N9", "collection": "Harbour Pilot Daybook",
            "item_url": "https://deposit.example/records/7?member=pilot"}) + "\n")
        self.dead = self.root / "dead-ends.jsonl"
        self.dead.write_text(json.dumps({"portal_or_work": "Lantern Gazette", "reason": "cropped scans"}) + "\n")

    def check(self, text, **kwargs):
        return cas.run_precheck([text], local_index_root=self.index, manifests=[self.manifest],
                                dead_ends=self.dead, expected_shards=1, **kwargs)

    def test_clean_sample_is_clear(self):
        result = self.check(self.CLEAN, source_url="https://deposit.example/records/8", identifiers_pattern="rope co")
        self.assertEqual(result["verdict"], "clear")
        self.assertTrue(any("cannot tell" in line for line in result["confirm"]))

    def test_overlap_from_the_original_deposit_names_the_subset_and_conditions(self):
        result = self.check(self.KEPT, source_url="https://deposit.example/records/8", identifiers_pattern="orchard co")
        self.assertEqual(result["verdict"], "usable with exclusions")
        self.assertEqual(result["passage_subsets"], {"valleyset": 1})
        self.assertEqual(result["passage_samples"][0][0], "valleyset")
        self.assertTrue(any("original upstream deposit" in line for line in result["confirm"]))

    def test_overlap_without_a_deposit_or_from_the_cleaned_bundle_is_not_usable(self):
        self.assertEqual(self.check(self.KEPT)["verdict"], "needs review")
        bundle = "https://huggingface.co/datasets/stanford-oval/churro-dataset"
        self.assertEqual(self.check(self.KEPT, source_url=bundle)["verdict"], "reject")
        self.assertEqual(self.check("too short")["verdict"], "needs review")

    def test_known_works_are_flagged_and_a_shared_deposit_is_only_reported(self):
        self.assertIn("N9", self.check(self.CLEAN, identifiers_pattern="pilot daybook")["manifest_matches"][0])
        self.assertEqual(self.check(self.CLEAN, identifiers_pattern="lantern gazette")["verdict"], "needs review")
        shared = self.check(self.CLEAN, identifiers_pattern="salt ledger",
                            source_url="https://deposit.example/records/7")
        self.assertEqual((shared["verdict"], shared["same_url_entries"]), ("clear", ["N9"]))
        self.assertEqual(self.check(self.CLEAN, source_url="https://deposit.example/records/7")["verdict"],
                         "needs review")

    def test_cli_reads_stdin_without_stage_images(self):
        done = subprocess.run(
            [sys.executable, str(Path(cas.__file__)), "--precheck", "--sample", "-", "--local-index-root",
             str(self.index)], input=self.CLEAN, text=True, capture_output=True)
        # The CLI insists on the real shard count, so a one-shard index is refused rather than called clear.
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("--sync-index", done.stderr)
        canned = self.check(self.KEPT)
        with mock.patch.object(sys, "stdin", io.StringIO(self.KEPT)), \
                mock.patch.object(cas, "run_precheck", return_value=canned) as run, mock.patch("builtins.print"):
            self.assertEqual(cas.main(["--precheck", "--sample", "-"]), 0)
        self.assertEqual(run.call_args.args[0], [self.KEPT])


if __name__ == "__main__":
    unittest.main()
