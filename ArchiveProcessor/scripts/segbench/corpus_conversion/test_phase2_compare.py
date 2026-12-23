"""Unit tests for the two-reading comparison and the frontier queue ranking."""

import json
from pathlib import Path
import sqlite3
import sys
import tarfile
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase2_compare as C


def page(sha, src, uuid):
    return {"packedSHA256": sha, "sourceSHA256": src, "page": 0, "documents": [{"documentUUID": uuid}]}


def _tar_dir(src: Path, dest: Path) -> None:
    with tarfile.open(dest, "w") as tf:
        tf.add(src, arcname=src.name)


class CompareTest(unittest.TestCase):
    def test_ranking(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            kit, p, c = tmp / "kit", tmp / "p", tmp / "c"
            for d in (kit, p / "_meta", c / "_meta"):
                d.mkdir(parents=True)
            rows = [page("a", "sa", "ua"), page("b", "sb", "ub"), page("h", "sh", "uh"), page("t", "st", "ut"),
                    page("f", "sf", "uf"), page("m", "sm", "um"), {**page("a", "sa2", "ua2")}]
            (kit / "pages-000.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))

            def put(out, sha, text, kind):
                (out / f"{sha}.jpg.txt").write_text(text)
                (out / "_meta" / f"{sha}.jpg.json").write_text(json.dumps({"kind": kind}))

            put(p, "a", "identical text here", "printed"); put(c, "a", "identical text here", "printed")
            put(p, "b", "the quick brown fox", "printed"); put(c, "b", "completely other words", "printed")
            put(p, "h", "abcdefghij", "handwritten"); put(c, "h", "abcdefghXX", "handwritten")
            put(p, "t", "abcdefghij", "typed"); put(c, "t", "abcdefghXX", "typed")
            put(p, "m", "only primary", "printed")
            (p / "escalate-0.jsonl").write_text(json.dumps({"image": "f.jpg", "reason": "loop"}) + "\n")
            summary = C.compare(kit, p, c, tmp, threshold=0.85)
            queue = [json.loads(l) for l in (tmp / "frontier-queue.jsonl").read_text().splitlines()]
            self.assertEqual([r["packedSHA256"] for r in queue], ["f", "m", "b", "h", "t", "a"])
            self.assertEqual(queue[0]["reason"], "loop")
            self.assertEqual(queue[-1]["similarity"], 1.0)
            self.assertFalse(queue[-1]["belowThreshold"])
            self.assertEqual(len(queue[-1]["sources"]), 2)  # two source pages render identically
            self.assertEqual(summary["pages"], 6)
            self.assertEqual(summary["belowThreshold"], 5)  # f, m, b, and h/t at 0.8

            # Tar inputs + SQLite DB produce identical frontier queue and store texts
            p_tar, c_tar = tmp / "p.tar", tmp / "c.tar"
            _tar_dir(p, p_tar)
            _tar_dir(c, c_tar)
            tar_out = tmp / "tar-out"
            db_path = tar_out / "ocr.sqlite"
            tar_summary = C.compare(kit, p_tar, c_tar, tar_out, threshold=0.85, db_path=db_path)
            self.assertEqual(tar_summary, summary)
            self.assertEqual((tar_out / "frontier-queue.jsonl").read_text(), (tmp / "frontier-queue.jsonl").read_text())
            conn = sqlite3.connect(db_path)
            try:
                count = conn.execute("SELECT COUNT(*) FROM pages").fetchone()[0]
                self.assertEqual(count, 6)
                row_a = conn.execute(
                    "SELECT primary_text, checker_text, similarity, rank FROM pages WHERE packed_sha256='a'"
                ).fetchone()
                self.assertEqual(row_a, ("identical text here", "identical text here", 1.0, 6))
                row_f = conn.execute(
                    "SELECT primary_text, primary_reason, tier, rank FROM pages WHERE packed_sha256='f'"
                ).fetchone()
                self.assertEqual(row_f, (None, "loop", 0, 1))
            finally:
                conn.close()


if __name__ == "__main__":
    unittest.main()
