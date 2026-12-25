"""Offline unit tests for freeze_stratum.py (mirroring, manifest/gt_review/register, dry-run, rollback)."""
from __future__ import annotations

import gzip
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from PIL import Image, ImageDraw

import churro_audit_stream as cas
import freeze_stratum as fs
import gt_integrity as gt


def _make_jpeg(seed: int) -> bytes:
    im = Image.new("RGB", (180, 240), (242, 236, 224))
    draw = ImageDraw.Draw(im)
    for idx in range(10):
        y = 16 + idx * 20
        x0 = 16 + ((seed * 17 + idx * 13) % 30)
        x1 = 160 - ((seed * 11 + idx * 7) % 30)
        draw.rectangle([x0, y, x1, y + 6], fill=(30 + (seed * 5) % 40, 24, 20))
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def _make_stage(root: Path, stratum: str = "N199", n_pages: int = 20) -> tuple[Path, list[dict]]:
    stage = root / "stage"
    pages = stage / "pages"
    pages.mkdir(parents=True)
    rows = []
    for i in range(1, n_pages + 1):
        img = _make_jpeg(i * 13 + 7)
        txt = f"Unique archival manuscript line number {i:03d} recorded in regional register.\n"
        pid = f"p{i:03d}"
        (pages / f"src__{pid}.jpg").write_bytes(img)
        (pages / f"src__{pid}.txt").write_text(txt, encoding="utf-8")
        rows.append({
            "stratum": stratum,
            "source": "src",
            "page_id": pid,
            "language": "Arabic",
            "script": "Arab",
            "era": "1880s",
            "kind": "Handwritten register",
            "collection": "Regional Test Archive",
            "item_url": f"https://example.org/item/{pid}",
            "reference_url": f"https://example.org/ref/{pid}",
            "licence": "CC BY 4.0",
            "convention": "Top to bottom.",
            "contamination": "None",
            "publish_image": False,
            "image_sha256": hashlib.sha256(img).hexdigest(),
            "truth_sha256": hashlib.sha256(txt.encode("utf-8")).hexdigest(),
        })
    (stage / "source-pairs.jsonl").write_text(
        "\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8"
    )
    return stage, rows


def _make_local_index(root: Path, churro_shas: list[str], churro_text: str = "Unrelated archival deed.") -> Path:
    idx = root / "churro-index"
    (idx / "churro-metadata").mkdir(parents=True)
    (idx / "churro-image-sha256").mkdir(parents=True)
    oid = "a" * 64
    (idx / "churro-tree.json").write_text(
        json.dumps([{"path": "data/train-00000-of-00001.parquet", "lfs": {"oid": oid}}]),
        encoding="utf-8",
    )
    with gzip.open(idx / "churro-metadata" / "train-00000-of-00001.jsonl.gz", "wt", encoding="utf-8") as fh:
        for i in range(len(churro_shas)):
            fh.write(json.dumps({
                "dataset_id": "other",
                "example_id": f"e{i}",
                "image": f"i{i}.jpg",
                "main_language": "Latin",
                "cleaned_transcription": churro_text,
            }) + "\n")
    (idx / "churro-image-sha256" / "train-00000-of-00001.json").write_text(
        json.dumps({"release": cas.PINNED_RELEASE, "shard_sha256": oid, "image_sha256": churro_shas}),
        encoding="utf-8",
    )
    cas.build_fast_index(idx, build_heldout=False)
    return idx


def _make_repo_fixtures(root: Path) -> dict[str, Path]:
    manifest = root / "manifest-ext-v1.jsonl"
    base_manifest = root / "manifest.jsonl"
    gt_review = root / "gt_review.json"
    registry = root / "world_era_provenance.json"
    plan = root / "bench_coverage_plan.json"
    manifest.write_text("", encoding="utf-8")
    base_manifest.write_text("", encoding="utf-8")
    gt_review.write_text(json.dumps({"modules": {}, "strata": {}, "readme_sha256": "0" * 64}), encoding="utf-8")
    registry.write_text(
        json.dumps({"schema_version": 2, "policy": "test", "strata": {}}),
        encoding="utf-8",
    )
    plan.write_text(
        json.dumps({"schema_version": 1, "stratum_assignments": {}, "updated_date": "2026-01-01"}),
        encoding="utf-8",
    )
    return {
        "manifest": manifest,
        "base_manifest": base_manifest,
        "gt_review": gt_review,
        "registry": registry,
        "plan": plan,
    }


def _sample_meta() -> dict:
    return {
        "gt_review": {
            "gt_origin": "external-human-verified",
            "publisher": "Example Archive",
            "url_field": "reference_url",
            "host": "example.org",
        },
        "register": {
            "region": "mena",
            "era": "1750_1900",
            "period_detail": "1880s",
            "medium": "handwriting",
            "script": "Arabic",
            "languages": "Arabic",
            "kind": "Handwritten register",
            "countries": ["EG"],
            "lat": 30.0444,
            "lon": 31.2357,
            "place": "Cairo, Egypt",
            "precision": "regional_anchor",
            "basis": "Open-license archival edition from Cairo.",
            "coverage_assignment": {"tier": "2", "language_id": "ar", "language_name": "Arabic"},
        },
    }


class FreezeStratumTests(unittest.TestCase):
    def test_dry_run_validates_without_mutating_files_or_mirrors(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage, _ = _make_stage(root)
            idx = _make_local_index(root, ["0" * 64])
            fix = _make_repo_fixtures(root)
            local_kept = root / "local-kept"
            archive_kept = root / "archive-kept"

            res = fs.freeze_stratum(
                stage,
                _sample_meta(),
                local_index_root=idx,
                archive_root=root / "offline",
                expected_shards=1,
                skip_heldout_perceptual=True,
                local_kept_root=local_kept,
                archive_kept_root=archive_kept,
                manifest_path=fix["manifest"],
                base_manifest_path=fix["base_manifest"],
                gt_review_path=fix["gt_review"],
                registry_path=fix["registry"],
                coverage_plan_path=fix["plan"],
                skip_index_meta=True,
                skip_validation=True,
                dry_run=True,
            )
            self.assertEqual(res["status"], "dry_run")
            self.assertEqual(res["pages"], 20)
            self.assertTrue(res["audit_fast_index_used"])
            self.assertFalse((local_kept / "N199").exists())
            self.assertEqual(fix["manifest"].read_text(encoding="utf-8"), "")

    def test_full_freeze_mirrors_both_roots_and_updates_manifest_gt_review_and_registry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage, rows = _make_stage(root)
            idx = _make_local_index(root, ["0" * 64])
            fix = _make_repo_fixtures(root)
            local_kept = root / "local-kept"
            archive_kept = root / "archive-kept"
            audit_out = root / "audit.json"

            res = fs.freeze_stratum(
                stage,
                _sample_meta(),
                audit_out=audit_out,
                local_index_root=idx,
                archive_root=root / "offline",
                expected_shards=1,
                skip_heldout_perceptual=True,
                local_kept_root=local_kept,
                archive_kept_root=archive_kept,
                manifest_path=fix["manifest"],
                base_manifest_path=fix["base_manifest"],
                gt_review_path=fix["gt_review"],
                registry_path=fix["registry"],
                coverage_plan_path=fix["plan"],
                skip_index_meta=True,
                skip_validation=True,
            )
            self.assertEqual(res["status"], "ok")
            self.assertEqual(res["local_mirror"]["files_verified"], 41)
            self.assertEqual(res["archive_mirror"]["files_verified"], 41)
            self.assertTrue(audit_out.is_file())
            self.assertTrue((local_kept / "N199" / "source-pairs.jsonl").is_file())
            self.assertTrue((archive_kept / "N199" / "pages" / "src__p001.jpg").is_file())

            manifest_lines = [json.loads(l) for l in fix["manifest"].read_text(encoding="utf-8").splitlines() if l.strip()]
            self.assertEqual(len(manifest_lines), 20)
            review_doc = json.loads(fix["gt_review"].read_text(encoding="utf-8"))
            self.assertEqual(review_doc["strata"]["N199"]["sha256"], gt.draw_digest(rows))
            reg_doc = json.loads(fix["registry"].read_text(encoding="utf-8"))
            self.assertIn("N199", reg_doc["strata"])
            plan_doc = json.loads(fix["plan"].read_text(encoding="utf-8"))
            self.assertIn("N199", plan_doc["stratum_assignments"])

    def test_aborts_on_unacknowledged_churro_overlap(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage, rows = _make_stage(root)
            # Inject exact image SHA collision into CHURRO index
            idx = _make_local_index(root, [rows[0]["image_sha256"]])
            fix = _make_repo_fixtures(root)
            with self.assertRaisesRegex(ValueError, "CHURRO-DS overlap detected.*original upstream deposit.*exclude every"):
                fs.freeze_stratum(
                    stage,
                    _sample_meta(),
                    local_index_root=idx,
                    archive_root=root / "offline",
                    expected_shards=1,
                    skip_heldout_perceptual=True,
                    local_kept_root=root / "local-kept",
                    archive_kept_root=root / "archive-kept",
                    manifest_path=fix["manifest"],
                    base_manifest_path=fix["base_manifest"],
                    gt_review_path=fix["gt_review"],
                    registry_path=fix["registry"],
                    coverage_plan_path=fix["plan"],
                    skip_index_meta=True,
                    skip_validation=True,
                )

    def test_rolls_back_all_files_and_mirrors_when_validation_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage, _ = _make_stage(root)
            idx = _make_local_index(root, ["0" * 64])
            fix = _make_repo_fixtures(root)
            before = {k: p.read_bytes() for k, p in fix.items()}
            local_kept = root / "local-kept"
            archive_kept = root / "archive-kept"

            with mock.patch.object(fs, "_run_validation_suite", side_effect=RuntimeError("simulated validation failure")):
                with self.assertRaisesRegex(RuntimeError, "simulated validation failure"):
                    fs.freeze_stratum(
                        stage,
                        _sample_meta(),
                        local_index_root=idx,
                        archive_root=root / "offline",
                        expected_shards=1,
                        skip_heldout_perceptual=True,
                        local_kept_root=local_kept,
                        archive_kept_root=archive_kept,
                        manifest_path=fix["manifest"],
                        base_manifest_path=fix["base_manifest"],
                        gt_review_path=fix["gt_review"],
                        registry_path=fix["registry"],
                        coverage_plan_path=fix["plan"],
                        skip_index_meta=True,
                        skip_validation=False,
                    )

            for k, p in fix.items():
                self.assertEqual(p.read_bytes(), before[k], f"{k} was not rolled back")
            self.assertFalse((local_kept / "N199").exists())
            self.assertFalse((archive_kept / "N199").exists())

    def test_rejects_embedded_truth_builder_before_mutating(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage, _ = _make_stage(root)
            idx = _make_local_index(root, ["0" * 64])
            fix = _make_repo_fixtures(root)
            local_kept = root / "local-kept"
            archive_kept = root / "archive-kept"
            bad_builder = root / "bad_n999.py"
            bad_builder.write_text(
                'DOCS = [{"page_id": "p1", "text": "Embedded historical page text literal exceeding forty characters."}]\n',
                encoding="utf-8",
            )
            meta = _sample_meta()
            meta["gt_review"]["script"] = "bad_n999.py"

            with mock.patch.object(fs, "HERE", root):
                with self.assertRaisesRegex(ValueError, "embedded ground-truth literal"):
                    fs.freeze_stratum(
                        stage,
                        meta,
                        local_index_root=idx,
                        archive_root=root / "offline",
                        expected_shards=1,
                        skip_heldout_perceptual=True,
                        local_kept_root=local_kept,
                        archive_kept_root=archive_kept,
                        manifest_path=fix["manifest"],
                        base_manifest_path=fix["base_manifest"],
                        gt_review_path=fix["gt_review"],
                        registry_path=fix["registry"],
                        coverage_plan_path=fix["plan"],
                        skip_index_meta=True,
                        skip_validation=True,
                    )
            self.assertFalse((local_kept / "N199").exists())
            self.assertEqual(fix["manifest"].read_text(encoding="utf-8"), "")

    def test_rejects_existing_archive_kept_dir_without_mutating_either_mirror(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage, _ = _make_stage(root)
            idx = _make_local_index(root, ["0" * 64])
            fix = _make_repo_fixtures(root)
            local_kept = root / "local-kept"
            archive_kept = root / "archive-kept"
            sentinel = archive_kept / "N199" / "keep.txt"
            sentinel.parent.mkdir(parents=True)
            sentinel.write_text("existing stratum data", encoding="utf-8")

            with self.assertRaisesRegex(FileExistsError, "Archive Test kept root"):
                fs.freeze_stratum(
                    stage,
                    _sample_meta(),
                    local_index_root=idx,
                    archive_root=root / "offline",
                    expected_shards=1,
                    skip_heldout_perceptual=True,
                    local_kept_root=local_kept,
                    archive_kept_root=archive_kept,
                    manifest_path=fix["manifest"],
                    base_manifest_path=fix["base_manifest"],
                    gt_review_path=fix["gt_review"],
                    registry_path=fix["registry"],
                    coverage_plan_path=fix["plan"],
                    skip_index_meta=True,
                    skip_validation=True,
                )
            self.assertFalse((local_kept / "N199").exists())
            self.assertTrue(sentinel.exists())
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "existing stratum data")
            self.assertEqual(fix["manifest"].read_text(encoding="utf-8"), "")

    def test_rejects_already_registered_stratum_before_mirroring(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage, _ = _make_stage(root)
            idx = _make_local_index(root, ["0" * 64])
            fix = _make_repo_fixtures(root)
            local_kept = root / "local-kept"
            archive_kept = root / "archive-kept"
            review_doc = json.loads(fix["gt_review"].read_text(encoding="utf-8"))
            review_doc["strata"]["N199"] = {"sha256": "deadbeef"}
            fix["gt_review"].write_text(json.dumps(review_doc), encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "already exists in gt_review.json"):
                fs.freeze_stratum(
                    stage,
                    _sample_meta(),
                    local_index_root=idx,
                    archive_root=root / "offline",
                    expected_shards=1,
                    skip_heldout_perceptual=True,
                    local_kept_root=local_kept,
                    archive_kept_root=archive_kept,
                    manifest_path=fix["manifest"],
                    base_manifest_path=fix["base_manifest"],
                    gt_review_path=fix["gt_review"],
                    registry_path=fix["registry"],
                    coverage_plan_path=fix["plan"],
                    skip_index_meta=True,
                    skip_validation=True,
                )
            self.assertFalse((local_kept / "N199").exists())
            self.assertFalse((archive_kept / "N199").exists())


if __name__ == "__main__":
    unittest.main()
