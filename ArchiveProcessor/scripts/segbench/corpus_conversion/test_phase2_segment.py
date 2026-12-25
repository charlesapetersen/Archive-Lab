"""Unit tests for Stage 3b document segmentation (phase2_segment.py), with a stand-in for the model."""

import hashlib
import io
import json
from pathlib import Path
import re
import sqlite3
import sys
import tarfile
import tempfile
import unittest
from unittest import mock

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase2_metadata as PM
import phase2_segment as PS


def jpeg(seed: int) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (40 + seed, 60), (90, 90, 90)).save(out, "JPEG")
    return out.getvalue()


def letter(n: int) -> str:
    return " ".join(f"word{n}x{k}" for k in range(20))


class Fixture:
    """A split run of ten files (the fourth has two pages), and a folder held twice."""

    def __init__(self, tmp: Path):
        self.state, self.stage2, self.kit, self.out = (tmp / d for d in ("s1", "s2", "kit", "s3"))
        for d in (self.state, self.stage2, self.kit, tmp / "scratch"):
            d.mkdir()
        self.scratch = tmp / "scratch"
        self.entries, self.rows, self.texts, self.blobs = [], [], {}, []
        for n in range(1, 11):
            self.add(f"Run/{n}.pdf", f"r{n}", letter(n), pages=2 if n == 4 else 1,
                     logicalRun={"id": "run-1", "decision": "split"})
        for n in range(1, 6):
            self.add(f"New Conversions To Review/A/IMG_{n}.pdf", f"a{n}", letter(100 + n), newMaterial=True)
        for n in range(1, 5):
            text = "" if n == 2 else letter(100 + n) + " smudge"
            self.add(f"New Conversions To Review/Cold/IMG_{n}.pdf", f"c{n}", text, newMaterial=True)
        self.texts[self.sha["a2"]] = ""
        (self.state / "phase2-manifest.json").write_text(json.dumps({"entries": self.entries[::-1]}))
        (self.kit / "pages-000.jsonl").write_text("".join(json.dumps(r) + "\n" for r in self.rows))
        with tarfile.open(self.kit / "pages-000.tar", "w", format=tarfile.USTAR_FORMAT) as tar:
            for sha, blob in self.blobs:
                info = tarfile.TarInfo(f"{sha}.jpg")
                info.size = len(blob)
                tar.addfile(info, io.BytesIO(blob))
        with sqlite3.connect(self.stage2 / "ocr.sqlite") as conn:
            conn.execute("CREATE TABLE pages (packed_sha256 TEXT PRIMARY KEY, primary_text TEXT, checker_text TEXT)")
            conn.executemany("INSERT INTO pages VALUES (?, NULL, ?)", self.texts.items())

    sha: dict

    def add(self, path, uuid, text, pages=1, **extra):
        self.sha = getattr(self, "sha", {})
        self.entries.append({"action": "convert-image", "documentUUID": uuid, "derivedRelativePath": path,
                             "itemType": "item", "tags": [], "colour": None, **extra})
        for page in range(pages):
            blob = jpeg(len(self.blobs) + 1)
            sha = hashlib.sha256(blob).hexdigest()
            self.sha[uuid] = sha
            self.blobs.append((sha, blob))
            self.texts[sha] = text
            self.rows.append({"packedSHA256": sha, "page": page, "shard": "pages-000.tar", "bytes": len(blob),
                              "documents": [{"documentUUID": uuid}]})

    def session(self):
        return PS.Session(self.state, self.stage2, self.kit, self.out)


def reply(prompt, starts=(), folder=()):
    """A window answer: a new document where a page's text holds one of `starts`."""
    texts = dict(re.findall(r"--- page (\d+) ---\n(.*)", prompt))
    nums = sorted(map(int, texts))
    has = lambda n, marks: any(re.search(rf"\bword{m}x0\b", texts[str(n)]) for m in marks)
    return json.dumps({
        "pages": [{"page": n, "kind": "folder" if has(n, folder) else "document"} for n in nums],
        "boundaries": [{"between": [n, n + 1], "decision": "new" if has(n + 1, starts) else "continue",
                        "confidence": 0.9, "cue": "x"} for n in nums[:-1]],
    })


class Phase2SegmentTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.fx = Fixture(Path(temp.name))
        self.calls = []

    def model(self, prompt, directory, files, model, *, cleaner=None):
        self.calls.append(model)
        assert all(f.is_file() for f in files)
        return reply(prompt, starts=(3, 8, 104), folder=(6,))

    def splits(self):
        with sqlite3.connect(self.fx.out / "segmentation.sqlite") as conn:
            return {k: (json.loads(g), json.loads(d)) for k, g, d in
                    conn.execute("SELECT target_key, groups_json, detail_json FROM splits WHERE status='ok'")}

    def test_split_run_groups_labels_and_long_files(self):
        res = PS.run(self.fx.session(), self.fx.scratch, call=self.model)
        self.assertEqual((res["targetsDone"], res["stopped"]), (3, None))
        groups, detail = self.splits()["run-1"]
        # 1-2 | 3 starts new | 4 has two pages of its own | 5 | 6 is a folder photo | 7 | 8 starts new
        self.assertEqual(groups, [["r1", "r2"], ["r3"], ["r4"], ["r5"], ["r6"], ["r7"], ["r8", "r9", "r10"]])
        self.assertEqual(detail["labels"], {"r6": "folder"})

    def test_a_copied_folder_takes_its_originals_answers_without_calls(self):
        session = self.fx.session()
        copy = next(t for t in session.targets if t.key.endswith("Cold")).units[0]
        self.assertEqual(sorted(copy.twins), [0, 1, 2, 3])     # the page with no text sits between two matches
        self.assertEqual(PS.needed_windows(copy), [])
        PS.run(session, self.fx.scratch, call=self.model)
        splits = self.splits()
        self.assertEqual(splits["New Conversions To Review/A"][0], [["a1", "a2", "a3"], ["a4", "a5"]])
        self.assertEqual(splits["New Conversions To Review/Cold"][0], [["c1", "c2", "c3"], ["c4"]])
        self.assertTrue(all(g["borrowed"] for g in splits["New Conversions To Review/Cold"][1]["gaps"]))

    def test_same_name_with_other_text_is_not_a_copy(self):
        self.assertFalse(PS.same_text(PS.words(letter(1)), PS.words(letter(2))))
        self.assertFalse(PS.same_text(PS.words("short"), PS.words("short")))

    def test_a_few_matching_names_in_another_folder_are_not_a_copy(self):
        form = {f"{f}{n}": letter(n if n < 3 else ord(f) * n) for f in "xy" for n in range(1, 8)}
        strips = [PS.Strip(f, [PS.Page(f"{f}{n}", f"{f}{n}", f"IMG_{n}") for n in range(1, 8)]) for f in "xy"]
        targets = [PS.Target(PS.NEW_FOLDER, s.key, [s]) for s in strips]
        self.assertEqual(PS.link_twins(targets, form.__getitem__), 0)      # two of seven agree

    def test_changed_text_drops_the_old_groups(self):
        PS.run(self.fx.session(), self.fx.scratch, call=self.model)
        with sqlite3.connect(self.fx.stage2 / "ocr.sqlite") as conn:
            conn.execute("UPDATE pages SET checker_text='corrected' WHERE packed_sha256=?", (self.fx.sha["r9"],))
        PS.run(self.fx.session(), self.fx.scratch, call=self.model, limit=0)
        self.assertEqual(len(self.splits()), 2)

    def test_a_file_with_no_page_in_the_kit_stops_the_run(self):
        with self.assertRaises(ValueError):
            PS.load_targets({"entries": self.fx.entries}, {})

    def test_a_window_that_failed_moves_to_the_next_model(self):
        models = ("gemini-a", "gemini-b", "claude")
        self.assertEqual([PS.next_model(models, k, {}) for k in range(3)], list(models))
        far = {"gemini": 9e12}
        self.assertEqual(PS.next_model(models, 1, far), "claude")
        self.assertIsNone(PS.next_model(models, 0, {**far, "other": 9e12}))

    def test_unanswered_windows_leave_the_target_out_and_a_rerun_resumes(self):
        first = PS.run(self.fx.session(), self.fx.scratch, call=self.model, limit=2)
        self.assertEqual(first["windows"], 2)
        self.assertNotIn("run-1", self.splits())
        asked = len(self.calls)
        PS.run(self.fx.session(), self.fx.scratch, call=self.model)
        total = len(self.calls)
        self.assertGreater(total, asked)
        PS.run(self.fx.session(), self.fx.scratch, call=self.model)
        self.assertEqual(len(self.calls), total)
        self.assertEqual(len(self.splits()), 3)

    def test_quota_moves_to_the_next_pool_and_stops_when_both_are_spent(self):
        def gemini_spent(prompt, directory, files, model, *, cleaner=None):
            if model.startswith("gemini"):
                self.calls.append(model)
                raise RuntimeError("RESOURCE_EXHAUSTED: quota exceeded")
            return self.model(prompt, directory, files, model)
        res = PS.run(self.fx.session(), self.fx.scratch, call=gemini_spent)
        self.assertEqual(res["targetsDone"], 3)
        self.assertLessEqual(sum(m.startswith("gemini") for m in self.calls), 2)
        self.assertIn("gemini", res["quotaResets"])

        spent = mock.Mock(side_effect=RuntimeError("RESOURCE_EXHAUSTED: quota exceeded"))
        self.fx.out = self.fx.out.with_name("s4")
        res = PS.run(self.fx.session(), self.fx.scratch, call=spent)
        self.assertEqual((res["stopped"], res["targetsDone"]), ("quota", 0))
        with sqlite3.connect(self.fx.out / "segmentation.sqlite") as conn:   # a refusal is not a failed attempt
            self.assertEqual(conn.execute("SELECT count(*) FROM windows").fetchone()[0], 0)

    def test_bad_replies_are_recorded_and_given_up_after_three(self):
        bad = mock.Mock(return_value="I could not tell")
        for _ in range(4):
            res = PS.run(self.fx.session(), self.fx.scratch, call=bad, kind=PS.SPLIT_RUN)
        with sqlite3.connect(self.fx.out / "segmentation.sqlite") as conn:
            self.assertEqual(conn.execute("SELECT DISTINCT status, attempts, raw_reply FROM windows").fetchall(),
                             [("parse-error", 3, "I could not tell")])
        self.assertEqual(len(res["givenUp"]), 4)

    def test_a_page_missing_from_its_place_in_the_shard_is_refused(self):
        reader = PS.Reader(self.fx.stage2, self.fx.kit)
        sha = self.fx.sha["r2"]
        self.assertEqual(hashlib.sha256(reader.image(sha)).hexdigest(), sha)
        shard, offset, size = reader.members[sha]
        reader.members[sha] = (shard, offset + 512, size)
        with self.assertRaises(ValueError):
            reader.image(sha)

    def test_a_row_naming_an_earlier_shard_takes_no_room(self):
        old, new = self.fx.rows[0], jpeg(500)
        sha = hashlib.sha256(new).hexdigest()
        rows = [old, {**old, "packedSHA256": sha, "shard": "pages-001.tar", "bytes": len(new)}]
        (self.fx.kit / "pages-001.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        with tarfile.open(self.fx.kit / "pages-001.tar", "w") as tar:
            info = tarfile.TarInfo(f"{sha}.jpg")
            info.size = len(new)
            tar.addfile(info, io.BytesIO(new))
        reader = PS.Reader(self.fx.stage2, self.fx.kit)
        self.assertEqual(reader.image(sha), new)
        self.assertTrue(reader.image(old["packedSHA256"]))

    def answered_elsewhere(self):
        """Every window's reply as a Sherlock result row, from a run on a second copy of the store."""
        s = PS.Session(self.fx.state, self.fx.stage2, self.fx.kit, self.fx.out.parent / "elsewhere")
        PS.run(s, self.fx.scratch, call=self.model)
        return [{"window_key": k, "model": "Qwen/Q", "status": "ok", "answer_json": "not read", "raw_reply": raw,
                 "error": None, "wall_seconds": 1.0}
                for k, raw in s.conn.execute("SELECT window_key, raw_reply FROM windows ORDER BY window_key")]

    def results(self, *files):
        folder = self.fx.out.parent / "results"
        folder.mkdir(exist_ok=True)
        for n, rows in enumerate(files):
            (folder / f"windows-shard-{n}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        return folder

    def test_import_gives_the_same_groups_as_a_run_and_twice_changes_nothing(self):
        rows = self.answered_elsewhere()
        folder = self.results(rows[::2], rows[1::2] + [{**rows[0], "window_key": "f" * 64}])
        res = PS.import_windows(self.fx.session(), folder)
        self.assertEqual((res["ok"], res["not-needed"], res["targetsDone"], res["windowsLeft"]), (len(rows), 1, 3, 0))
        self.assertEqual(self.splits()["run-1"][0],
                         [["r1", "r2"], ["r3"], ["r4"], ["r5"], ["r6"], ["r7"], ["r8", "r9", "r10"]])
        again = PS.import_windows(self.fx.session(), folder)
        self.assertEqual((again["already-answered"], again.get("ok", 0), again["targetsDone"]), (len(rows), 0, 3))

    def test_import_keeps_earlier_answers_and_leaves_a_bad_reply_to_be_asked_again(self):
        rows = self.answered_elsewhere()
        PS.run(self.fx.session(), self.fx.scratch, limit=1, call=self.model)
        session = self.fx.session()
        kept = next(iter(session.ok))
        bad = next(r for r in rows if r["window_key"] != kept)
        good = bad["raw_reply"]
        bad["raw_reply"] = good[:-20]
        res = PS.import_windows(session, self.results(rows))
        self.assertEqual((res["already-answered"], res["parse-error"], res["windowsLeft"]), (1, 1, 1))
        self.assertEqual(list(res["failed"]), [bad["window_key"]])
        self.assertLess(res["targetsDone"], 3)
        models = dict(session.conn.execute("SELECT window_key, model FROM windows"))
        self.assertEqual((models[kept], models[bad["window_key"]]), (PS.MODELS[0], "Qwen/Q"))
        for _ in range(PS.ATTEMPTS):      # reading the same bad reply again is not another attempt
            PS.import_windows(self.fx.session(), self.fx.out.parent / "results")
        self.calls.clear()
        self.assertEqual(PS.run(self.fx.session(), self.fx.scratch, call=self.model)["targetsDone"], 3)
        self.assertEqual(len(self.calls), 1)

    def test_import_skips_a_cut_off_line_and_refuses_an_empty_folder(self):
        with self.assertRaisesRegex(SystemExit, "no \\*.jsonl"):
            PS.import_windows(self.fx.session(), self.results())
        rows = self.answered_elsewhere()
        folder = self.results(rows)
        (folder / "a-first.jsonl").write_text('{"window_key": ["x"], "raw_reply": "y"}\n[1]\n'
                                              + json.dumps({"window_key": rows[0]["window_key"], "raw_reply": {}}) + "\n"
                                              + json.dumps({"window_key": rows[0]["window_key"], "prompt": "p"}) + "\n"
                                              + '{"window_key": "ab')
        res = PS.import_windows(self.fx.session(), folder)
        self.assertEqual((res["unreadable-line"], res["not-a-reply"], res["ok"], res["windowsLeft"]), (4, 1, len(rows), 0))
        self.assertNotIn("call-error", res)

    def test_import_leaves_out_replies_to_text_that_changed(self):
        rows = self.answered_elsewhere()
        with sqlite3.connect(self.fx.stage2 / "ocr.sqlite") as conn:
            conn.execute("UPDATE pages SET checker_text='changed' WHERE packed_sha256=?", (self.fx.sha["r1"],))
        res = PS.import_windows(self.fx.session(), self.results(rows))
        self.assertGreater(res["not-needed"], 0)
        self.assertNotIn("run-1", self.splits())

    def test_metadata_build_takes_the_documents(self):
        PS.run(self.fx.session(), self.fx.scratch, call=self.model)
        PM.build_segments(self.fx.state / "phase2-manifest.json", self.fx.kit, self.fx.out)
        with sqlite3.connect(self.fx.out / "metadata.sqlite") as conn:
            columns = [r[1] for r in conn.execute("PRAGMA table_info(segments)")]
            rows = [dict(zip(columns, r)) for r in conn.execute("SELECT * FROM segments")]
        text = json.dumps(rows)
        self.assertEqual(len(rows), 7 + 2 + 2)
        for uuid in self.fx.sha:
            self.assertIn(f'\\"{uuid}\\"', text)


if __name__ == "__main__":
    unittest.main()
