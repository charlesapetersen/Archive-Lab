"""Unit tests for the Phase 2 Sherlock kit builder."""

import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import unittest

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase2_kit as K
import phase2_rotation as R


class Phase2KitTest(unittest.TestCase):
    def _fixture(self, tmp: Path):
        backup = tmp / "backup"
        (backup / "Archival Photos").mkdir(parents=True)
        entries = []
        for n, colour in enumerate(("white", "black", "red")):
            path = backup / f"Archival Photos/{n}.png"
            Image.new("RGB", (60, 30), colour).save(path)
            entries.append({"action": "convert-image", "sourceTree": "Archival Photos",
                            "manifestPath": f"Archival Photos/{n}.png", "sha256": f"s{n}",
                            "bytes": path.stat().st_size, "pageCount": 1, "documentUUID": f"u{n}",
                            "derivedRelativePath": f"{n}.pdf", "sourceGroup": "ap-loose-image", "itemType": "item"})
        # A second entry reading the same source page shares its kit row.
        entries.append({**entries[0], "documentUUID": "u0b", "derivedRelativePath": "0b.pdf"})
        manifest = {"backupRoot": str(backup), "sourceRootByTree": {"Archival Photos": str(backup)},
                    "entries": entries}
        mfile = tmp / "m.json"
        mfile.write_text(json.dumps(manifest))
        state = tmp / "state"
        state.mkdir(mode=0o700)
        with sqlite3.connect(state / "rotation.sqlite") as db:
            db.execute(R.SCHEMA)
            db.executemany("INSERT INTO pages VALUES (?, ?, ?, ?, ?, 0)",
                           [("s0", 0, 90, 90, None), ("s1", 0, None, 0, None), ("s2", 0, 0, 0, None)])
        return mfile, state

    def test_build_refuses_unresolved_then_packs_resumably(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            mfile, state = self._fixture(tmp)
            kit = tmp / "kit"
            with self.assertRaises(SystemExit):
                K.build(mfile, state, kit, shard_bytes=1, workers=1, allow_unresolved=False)
            with sqlite3.connect(state / "rotation.sqlite") as db:
                db.execute(K.RESOLVED_SCHEMA)
                db.execute("INSERT INTO resolved VALUES ('s1', 0, 180, 'llmSingle:test', 0)")
            first = K.build(mfile, state, kit, shard_bytes=1, workers=1, allow_unresolved=False, limit=1)
            self.assertEqual(first["pages"], 1)
            partial = K.verify(kit, mfile)
            self.assertFalse(partial["ok"])
            self.assertEqual(partial["missingPages"], 2)
            with self.assertRaisesRegex(SystemExit, "expected 3"):
                K.assemble_pack(kit, tmp / "partial-pack", mfile)
            result = K.build(mfile, state, kit, shard_bytes=1, workers=1, allow_unresolved=False)
            self.assertEqual(result["pages"], 3)
            self.assertEqual(len(result["shards"]), 3)
            self.assertEqual(result["byRotationRoute"], {"vision+lcnet": 2, "llmSingle:test": 1})
            self.assertEqual(result["turned"], 2)
            self.assertTrue(K.verify(kit, mfile)["ok"])
            import hashlib
            for shard in result["shards"]:
                self.assertEqual(shard["sha256"], hashlib.sha256((kit / shard["tar"]).read_bytes()).hexdigest())
            rows = [json.loads(l) for p in sorted(kit.glob("pages-*.jsonl")) for l in p.read_text().splitlines()]
            r0 = next(r for r in rows if r["sourceSHA256"] == "s0")
            self.assertEqual(sorted(d["documentUUID"] for d in r0["documents"]), ["u0", "u0b"])
            with tarfile.open(kit / r0["shard"]) as tar:
                data = tar.extractfile(f"{r0['packedSHA256']}.jpg").read()
            image = Image.open(__import__("io").BytesIO(data))
            self.assertEqual(image.size, (30, 60))  # turned 90 degrees
            self.assertEqual(list(kit.glob("*.partial")), [])

            # The small Sherlock pack, and its submit script's dry run (the engine's only mode).
            pack = tmp / "w49-pack"
            made = K.assemble_pack(kit, pack, mfile)
            self.assertEqual(made["pages"], 3)
            self.assertTrue((pack / "code/institutional-compute/cluster_ocr.py").is_file())
            env = {**os.environ, "ARCHIVE_UNATTENDED": "1", "W49_SHARDS": "4"}
            refused = subprocess.run(["bash", pack / "support/corpus-phase2/submit.sh", pack], env=env,
                                     capture_output=True, text=True)
            self.assertNotEqual(refused.returncode, 0)
            dry = subprocess.run(["bash", pack / "support/corpus-phase2/submit.sh", pack, "--dry-run"], env=env,
                                 capture_output=True, text=True)
            self.assertEqual(dry.returncode, 0, dry.stderr)
            self.assertIn("pack ok: 3 shards", dry.stdout)
            self.assertIn("--array=0-3", dry.stderr)
            self.assertIn("qwen3.5-9b", dry.stderr)
            self.assertIn("afterany", dry.stderr)
            with self.assertRaises(SystemExit):
                K.assemble_pack(kit, pack, mfile)

            # A tar can still unpack correctly after damage to its padding. Its upload checksum must fail.
            tar_path = kit / result["shards"][0]["tar"]
            with tar_path.open("rb+") as wounded:
                wounded.seek(-1, os.SEEK_END)
                wounded.write(b"X")
            report = K.verify(kit, mfile)
            self.assertFalse(report["ok"])
            self.assertEqual(report["badShards"], 1)

            rows_path = tar_path.with_suffix(".jsonl")
            row = json.loads(rows_path.read_text())
            row["documents"][0]["documentUUID"] = "wrong-id"
            rows_path.write_text(json.dumps(row) + "\n")
            report = K.verify(kit, mfile)
            self.assertFalse(report["ok"])
            self.assertEqual(report["badRows"], 1)

    def test_sherlock_pilot_starts_with_no_output_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            code = root / "code/institutional-compute"
            code.mkdir(parents=True)
            shutil.copy2(K.SEGBENCH / "institutional-compute/models.sh", code / "models.sh")
            (code / "cluster_ocr.py").write_text(
                "from pathlib import Path\nimport sys\n"
                "out = Path(sys.argv[sys.argv.index('--out') + 1])\n"
                "(out / 'page.jpg.txt').write_text('transcribed')\n"
            )
            cache = root / "hf/hub/models--Qwen--Qwen3.6-35B-A3B-FP8/snapshots/fixture"
            cache.mkdir(parents=True)
            (cache / "config.json").write_text("{}")
            for name, command in {"curl": "exit 0", "fake-vllm": "exec /bin/sleep 2"}.items():
                tool = root / name
                tool.write_text(f"#!/bin/sh\n{command}\n")
                tool.chmod(0o700)
            config = root / "sh.env"
            config.write_text("")
            env = {**os.environ, "FS_ENV": str(config), "FS_VLLM": str(root / "fake-vllm"),
                   "FS_PY": sys.executable, "HF_HOME": str(root / "hf"), "SLURM_JOB_ID": "1",
                   "SLURM_ARRAY_TASK_ID": "0", "PATH": str(root) + os.pathsep + os.environ["PATH"]}
            job = K.SEGBENCH / "sherlock/corpus-phase2/job.sh"
            result = subprocess.run(["bash", job, root, "qwen3.6-35b-a3b", "1", "90", "200"],
                                    env=env, capture_output=True, text=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("shard 0/1: 0 -> 1 readings", result.stdout)

    def test_unexpected_source_error_keeps_good_rows_and_retries_failed_page(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            mfile, state = self._fixture(tmp)
            kit = tmp / "kit"
            with sqlite3.connect(state / "rotation.sqlite") as db:
                db.execute(K.RESOLVED_SCHEMA)
                db.execute("INSERT INTO resolved VALUES ('s1', 0, 180, 'llmSingle:test', 0)")
            source = tmp / "backup/Archival Photos/1.png"
            original = source.read_bytes()
            source.write_bytes(original + b"X")
            with self.assertRaisesRegex(SystemExit, "source changed since the inventory"):
                K.build(mfile, state, kit, shard_bytes=10**7, workers=1, allow_unresolved=False)
            completed = K.finished_shards(kit)
            self.assertEqual(len(completed), 1)
            self.assertEqual(json.loads(completed[0].with_suffix(".jsonl").read_text())["sourceSHA256"], "s0")
            source.write_bytes(original)
            result = K.build(mfile, state, kit, shard_bytes=10**7, workers=1, allow_unresolved=False)
            self.assertEqual(result["pages"], 3)
            self.assertTrue(K.verify(kit, mfile)["ok"])

    def test_build_records_render_error_but_refuses_detector_stall(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            backup = tmp / "backup"
            (backup / "Archival Photos").mkdir(parents=True)
            empty = backup / "Archival Photos/empty.jpg"
            empty.write_bytes(b"")
            good = backup / "Archival Photos/good.png"
            Image.new("RGB", (40, 20), "white").save(good)
            manifest = {
                "backupRoot": str(backup),
                "sourceRootByTree": {"Archival Photos": str(backup)},
                "entries": [
                    {"action": "convert-image", "sourceTree": "Archival Photos",
                     "manifestPath": "Archival Photos/empty.jpg", "sha256": "sempty",
                     "bytes": 0, "pageCount": 1, "documentUUID": "uempty",
                     "derivedRelativePath": "empty.pdf", "sourceGroup": "ap-loose-image", "itemType": "item"},
                    {"action": "convert-image", "sourceTree": "Archival Photos",
                     "manifestPath": "Archival Photos/good.png", "sha256": "sgood",
                     "bytes": good.stat().st_size, "pageCount": 1, "documentUUID": "ugood",
                     "derivedRelativePath": "good.pdf", "sourceGroup": "ap-loose-image", "itemType": "item"},
                ],
            }
            mfile = tmp / "m.json"
            mfile.write_text(json.dumps(manifest))
            state = tmp / "state"
            state.mkdir(mode=0o700)
            with sqlite3.connect(state / "rotation.sqlite") as db:
                db.execute(R.SCHEMA)
                db.executemany("INSERT INTO pages VALUES (?, ?, ?, ?, ?, 0)",
                               [("sempty", 0, None, None, "detector stalled or gave no answer"),
                                ("sgood", 0, 0, 0, None)])
            kit = tmp / "kit"
            # Transient detector stall must still block the build.
            with self.assertRaises(SystemExit):
                K.build(mfile, state, kit, shard_bytes=10_000_000, workers=1, allow_unresolved=False)

            # Permanent render error (e.g. genuinely 0-byte image) is recorded cleanly as an error row.
            with sqlite3.connect(state / "rotation.sqlite") as db:
                db.execute("UPDATE pages SET error = ? WHERE source_sha = 'sempty'",
                           ("render: UnidentifiedImageError: cannot identify image file",))
            result = K.build(mfile, state, kit, shard_bytes=10_000_000, workers=1, allow_unresolved=False)
            self.assertEqual(result["pages"], 2)
            self.assertEqual(result["members"], 1)
            self.assertEqual(result["errors"], 1)
            self.assertEqual(result["byRotationRoute"], {"vision+lcnet": 1, "rotation-render-error": 1})
            report = K.verify(kit, mfile)
            self.assertTrue(report["ok"])
            self.assertEqual(report["knownRenderErrors"], 1)

            # A transient I/O render error must block immediately even if rotation recorded it.
            kit2 = tmp / "kit2"
            with sqlite3.connect(state / "rotation.sqlite") as db:
                db.execute("UPDATE pages SET vision = NULL, lcnet = NULL, error = ? WHERE source_sha = 'sgood'",
                           ("render: OSError: transient EIO",))
            with self.assertRaises(SystemExit) as ctx:
                K.build(mfile, state, kit2, shard_bytes=10_000_000, workers=1, allow_unresolved=False)
            self.assertIn("no rotation decision", str(ctx.exception))
            self.assertEqual(K.finished_shards(kit2), [])

            # Even a permanent-class rotation render error must block if the page actually renders now.
            with sqlite3.connect(state / "rotation.sqlite") as db:
                db.execute("UPDATE pages SET error = ? WHERE source_sha = 'sgood'",
                           ("render: UnidentifiedImageError: stale error",))
            with self.assertRaises(SystemExit) as ctx:
                K.build(mfile, state, kit2, shard_bytes=10_000_000, workers=1, allow_unresolved=False)
            self.assertIn("--retry-errors", str(ctx.exception))
            completed = K.finished_shards(kit2)
            self.assertEqual(len(completed), 1)
            self.assertEqual(json.loads(completed[0].with_suffix(".jsonl").read_text())["sourceSHA256"], "sempty")


if __name__ == "__main__":
    unittest.main()
