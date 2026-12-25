"""Unit tests for Stage 3 resumable frontier metadata (phase2_metadata.py)."""

from contextlib import closing, redirect_stdout
import io
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import sys
import tempfile
import threading
import types
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase2_metadata as PM
import phase2_metadata_colab as PC


def _make_ocr_db(path: Path, rows: dict[str, tuple[str | None, str | None]]) -> None:
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE pages (packed_sha256 TEXT PRIMARY KEY, primary_text TEXT, checker_text TEXT)"
    )
    for sha, (p, c) in rows.items():
        conn.execute("INSERT INTO pages VALUES (?, ?, ?)", (sha, p, c))
    conn.commit()
    conn.close()


class Phase2MetadataTest(unittest.TestCase):
    def test_build_and_run_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            stage1, stage2, stage3, kit = tmp / "stage1", tmp / "stage2", tmp / "stage3", tmp / "kit"
            for d in (stage1, stage2, stage3 / "transcripts", kit):
                d.mkdir(parents=True)

            manifest = {
                "sourceRootByTree": {"Archival Photos": str(tmp / "src")},
                "entries": [
                    {
                        "action": "convert-pdf",
                        "documentUUID": "u-box",
                        "derivedRelativePath": "FolderA/0001.pdf",
                        "itemType": "box",
                        "tags": ["Box"],
                        "colour": "red",
                    },
                    {
                        "action": "convert-pdf",
                        "documentUUID": "u-p1",
                        "derivedRelativePath": "FolderA/0002.pdf",
                        "itemType": "item",
                        "tags": ["Silicon Valley chapters"],
                        "colour": None,
                    },
                    {
                        "action": "convert-pdf",
                        "documentUUID": "u-p2",
                        "derivedRelativePath": "FolderA/0003.pdf",
                        "itemType": "item",
                        "tags": ["Silicon Valley chapters"],
                        "colour": None,
                    },
                    {
                        "action": "convert-pdf",
                        "documentUUID": "u-dated",
                        "derivedRelativePath": "FolderA/0004.pdf",
                        "itemType": "item",
                        "tags": ["1974", "05 May", "Day 12", "Stanford"],
                        "colour": None,
                    },
                    {
                        "action": "copy-and-transcribe-audio",
                        "documentUUID": "u-audio",
                        "derivedRelativePath": "Oral Histories/Interview.mp3",
                        "itemType": "audio",
                        "tags": [],
                        "colour": None,
                    },
                ],
            }
            (stage1 / "phase2-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            (stage3 / "transcripts" / "u-audio.whisper-large-v3.txt").write_text(
                "Recorded April 20, 2017. Interview with Alexander Astin about higher education.",
                encoding="utf-8",
            )
            kit_rows = [
                {"packedSHA256": "sha-box", "page": 0, "documents": [{"documentUUID": "u-box"}]},
                {"packedSHA256": "sha-p1", "page": 0, "documents": [{"documentUUID": "u-p1"}]},
                {"packedSHA256": "sha-p2", "page": 0, "documents": [{"documentUUID": "u-p2"}]},
                {"packedSHA256": "sha-dated", "page": 0, "documents": [{"documentUUID": "u-dated"}]},
            ]
            (kit / "pages-000.jsonl").write_text("".join(json.dumps(r) + "\n" for r in kit_rows), encoding="utf-8")
            _make_ocr_db(stage2 / "ocr.sqlite", {
                "sha-box": ("Box 14, Bertram Gold Papers", None),
                "sha-p1": ("May 10, 1974\nDear Bertram, Thank you for your note.", None),
                "sha-p2": ("Sincerely, John Doe, New York, NY", None),
                "sha-dated": (None, "May 12, 1974\nShort memo on Stanford admissions."),
            })

            info = PM.build_segments(stage1 / "phase2-manifest.json", kit, stage3)
            # 1 audio + 1 box label + 1 short run (u-p1+u-p2) + 1 short run (u-dated) = 4 segments
            self.assertEqual(info["segments"], 4)
            self.assertEqual(info["byScope"]["audio"], 1)
            self.assertEqual(info["byScope"]["main-label"], 1)
            self.assertEqual(info["byScope"]["main-short"], 2)
            self.assertEqual(info["vocabularySize"], 2)

            calls = []

            def fake_runner(prompt: str, model: str, _dir: Path):
                calls.append((model, prompt))
                if "Box 14, Bertram Gold Papers" in prompt:
                    return json.dumps({
                        "kind": "other",
                        "container_label": {"value": "Box 14, Bertram Gold Papers", "quote": "Box 14, Bertram Gold Papers"},
                        "date": {"year": None, "month": None, "day": None, "lo": None, "hi": None,
                                 "date_uncertain": True, "source": "self", "quote": ""},
                        "enclosure": {"announces": False, "sent_with_previous": False, "confidence": 0.0},
                    }), None
                if "May 10, 1974" in prompt:
                    return json.dumps({
                        "kind": "letter",
                        "sender": [{"name": "John Doe", "quote": "John Doe"}],
                        "recipient": [{"name": "Bertram", "quote": "Dear Bertram"}],
                        "date": {"year": 1974, "month": 5, "day": 10, "lo": 1974, "hi": 1974,
                                 "date_uncertain": False, "source": "self", "quote": "May 10, 1974"},
                        "enclosure": {"announces": False, "sent_with_previous": False, "confidence": 0.0},
                    }), None
                if "Alexander Astin" in prompt:
                    return json.dumps({
                        "kind": "other",
                        "title": {"value": "Interview with Alexander Astin", "quote": "Interview with Alexander Astin"},
                        "date": {"year": 2017, "month": 4, "day": 20, "lo": 2017, "hi": 2017,
                                 "date_uncertain": False, "source": "self", "quote": "April 20, 2017"},
                        "enclosure": {"announces": False, "sent_with_previous": False, "confidence": 0.0},
                    }), None
                return json.dumps({
                    "kind": "memo",
                    "date": {"year": 1974, "month": 5, "day": 12, "lo": 1974, "hi": 1974,
                             "date_uncertain": False, "source": "self", "quote": "May 12, 1974"},
                    "enclosure": {"announces": False, "sent_with_previous": False, "confidence": 0.0},
                }), None

            res1 = PM.run_metadata(stage3, stage2, concurrency=2, runner=fake_runner)
            self.assertEqual(res1["processed"], 4)
            self.assertEqual(res1["counts"]["ok"], 4)

            # Second run is a no-op (resumable)
            res2 = PM.run_metadata(stage3, stage2, concurrency=2, runner=fake_runner)
            self.assertEqual(res2["processed"], 0)
            self.assertEqual(len(calls), 4)

            summary = PM.summarize(stage3)
            self.assertEqual(summary["byStatus"]["ok"], 4)

    def test_quota_fast_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            stage1, stage2, stage3, kit = tmp / "stage1", tmp / "stage2", tmp / "stage3", tmp / "kit"
            for d in (stage1, stage2, stage3 / "transcripts", kit):
                d.mkdir(parents=True)

            manifest = {
                "sourceRootByTree": {"Archival Photos": str(tmp / "src")},
                "entries": [
                    {
                        "action": "convert-pdf",
                        "documentUUID": "u-1",
                        "derivedRelativePath": "FolderA/0001.pdf",
                        "itemType": "box",
                        "tags": ["Box"],
                        "colour": "red",
                    },
                    {
                        "action": "convert-pdf",
                        "documentUUID": "u-2",
                        "derivedRelativePath": "FolderA/0002.pdf",
                        "itemType": "item",
                        "tags": ["Stanford"],
                        "colour": None,
                    },
                ],
            }
            (stage1 / "phase2-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            kit_rows = [
                {"packedSHA256": "sha-1", "page": 0, "documents": [{"documentUUID": "u-1"}]},
                {"packedSHA256": "sha-2", "page": 0, "documents": [{"documentUUID": "u-2"}]},
            ]
            (kit / "pages-000.jsonl").write_text("".join(json.dumps(r) + "\n" for r in kit_rows), encoding="utf-8")
            _make_ocr_db(stage2 / "ocr.sqlite", {
                "sha-1": ("Box 7, Stanford Papers", None),
                "sha-2": ("June 3, 1981\nDear Alice, Hello.", None),
            })

            PM.build_segments(stage1 / "phase2-manifest.json", kit, stage3)

            def quota_runner(_prompt: str, _model: str, _dir: Path):
                return None, "RESOURCE_EXHAUSTED (code 429): Individual quota reached. Resets in 2h15m10s."

            res = PM.run_metadata(stage3, stage2, concurrency=1, runner=quota_runner)
            self.assertTrue(res.get("quotaExhausted"))
            self.assertEqual(res.get("quotaResetSeconds"), 2 * 3600 + 15 * 60 + 10)


class FakeAI:
    """google.colab.ai as measured on 2026-12-03: an OpenAI client, a proxy host and a cached token."""

    def __init__(self, answer, models=("google/gemini-3.8-flash", "google/gemini-3.5-flash-lite")):
        self.answer, self.models, self.tokens, self.prompts = answer, models, 0, []
        self.lock = threading.Lock()

    def list_models(self):
        return list(self.models)

    def _get_model_proxy_host(self):
        return "https://proxy.invalid"

    def _get_model_proxy_token(self):
        assert threading.current_thread() is threading.main_thread(), "Colab gives its token to the main thread only"
        if "MODEL_PROXY_API_KEY" not in os.environ:
            self.tokens += 1
            os.environ["MODEL_PROXY_API_KEY"] = f"token-{self.tokens}"
        return os.environ["MODEL_PROXY_API_KEY"]

    def _OpenAI(self, *, base_url, api_key, timeout, max_retries):
        assert base_url == "https://proxy.invalid/models/openapi"

        def create(*, model, messages):
            prompt = messages[0]["content"]
            with self.lock:
                self.prompts.append(prompt)
                number = len(self.prompts)
            text = self.answer(prompt, number, api_key)
            message = types.SimpleNamespace(content=text)
            return types.SimpleNamespace(choices=[types.SimpleNamespace(message=message, finish_reason="stop")],
                                         model=model, usage=None)

        return types.SimpleNamespace(chat=types.SimpleNamespace(completions=types.SimpleNamespace(create=create)))


class Refused(Exception):
    def __init__(self, code, words):
        super().__init__(words)
        self.status_code = code


def reply_for(prompt, *_):
    """A letter dated as its own page says, so a swapped or shifted request shows up as a lost date."""
    own = re.search(r"June (\d+), 1981\nDear Alice, number (\d+)\.", prompt)
    day = int(own.group(1))
    return json.dumps({
        "kind": "letter",
        "recipient": [{"name": "Alice", "quote": "Dear Alice"}],
        "date": {"year": 1981, "month": 6, "day": day, "lo": 1981, "hi": 1981,
                 "date_uncertain": False, "source": "self", "quote": f"June {day}, 1981"},
        "enclosure": {"announces": False, "sent_with_previous": False, "confidence": 0.0},
    })


class ColabPackTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.stage2, self.stage3 = self.tmp / "stage2", self.tmp / "stage3"
        self.stage2.mkdir()
        (self.stage3 / "transcripts").mkdir(parents=True)
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("MODEL_PROXY_API_KEY", None)
        self.count = 20
        # Each letter sits in its own folder: reply_for reads the first date it meets, which must be its own.
        _make_ocr_db(self.stage2 / "ocr.sqlite", {
            f"sha-{n}": (f"June {n + 1}, 1981\nDear Alice, number {n}.", None) for n in range(self.count)})
        self.queue(range(self.count))
        (self.stage3 / "tag-vocabulary.json").write_text(json.dumps({"tags": ["Stanford"]}))
        self.pack = self.tmp / "pack-one"

    def queue(self, numbers, neighbours=False):
        with closing(sqlite3.connect(self.stage3 / "metadata.sqlite")) as conn:
            conn.executescript(PM.SCHEMA)
            conn.execute("DELETE FROM segments")
            columns = [r[1] for r in conn.execute("PRAGMA table_info(segments)")]
            for order, n in enumerate(numbers):
                row = {"segment_id": f"s-{n}", "scope": "main-short", "bucket_priority": 2 + n % 2,
                       "folder": "One" if neighbours else f"F{n}", "folder_order": order, "item_type": None,
                       "subject_tagging": 0, "page_keys_json": json.dumps([f"sha-{n}"]), "day_first": 0}
                values = [row.get(c, "[]" if c.endswith("_json") else "") for c in columns]
                conn.execute(f"INSERT INTO segments VALUES ({','.join('?' * len(columns))})", values)
            conn.commit()

    def export(self, **kw):
        return PM.export_colab_pack(self.stage3, self.stage2, self.pack, shard_size=7, **kw)

    def notebook(self, ai, *, everything=False):
        """Run the notebook's own cells with Colab's modules faked and Drive in the scratch folder."""
        upload = self.tmp / "drive" / "packs" / self.pack.name
        if not upload.exists():
            shutil.copytree(self.pack / "upload", upload)
        downloads = []
        colab = types.ModuleType("google.colab")
        colab.ai = ai
        colab.drive = types.SimpleNamespace(mount=lambda _: None)
        colab.files = types.SimpleNamespace(download=downloads.append)
        google = types.ModuleType("google")
        google.colab = colab
        names = {"google": google, "google.colab": colab}
        cells = json.loads((upload / "run_w49_metadata.ipynb").read_text())["cells"]
        space = {}
        with mock.patch.dict(sys.modules, names), mock.patch.object(sys, "path", list(sys.path)), \
                mock.patch("time.sleep"), redirect_stdout(io.StringIO()) as shown:
            for cell in cells:
                if cell["cell_type"] == "code":
                    source = "".join(cell["source"]).replace("/content/drive/MyDrive/ArchiveSuite-Colab",
                                                             str(self.tmp / "drive"))
                    if everything:
                        source = source.replace("RUN_EVERYTHING = False", "RUN_EVERYTHING = True")
                    exec(compile(source, "cell", "exec"), space)
        self.shown = shown.getvalue()
        return Path(downloads[0])

    def results(self):
        with closing(sqlite3.connect(self.stage3 / "metadata.sqlite")) as conn:
            return {r[0]: (r[1], r[2] and json.loads(r[2]))
                    for r in conn.execute("SELECT segment_id, status, normalized_json FROM results")}

    def test_first_batch_then_everything_then_import(self):
        with mock.patch.object(PM, "PILOT_PER_GROUP", 3):
            info = self.export()
        self.assertEqual((info["exported"], info["pilot"], info["shards"]), (20, 6, 3))
        PM.pilot_reference(self.stage3, self.stage2, self.pack, runner=lambda p, m, d: (reply_for(p), None))
        ai = FakeAI(reply_for)
        zipped = self.notebook(ai)
        self.assertEqual(len(ai.prompts), 6, "the first visit sends the first batch only")
        check = PM.check_colab_pack(self.stage3, self.stage2, self.pack, zipped)
        self.assertEqual((check["pilotAnswered"], check["byStatus"]), (6, {"ok": 6}))
        self.assertEqual(check["agreement"]["date"], {"same": 6})
        self.assertEqual(self.results(), {}, "the check writes nothing")

        zipped = self.notebook(ai, everything=True)
        self.assertEqual(len(ai.prompts), 20, "nothing is asked twice")
        self.assertEqual(PM.import_colab_pack(self.stage3, self.stage2, self.pack, zipped)["ok"], 20)
        self.assertEqual({k: v[1]["documentDate"]["date"] for k, v in self.results().items()},
                         {f"s-{n}": f"1981-06-{n + 1:02d}" for n in range(20)})
        again = PM.import_colab_pack(self.stage3, self.stage2, self.pack, zipped)
        self.assertEqual((again["already-answered"], again.get("ok", 0)), (20, 0))

    def test_import_names_the_route_the_run_reports(self):
        self.export()
        zipped = Path(self.notebook(FakeAI(reply_for), everything=True))
        self.assertEqual(PM.results_route(zipped), "google.colab.ai")
        folder = self.tmp / "elsewhere"
        shutil.unpack_archive(zipped, folder, "zip")
        for old in folder.rglob("run.json"):
            old.unlink()
        (folder / "run.json").write_text(json.dumps({"route": "sherlock-vllm"}))
        PM.import_colab_pack(self.stage3, self.stage2, self.pack, folder)
        with closing(sqlite3.connect(self.stage3 / "metadata.sqlite")) as conn:
            routes = {r[0].partition(":")[0] for r in conn.execute("SELECT route FROM results")}
        self.assertEqual(routes, {"sherlock-vllm"})
        (folder / "run.json").rename(folder / "elsewhere.json")      # one run says its route, the one beside it does not
        (folder / "more").mkdir()
        (folder / "more" / "run.json").write_text(json.dumps({"route": "sherlock-vllm"}))
        (folder / "more" / "replies-0.jsonl").write_text("")
        with self.assertRaisesRegex(SystemExit, "mixes routes"):
            PM.results_route(folder)

    def test_restart_after_a_disconnect_keeps_saved_answers(self):
        self.export()

        def dies(prompt, number, _key):
            if number > 9:
                raise KeyboardInterrupt
            return reply_for(prompt)

        with self.assertRaises(KeyboardInterrupt):
            self.notebook(FakeAI(dies), everything=True)
        folder = self.tmp / "drive" / "results" / self.pack.name
        lines = [json.loads(x) for f in folder.glob("replies-*.jsonl") for x in f.read_text().splitlines()]
        self.assertGreaterEqual(len(lines), 6)
        (folder / "replies-20260101-000000-0000.jsonl").write_text('{"segment_id": "s-1", "te')   # cut off
        ai = FakeAI(reply_for)
        zipped = self.notebook(ai, everything=True)
        self.assertEqual(len(ai.prompts), 20 - len(lines))
        self.assertEqual(PM.import_colab_pack(self.stage3, self.stage2, self.pack, zipped)["ok"], 20)

    def test_limit_stops_cleanly_and_expired_sign_in_is_renewed(self):
        self.export()

        def limited(prompt, number, _key):
            if number > 5:
                raise Refused(429, "RESOURCE_EXHAUSTED: quota")
            return reply_for(prompt)

        self.notebook(FakeAI(limited), everything=True)
        self.assertIn("usage limit was reached", self.shown)

        def expired(prompt, _number, key):
            if key == "token-1":
                raise Refused(401, "token expired")
            return reply_for(prompt)

        os.environ.pop("MODEL_PROXY_API_KEY", None)
        ai = FakeAI(expired)
        zipped = self.notebook(ai, everything=True)
        self.assertEqual(ai.tokens, 2)
        self.assertEqual(PM.import_colab_pack(self.stage3, self.stage2, self.pack, zipped)["ok"], 20)

    def test_a_lasting_failure_stops_and_a_bad_request_is_recorded(self):
        self.export()

        def one_bad(prompt, *_):
            if "number 4." in prompt:
                raise Refused(400, "blocked")
            return reply_for(prompt)

        zipped = self.notebook(FakeAI(one_bad), everything=True)
        counts = PM.import_colab_pack(self.stage3, self.stage2, self.pack, zipped)
        self.assertEqual((counts["ok"], counts["call-error"]), (19, 1))

        def down(*_):
            raise Refused(500, "server error")

        shutil.rmtree(self.tmp / "drive" / "results")
        ai = FakeAI(down)
        self.notebook(ai, everything=True)
        self.assertIn("requests in a row failed", self.shown)
        self.assertLess(len(ai.prompts), 40)

    def test_prose_reply_gets_one_json_only_retry(self):
        self.export()

        def chatty(prompt, *_):
            return reply_for(prompt) if "ONE valid JSON object only" in prompt else "Here is what I found."

        ai = FakeAI(chatty)
        zipped = self.notebook(ai, everything=True)
        self.assertEqual(len(ai.prompts), 40)
        self.assertEqual(PM.import_colab_pack(self.stage3, self.stage2, self.pack, zipped)["ok"], 20)

    def test_model_choice_is_pinned_and_never_a_preview(self):
        order = PM.COLAB_MODELS
        self.assertEqual(PC.pick_model(["google/gemini-3.8-flash", "google/gemini-4-hydrogen",
                                        "google/gemini-4-helium"], order), "google/gemini-4-helium")
        self.assertEqual(PC.pick_model(["google/gemini-3.8-flash", "google/gemini-4-hydrogen"], order),
                         "google/gemini-4-hydrogen")
        self.assertIsNone(PC.pick_model(["google/gemini-4-helium-preview", "google/gemini-3.8-flash-lite",
                                         "google/gemini-3.1-pro-preview"], order))
        self.export()
        self.notebook(FakeAI(reply_for))
        better = FakeAI(reply_for, models=("google/gemini-4-helium", "google/gemini-3.8-flash"))
        self.notebook(better)
        self.assertIn("Model: google/gemini-3.8-flash", self.shown)
        with self.assertRaisesRegex(SystemExit, "tell Claude"):
            self.notebook(FakeAI(reply_for, models=("google/gemini-4-helium",)))

    def test_a_damaged_upload_is_refused(self):
        self.export()
        upload = self.tmp / "drive" / "packs" / self.pack.name
        shutil.copytree(self.pack / "upload", upload)
        shard = next(upload.glob("requests-*.gz"))
        shard.write_bytes(shard.read_bytes()[:-20])
        with self.assertRaisesRegex(SystemExit, "did not upload completely"):
            self.notebook(FakeAI(reply_for))

    def test_import_survives_a_rebuilt_queue_and_refuses_changed_text(self):
        def by_own_text(prompt, *_):
            return json.dumps({"kind": "letter", "date": {
                "year": 1981, "month": None, "day": None, "lo": 1981, "hi": 1981, "date_uncertain": True,
                "source": "P1", "quote": "1981"}})

        self.queue(range(self.count), neighbours=True)
        self.export()
        zipped = self.notebook(FakeAI(by_own_text), everything=True)
        self.queue([n for n in range(self.count) if n % 2], neighbours=True)   # every neighbour changes
        with closing(sqlite3.connect(self.stage2 / "ocr.sqlite")) as conn:
            conn.execute("UPDATE pages SET primary_text = 'June 9, 1999' WHERE packed_sha256 = 'sha-19'")
            conn.commit()
        counts = PM.import_colab_pack(self.stage3, self.stage2, self.pack, zipped)
        self.assertEqual(counts["no-longer-queued"], 10)
        self.assertEqual(counts["source-changed"], 2, "s-19 and s-17, which quotes it as a neighbour")
        self.assertEqual(counts["ok"], 8)
        self.assertEqual(self.results()["s-5"][1]["documentDate"]["source"], "P1")
        self.assertNotIn("s-19", self.results())

    def test_a_pack_is_never_overwritten_and_a_later_pack_leaves_it_out(self):
        self.queue(range(12))
        self.export()
        with self.assertRaisesRegex(SystemExit, "never overwritten"):
            self.export()
        self.queue(range(20))
        info = PM.export_colab_pack(self.stage3, self.stage2, self.tmp / "pack-two", exclude=[self.pack])
        self.assertEqual(info["exported"], 8)


if __name__ == "__main__":
    unittest.main()
