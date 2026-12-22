"""Unit and integration tests for agy_ephemeral.py and wired batch/benchmark callers."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import importlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

SEGBENCH = Path(__file__).resolve().parent
for _p in (str(SEGBENCH), str(SEGBENCH / "corpus"), str(SEGBENCH / "corpus_conversion")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import agy_ephemeral as E  # noqa: E402


def _import_or_skip(name: str):
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError as exc:
        raise unittest.SkipTest(f"optional dependency missing for {name}: {exc}") from exc


class AgyEphemeralUnitTests(unittest.TestCase):
    def test_log_null_and_extra_flags(self):
        self.assertEqual(E.log_null_flags(), ["--log-file", "/dev/null"])
        self.assertEqual(E.extra_flags(), ["--log-file", "/dev/null"])
        self.assertEqual(E.extra_flags(["agy", "-p", "hi"]), ["--log-file", "/dev/null"])
        self.assertEqual(E.extra_flags(["agy", "--log-file", "/tmp/x.log", "-p", "hi"]), [])
        self.assertEqual(E.extra_flags(["agy", "--log-file=/tmp/x.log", "-p", "hi"]), [])

        self.assertEqual(
            E.with_log_null(["agy", "--model", "gemini-4-hydrogen-low", "-p=hi"]),
            ["agy", "--log-file", "/dev/null", "--model", "gemini-4-hydrogen-low", "-p=hi"],
        )
        # Idempotent when already overridden
        custom = ["agy", "--log-file", "/tmp/custom.log", "-p=hi"]
        self.assertEqual(E.with_log_null(custom), custom)
        custom_eq = ["agy", "--log-file=/tmp/custom.log", "-p=hi"]
        self.assertEqual(E.with_log_null(custom_eq), custom_eq)
        self.assertEqual(E.with_log_null([]), [])

    def test_extract_conversation_id_formats(self):
        # Single JSON object (--output-format json)
        self.assertEqual(
            E.extract_conversation_id(json.dumps({"status": "SUCCESS", "conversation_id": "conv-json-1"})),
            "conv-json-1",
        )
        # Dict directly
        self.assertEqual(E.extract_conversation_id({"conversation_id": "conv-dict-1"}), "conv-dict-1")
        self.assertEqual(E.extract_conversation_id({"init": {"conversation_id": "conv-init-1"}}), "conv-init-1")
        self.assertEqual(
            E.extract_conversation_id({"event": "result", "result": {"conversation_id": "conv-res-1"}}),
            "conv-res-1",
        )
        # Stream-json with noisy preamble + truncated trailing line (timeout partial stdout)
        stream = "\n".join(
            [
                "Warning: non-json startup notice",
                json.dumps({"init": {"model": "gemini-4-hydrogen-low", "conversation_id": "conv-stream-1"}}),
                '{"step_update": {"truncated',
            ]
        )
        self.assertEqual(E.extract_conversation_id(stream), "conv-stream-1")
        # List of parsed events
        self.assertEqual(
            E.extract_conversation_id([{"step_update": {}}, {"result": {"conversation_id": "conv-list-1"}}]),
            "conv-list-1",
        )
        # Bytes (including invalid UTF-8)
        raw_bytes = b'\xff\xfe\n{"init":{"conversation_id":"conv-bytes-1"}}\n'
        self.assertEqual(E.extract_conversation_id(raw_bytes), "conv-bytes-1")
        # Truncated single-object JSON timeout (cuts off before closing brace)
        truncated = '{"conversation_id": "conv-trunc-1234", "status": "SUCCESS", "response": "cut off mid'
        self.assertEqual(E.extract_conversation_id(truncated), "conv-trunc-1234")

    def test_extract_conversation_id_malformed_unsafe_and_deeply_nested(self):
        for bad in (
            None,
            "",
            "   \n  ",
            "not json at all",
            "{broken json",
            json.dumps({"status": "SUCCESS"}),
            json.dumps({"conversation_id": ""}),
            json.dumps({"conversation_id": 12345}),
            json.dumps({"conversation_id": "--all"}),
            json.dumps({"conversation_id": "bad id with space"}),
            json.dumps({"conversation_id": "conv-1\x00bad"}),
            json.dumps({"conversation_id": "conv-1\nbad"}),
            json.dumps({"conversation_id": "a" * 129}),
            json.dumps({"conversation_id": "conv-é-nonascii"}),
            42,
        ):
            self.assertIsNone(E.extract_conversation_id(bad), f"expected None for {bad!r}")

        # Deeply nested container must never raise RecursionError
        deep: list = []
        cur = deep
        for _ in range(2500):
            nxt: list = []
            cur.append(nxt)
            cur = nxt
        self.assertIsNone(E.extract_conversation_id(deep))

        # Deeply nested JSON string must never raise RecursionError
        deep_json = "[" * 2500 + "]" * 2500
        self.assertIsNone(E.extract_conversation_id(deep_json))

    def test_clean_conversations_rejects_embedded_nul_and_control_chars_before_chunking(self):
        seen_cmds: list[list[str]] = []

        def fake_run(cmd, **kw):
            for arg in cmd:
                if "\x00" in arg:
                    raise ValueError("embedded null byte")
            seen_cmds.append(list(cmd))
            return SimpleNamespace(returncode=0, stdout="", stderr="")

        ids = ["conv-good-1", "conv-nul\x00bad", "conv-ctrl\x1fbad", "conv-good-2", "x" * 129]
        cleaned = E.clean_conversations(ids, agy_bin="agy", chunk_size=50, runner=fake_run)
        self.assertEqual(cleaned, 2)
        self.assertEqual(
            seen_cmds,
            [["agy", "--log-file", "/dev/null", "conversations", "clean", "--yes", "conv-good-1", "conv-good-2"]],
        )

    def test_record_or_clean_never_masks_caller_exception(self):
        class BrokenCleaner:
            def add(self, cid):
                raise RuntimeError("cleaner exploded")

        with self.assertLogs(E.LOG, level="WARNING"):
            with self.assertRaises(subprocess.TimeoutExpired):
                try:
                    raise subprocess.TimeoutExpired(cmd=["agy"], timeout=5)
                finally:
                    E.record_or_clean({"conversation_id": "conv-mask-1"}, cleaner=BrokenCleaner())  # type: ignore[arg-type]

    def test_clean_conversations_chunking_dedup_and_not_found_recovery(self):
        calls: list[list[str]] = []

        def fake_run(cmd, **kw):
            calls.append(list(cmd))
            if "conv-missing" in cmd:
                return SimpleNamespace(
                    returncode=1,
                    stdout="",
                    stderr='Error: conversation "conv-missing" not found\n',
                )
            return SimpleNamespace(returncode=0, stdout="", stderr="")

        ids = ["conv-1", "conv-2", "conv-1", "", None, "--bad", "conv-missing", "conv-3", "conv-4"]
        cleaned = E.clean_conversations(ids, agy_bin="/fake/agy", chunk_size=3, runner=fake_run)
        # Valid deduplicated IDs: [conv-1, conv-2, conv-missing], [conv-3, conv-4]
        # Chunk 1 fails on conv-missing, drops it, and succeeds on [conv-1, conv-2]. Chunk 2 succeeds on [conv-3, conv-4].
        self.assertEqual(cleaned, 4)
        self.assertEqual(
            calls,
            [
                ["/fake/agy", "--log-file", "/dev/null", "conversations", "clean", "--yes", "conv-1", "conv-2", "conv-missing"],
                ["/fake/agy", "--log-file", "/dev/null", "conversations", "clean", "--yes", "conv-1", "conv-2"],
                ["/fake/agy", "--log-file", "/dev/null", "conversations", "clean", "--yes", "conv-3", "conv-4"],
            ],
        )

    def test_clean_conversations_fail_open_on_error_timeout_and_missing_bin(self):
        def timeout_run(cmd, **kw):
            raise subprocess.TimeoutExpired(cmd=cmd, timeout=1)

        def os_err_run(cmd, **kw):
            raise FileNotFoundError("no such binary")

        def fail_run(cmd, **kw):
            return SimpleNamespace(returncode=2, stdout="", stderr="db busy")

        with self.assertLogs(E.LOG, level="WARNING"):
            self.assertEqual(E.clean_conversations(["c1"], runner=timeout_run), 0)
            self.assertEqual(E.clean_conversations(["c1"], runner=os_err_run), 0)
            self.assertEqual(E.clean_conversations(["c1"], runner=fail_run), 0)
        # Empty/invalid list never spawns a subprocess
        called = []
        self.assertEqual(E.clean_conversations([None, "", "--flag"], runner=lambda *a, **k: called.append(a)), 0)
        self.assertEqual(called, [])

    def test_conversation_cleaner_batching_exit_flush_and_fail_open(self):
        batches: list[list[str]] = []

        def fake_run(cmd, **kw):
            idx = cmd.index("--yes") + 1
            batches.append(cmd[idx:])
            return SimpleNamespace(returncode=0, stdout="", stderr="")

        with E.ConversationCleaner(agy_bin="agy", flush_every=3, chunk_size=2, runner=fake_run) as cleaner:
            cleaner.add("c1")
            cleaner.add("c2")
            self.assertEqual(batches, [])
            self.assertEqual(cleaner.pending_count, 2)
            # 3rd ID triggers auto-flush (split by chunk_size=2 -> [c1, c2], [c3])
            cleaner.add("c3")
            self.assertEqual(batches, [["c1", "c2"], ["c3"]])
            self.assertEqual(cleaner.pending_count, 0)
            cleaner.add("c4")
        # Context exit flushes remaining [c4]
        self.assertEqual(batches, [["c1", "c2"], ["c3"], ["c4"]])
        self.assertEqual(cleaner.cleaned_count, 4)

        # Exception inside `with` still flushes remaining IDs and propagates exception
        batches.clear()
        with self.assertRaisesRegex(RuntimeError, "boom"):
            with E.ConversationCleaner(agy_bin="agy", flush_every=10, runner=fake_run) as cleaner:
                cleaner.add("c-before-boom")
                raise RuntimeError("boom")
        self.assertEqual(batches, [["c-before-boom"]])

        # Fail-open inside context manager when cleaner subprocess times out
        def boom_timeout(cmd, **kw):
            raise subprocess.TimeoutExpired(cmd=cmd, timeout=1)

        with self.assertLogs(E.LOG, level="WARNING"):
            with E.ConversationCleaner(agy_bin="agy", flush_every=2, runner=boom_timeout) as cleaner:
                cleaner.add("c1")
                cleaner.add("c2")
                cleaner.add("c3")
        self.assertEqual(cleaner.pending_count, 0)

    def test_conversation_cleaner_thread_safety(self):
        cleaned_ids: list[str] = []

        def fake_run(cmd, **kw):
            idx = cmd.index("--yes") + 1
            cleaned_ids.extend(cmd[idx:])
            return SimpleNamespace(returncode=0, stdout="", stderr="")

        expected = [f"conv-{i:04d}" for i in range(200)]
        with E.ConversationCleaner(agy_bin="agy", flush_every=17, chunk_size=10, runner=fake_run) as cleaner:
            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(cleaner.add, expected))

        self.assertEqual(sorted(cleaned_ids), expected)
        self.assertEqual(cleaner.cleaned_count, len(expected))
        self.assertEqual(cleaner.pending_count, 0)

    def test_conversation_cleaner_flush_waits_for_detached_in_flight_batch(self):
        started = threading.Event()
        release = threading.Event()
        finished = threading.Event()
        cleaned: list[str] = []

        def slow_run(cmd, **kw):
            started.set()
            release.wait(timeout=5)
            cleaned.extend(cmd[cmd.index("--yes") + 1 :])
            finished.set()
            return SimpleNamespace(returncode=0, stdout="", stderr="")

        cleaner = E.ConversationCleaner(agy_bin="agy", flush_every=2, runner=slow_run)
        cleaner.add("conv-race-1")
        # Trigger auto-flush on a background thread
        t_add = threading.Thread(target=cleaner.add, args=("conv-race-2",))
        t_add.start()
        self.assertTrue(started.wait(timeout=2))

        flush_returned = threading.Event()

        def call_flush():
            cleaner.flush()
            flush_returned.set()

        t_flush = threading.Thread(target=call_flush)
        t_flush.start()
        # flush() MUST block while the detached batch is still in flight
        self.assertFalse(flush_returned.wait(timeout=0.1))
        release.set()
        t_add.join(timeout=2)
        t_flush.join(timeout=2)
        self.assertTrue(finished.is_set())
        self.assertTrue(flush_returned.is_set())
        self.assertEqual(cleaned, ["conv-race-1", "conv-race-2"])


class AgyCallerIntegrationTests(unittest.TestCase):
    def test_ext_cloud_hydrogen_runner_passes_log_null_and_cleans_on_success_failure_and_timeout(self):
        EXT = _import_or_skip("ext_cloud_hydrogen")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            img = root / "page.jpg"
            img.write_bytes(b"fake-image-bytes")
            row = {
                "stratum": "N53",
                "source": "src",
                "page_id": "p01",
                "image_sha256": EXT.sha256_bytes(b"fake-image-bytes"),
                "truth_sha256": "0" * 64,
            }
            cli = Path("/fake/ops/autonomous/bin/agy")
            env = {"PATH": "/usr/bin:/bin"}

            invoked_cmds: list[list[str]] = []
            cleaned_batches: list[list[str]] = []

            def fake_clean_run(cmd, **kw):
                self.assertEqual(cmd[:5], [str(cli), "--log-file", "/dev/null", "conversations", "clean"])
                cleaned_batches.append(cmd[cmd.index("--yes") + 1 :])
                return SimpleNamespace(returncode=0, stdout="", stderr="")

            call_mode = {"step": 0}

            def fake_agy_run(cmd, **kw):
                invoked_cmds.append(list(cmd))
                self.assertIn("--log-file", cmd)
                self.assertEqual(cmd[cmd.index("--log-file") + 1], "/dev/null")
                step = call_mode["step"]
                call_mode["step"] += 1
                page_path = Path(kw["cwd"]) / "page.jpg"
                if step == 0:
                    stdout = "\n".join(
                        [
                            json.dumps({"init": {"model": EXT.MODEL, "conversation_id": "conv-ext-ok"}}),
                            json.dumps(
                                {
                                    "step_update": {
                                        "tool_name": "read_file",
                                        "state": "DONE",
                                        "tool_info": {"parameters": {"Path": str(page_path)}},
                                    }
                                }
                            ),
                            json.dumps(
                                {
                                    "result": {
                                        "status": "SUCCESS",
                                        "conversation_id": "conv-ext-ok",
                                        "response": "KIND: printed\nTABLE: no\nTEXT:\nHello",
                                        "duration_seconds": 1.1,
                                        "usage": {"output_tokens": 5},
                                    }
                                }
                            ),
                        ]
                    )
                    return SimpleNamespace(returncode=0, stdout=stdout, stderr="")
                if step == 1:
                    stdout = json.dumps({"init": {"model": EXT.MODEL, "conversation_id": "conv-ext-fail"}}) + "\n"
                    return SimpleNamespace(returncode=1, stdout=stdout, stderr="boom")
                # TimeoutExpired with partial stream-json init AND transcription text saying "limit reached"
                # Must clean conv-ext-timeout WITHOUT triggering HardQuotaError from partial stdout text!
                partial = "\n".join(
                    [
                        json.dumps({"init": {"model": EXT.MODEL, "conversation_id": "conv-ext-timeout"}}),
                        json.dumps({"delta": "The speaker declared that the limit reached the border"}),
                    ]
                )
                raise subprocess.TimeoutExpired(cmd=cmd, timeout=180, output=partial)

            with E.ConversationCleaner(agy_bin=cli, env=env, flush_every=10, runner=fake_clean_run) as cleaner:
                runner = EXT.make_agy_runner(cli, root / "tmp", env, model=EXT.MODEL, cleaner=cleaner)
                with patch.object(EXT.subprocess, "run", side_effect=fake_agy_run):
                    rec = runner(row, img, "Transcribe", "p" * 64, 1)
                    self.assertEqual(rec["status"], "ok")
                    with self.assertRaises(RuntimeError):
                        runner(row, img, "Transcribe", "p" * 64, 2)
                    # Timeout with "limit reached" in partial OCR stdout must NOT become HardQuotaError!
                    with self.assertRaises(EXT.RateLimitError):
                        runner(row, img, "Transcribe", "p" * 64, 3)

            self.assertEqual(len(invoked_cmds), 3)
            self.assertEqual(cleaned_batches, [["conv-ext-ok", "conv-ext-fail", "conv-ext-timeout"]])

    def test_wall_s_excludes_cleanup_flush_latency(self):
        EXT = _import_or_skip("ext_cloud_hydrogen")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            img = root / "page.jpg"
            img.write_bytes(b"wall-test-bytes")
            row = {
                "stratum": "N53",
                "source": "src",
                "page_id": "p01",
                "image_sha256": EXT.sha256_bytes(b"wall-test-bytes"),
                "truth_sha256": "0" * 64,
            }
            cli = Path("/fake/ops/autonomous/bin/agy")
            env = {"PATH": "/usr/bin:/bin"}

            def slow_clean_run(cmd, **kw):
                time.sleep(0.25)
                return SimpleNamespace(returncode=0, stdout="", stderr="")

            def fast_agy_run(cmd, **kw):
                page_path = Path(kw["cwd"]) / "page.jpg"
                stdout = "\n".join(
                    [
                        json.dumps({"init": {"model": EXT.MODEL, "conversation_id": "conv-wall-1"}}),
                        json.dumps(
                            {
                                "step_update": {
                                    "tool_name": "read_file",
                                    "state": "DONE",
                                    "tool_info": {"parameters": {"Path": str(page_path)}},
                                }
                            }
                        ),
                        json.dumps(
                            {
                                "result": {
                                    "status": "SUCCESS",
                                    "response": "KIND: printed\nTABLE: no\nTEXT:\nFast",
                                    "duration_seconds": 0.05,
                                    "usage": {"output_tokens": 2},
                                }
                            }
                        ),
                    ]
                )
                return SimpleNamespace(returncode=0, stdout=stdout, stderr="")

            # flush_every=1 forces synchronous cleanup flush inside record_or_clean!
            with E.ConversationCleaner(agy_bin=cli, env=env, flush_every=1, runner=slow_clean_run) as cleaner:
                runner = EXT.make_agy_runner(cli, root / "tmp", env, model=EXT.MODEL, cleaner=cleaner)
                with patch.object(EXT.subprocess, "run", side_effect=fast_agy_run):
                    rec = runner(row, img, "Transcribe", "p" * 64, 1)

            # wall_s must NOT include the 0.25s cleanup sleep!
            self.assertLess(rec["wall_s"], 0.15)

    def test_helium_vs_hydrogen_runner_passes_log_null_and_cleans(self):
        EXT = _import_or_skip("ext_cloud_hydrogen")
        HVH = _import_or_skip("helium_vs_hydrogen_bench")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            img = root / "page.jpg"
            img.write_bytes(b"hvh-bytes")
            row = {
                "stratum": "L19",
                "source": "src",
                "page_id": "p01",
                "image_sha256": EXT.sha256_bytes(b"hvh-bytes"),
                "truth_sha256": "0" * 64,
            }
            cli = Path("/fake/ops/autonomous/bin/agy")
            env = {"PATH": "/usr/bin:/bin"}
            cleaned_ids: list[str] = []

            def fake_clean_run(cmd, **kw):
                cleaned_ids.extend(cmd[cmd.index("--yes") + 1 :])
                return SimpleNamespace(returncode=0, stdout="", stderr="")

            def fake_agy_run(cmd, **kw):
                self.assertIn("--log-file", cmd)
                self.assertEqual(cmd[cmd.index("--log-file") + 1], "/dev/null")
                page_path = Path(kw["cwd"]) / "page.jpg"
                stdout = "\n".join(
                    [
                        json.dumps({"init": {"model": "gemini-helium-low", "conversation_id": "conv-hvh-1"}}),
                        json.dumps(
                            {
                                "step_update": {
                                    "tool_name": "read_file",
                                    "state": "DONE",
                                    "tool_info": {"parameters": {"Path": str(page_path)}},
                                }
                            }
                        ),
                        json.dumps(
                            {
                                "result": {
                                    "status": "SUCCESS",
                                    "response": "KIND: printed\nTABLE: no\nTEXT:\nWorld",
                                    "duration_seconds": 0.9,
                                    "usage": {"output_tokens": 4},
                                }
                            }
                        ),
                    ]
                )
                return SimpleNamespace(returncode=0, stdout=stdout, stderr="")

            with E.ConversationCleaner(agy_bin=cli, env=env, flush_every=10, runner=fake_clean_run) as cleaner:
                runner = HVH.make_runner(cli, "gemini-helium-low", root / "tmp", env, cleaner=cleaner)
                with patch.object(HVH.subprocess, "run", side_effect=fake_agy_run):
                    rec = runner(row, img, "Transcribe", "p" * 64, 1)
            self.assertEqual(rec["status"], "ok")
            self.assertEqual(cleaned_ids, ["conv-hvh-1"])

    def test_phase2_rotation_resolve_uses_log_null_and_cleans_conversations(self):
        Image = _import_or_skip("PIL.Image")
        ROT_BASE = _import_or_skip("phase2_rotation")
        ROT = _import_or_skip("phase2_rotation_resolve")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            backup = root / "b"
            (backup / "Archival Photos").mkdir(parents=True)
            entries = []
            for n in range(2):
                p = backup / f"Archival Photos/{n}.png"
                Image.new("RGB", (40, 20), "white").save(p)
                entries.append(
                    {
                        "action": "convert-image",
                        "sourceTree": "Archival Photos",
                        "manifestPath": f"Archival Photos/{n}.png",
                        "sha256": f"s{n}",
                        "bytes": p.stat().st_size,
                        "pageCount": 1,
                    }
                )
            mfile = root / "m.json"
            mfile.write_text(
                json.dumps(
                    {
                        "backupRoot": str(backup),
                        "sourceRootByTree": {"Archival Photos": str(backup)},
                        "entries": entries,
                    }
                )
            )
            state = root / "state"
            state.mkdir(mode=0o700)
            with sqlite3.connect(state / "rotation.sqlite") as db:
                db.execute(ROT_BASE.SCHEMA)
                db.executemany(
                    "INSERT INTO pages VALUES (?, 0, ?, ?, NULL, 0)",
                    [("s0", 90, 0), ("s1", None, 270)],
                )

            agy_cmds: list[list[str]] = []
            clean_cmds: list[list[str]] = []
            counter = {"n": 0}

            def fake_subproc(cmd, **kw):
                if "conversations" in cmd:
                    clean_cmds.append(list(cmd))
                    return SimpleNamespace(returncode=0, stdout="", stderr="")
                agy_cmds.append(list(cmd))
                counter["n"] += 1
                if counter["n"] == 1:
                    return SimpleNamespace(
                        returncode=0,
                        stdout=json.dumps({"status": "SUCCESS", "conversation_id": "conv-rot-1", "response": "B"}),
                        stderr="",
                    )
                return SimpleNamespace(
                    returncode=1,
                    stdout=json.dumps({"status": "ERROR", "conversation_id": "conv-rot-2", "error": "fail"}),
                    stderr="err",
                )

            with patch.object(subprocess, "run", side_effect=fake_subproc):
                counts = ROT.resolve(mfile, state, limit=None, concurrency=1)

            self.assertEqual(counts, {"asked": 2, "answered": 1, "fallback": 1, "renderError": 0, "stillEscalated": 0})
            self.assertEqual(len(agy_cmds), 2)
            for cmd in agy_cmds:
                self.assertIn("--log-file", cmd)
                self.assertEqual(cmd[cmd.index("--log-file") + 1], "/dev/null")
            self.assertEqual(len(clean_cmds), 1)
            self.assertEqual(
                clean_cmds[0],
                ["agy", "--log-file", "/dev/null", "conversations", "clean", "--yes", "conv-rot-1", "conv-rot-2"],
            )

    def test_phase2_audio_gemini_uses_log_null_and_cleans_conversations(self):
        AUDIO = _import_or_skip("phase2_audio_gemini")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entries = [
                {
                    "documentUUID": "uwav",
                    "sourceTree": "C",
                    "manifestPath": "jb.wav",
                    "sha256": "w",
                    "transcriptTarget": {"documentUUID": "ump3"},
                    "transcription": {"routes": ["whisper-large-v3", "gemini-audio"], "source": "self"},
                }
            ]
            mfile = root / "m.json"
            mfile.write_text(json.dumps({"sourceRootByTree": {"C": str(root)}, "entries": entries}))

            agy_cmds: list[list[str]] = []
            clean_cmds: list[list[str]] = []
            counter = {"n": 0}

            def fake_subproc(cmd, **kw):
                if "conversations" in cmd:
                    clean_cmds.append(list(cmd))
                    return SimpleNamespace(returncode=0, stdout="", stderr="")
                agy_cmds.append(list(cmd))
                counter["n"] += 1
                return SimpleNamespace(
                    returncode=0,
                    stdout=json.dumps(
                        {
                            "status": "SUCCESS",
                            "conversation_id": f"conv-audio-{counter['n']}",
                            "response": f"Speaker 1: part {counter['n']}",
                        }
                    ),
                    stderr="",
                )

            cut = lambda path, start, seconds, target: target.write_bytes(b"flac")
            length = lambda path: AUDIO.CHUNK_SECONDS + 30  # two parts

            with patch.object(subprocess, "run", side_effect=fake_subproc):
                res = AUDIO.run(mfile, root / "out", limit=None, cutter=cut, length=length)

            self.assertEqual(res, {"finished": 1, "stopped": 0, "remaining": 0})
            self.assertEqual(len(agy_cmds), 2)
            for cmd in agy_cmds:
                self.assertIn("--log-file", cmd)
                self.assertEqual(cmd[cmd.index("--log-file") + 1], "/dev/null")
            self.assertEqual(len(clean_cmds), 1)
            self.assertEqual(
                clean_cmds[0],
                ["agy", "--log-file", "/dev/null", "conversations", "clean", "--yes", "conv-audio-1", "conv-audio-2"],
            )

    def test_other_segbench_callers_use_log_null_and_clean(self):
        # Verify date_hydrogen_public, ocr_hydrogen_public, metadata_unified_lead, note_link_whole_books, seg_general_replay
        DATE_H = _import_or_skip("date_hydrogen_public")
        OCR_H = _import_or_skip("ocr_hydrogen_public")
        META = _import_or_skip("metadata_unified_lead")
        WHOLE = _import_or_skip("note_link_whole_books")
        SEG = _import_or_skip("seg_general_replay")

        cleaned: list[str] = []

        def fake_clean(cmd, **kw):
            cleaned.extend(cmd[cmd.index("--yes") + 1 :])
            return SimpleNamespace(returncode=0, stdout="", stderr="")

        def make_json_subproc(cid: str, response: str):
            def _run(cmd, **kw):
                self.assertIn("--log-file", cmd)
                self.assertEqual(cmd[cmd.index("--log-file") + 1], "/dev/null")
                return SimpleNamespace(
                    returncode=0,
                    stdout=json.dumps({"status": "SUCCESS", "conversation_id": cid, "response": response, "usage": {}}),
                    stderr="",
                )

            return _run

        with E.ConversationCleaner(flush_every=20, runner=fake_clean) as cleaner:
            with patch.object(DATE_H.subprocess, "run", side_effect=make_json_subproc("conv-date-1", '{"year":1920}')):
                DATE_H.ask_agy("prompt", cleaner=cleaner)
            with patch.object(OCR_H.subprocess, "run", side_effect=make_json_subproc("conv-ocr-1", "TEXT:\nhi")):
                OCR_H.ask_agy(b"jpg", "prompt", cleaner=cleaner)
            with patch.object(META.subprocess, "run", side_effect=make_json_subproc("conv-meta-1", "{}")):
                META.ask_agy("Gemini 4 Hydrogen (Low)", "prompt", [], cleaner=cleaner)
            with tempfile.TemporaryDirectory() as tmp:
                img = Path(tmp) / "p.png"
                img.write_bytes(b"png")
                with patch.object(
                    WHOLE.subprocess,
                    "run",
                    side_effect=make_json_subproc("conv-whole-1", '{"markers": []}'),
                ):
                    WHOLE.ask_hydrogen(img, cleaner=cleaner)

                def fake_seg_run(cmd, **kw):
                    self.assertIn("--log-file", cmd)
                    self.assertEqual(cmd[cmd.index("--log-file") + 1], "/dev/null")
                    stdout = "\n".join(
                        [
                            json.dumps({"init": {"model": SEG.GEMINI, "conversation_id": "conv-seg-1"}}),
                            json.dumps(
                                {
                                    "step_update": {
                                        "state": "DONE",
                                        "step_type": "tool",
                                        "tool_name": "read_file",
                                        "tool_info": {"parameters": {"Path": str(img)}},
                                    }
                                }
                            ),
                            json.dumps({"result": {"status": "SUCCESS", "response": '{"ok": true}'}}),
                        ]
                    )
                    return SimpleNamespace(returncode=0, stdout=stdout, stderr="")

                with patch.object(SEG.subprocess, "run", side_effect=fake_seg_run):
                    SEG.gemini("prompt", Path(tmp), [img], cleaner=cleaner)

        self.assertEqual(cleaned, ["conv-date-1", "conv-ocr-1", "conv-meta-1", "conv-whole-1", "conv-seg-1"])


if __name__ == "__main__":
    unittest.main()
