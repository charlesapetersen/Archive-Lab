#!/usr/bin/env python3
"""Unit tests for ArchiveProcessor/scripts/segbench/sherlock/index-eval/index_eval.py."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHERLOCK = HERE.parent

import sys
sys.path.insert(0, str(HERE))
import index_eval as E


def _make_fake_pack(root: Path) -> Path:
    pack = root / "index-eval-test"
    (pack / "images").mkdir(parents=True)
    img_bytes = b"\xff\xd8\xff\xe0FAKEJPEG"
    img_sha = hashlib.sha256(img_bytes).hexdigest()
    (pack / "images" / "p1.jpg").write_bytes(img_bytes)
    prompt = "Transcribe accurately."
    prompt_sha = hashlib.sha256(prompt.encode()).hexdigest()
    manifest = {
        "schema_version": 1,
        "pack_kind": "archiveocr-index-eval-wave1a",
        "seed": 1,
        "pages_per_cluster": 1,
        "page_count": 1,
        "prompts": {prompt_sha: prompt},
        "candidates": [E.WAVE1A_CANDIDATES[0], E.WAVE1A_CANDIDATES[4]],
        "pages": [{
            "page_id": "p1",
            "stratum": "E1",
            "source_cluster_id": "E1:c1",
            "category": "1_historical_print_complex_layout",
            "image": "images/p1.jpg",
            "image_media_type": "image/jpeg",
            "image_sha256": img_sha,
            "prompt_mode": "plain_text",
            "prompt_sha256": prompt_sha,
        }],
    }
    (pack / "eval_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    sh = pack / "support" / "sherlock"
    for rel in ("sh.env", "bin/py", "index-eval/job.sh", "index-eval/submit.sh", "index-eval/index_eval.py"):
        dst = sh / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SHERLOCK / rel, dst)
    return pack


class TestIndexEval(unittest.TestCase):
    def test_check_pack_and_dry_run_and_unattended_refuse(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            pack = _make_fake_pack(Path(td))
            m = E.check_pack(pack)
            self.assertEqual(m["page_count"], 1)
            submit = pack / "support" / "sherlock" / "index-eval" / "submit.sh"
            res = subprocess.run(["bash", str(submit), str(pack), "--dry-run"], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("l40s-1x", res.stderr)
            self.assertIn("h100-1x", res.stderr)
            self.assertNotIn("h100-4x", res.stderr)

            env = dict(os.environ, ARCHIVE_UNATTENDED="1")
            refused = subprocess.run(["bash", str(submit), str(pack)], capture_output=True, text=True, env=env)
            self.assertEqual(refused.returncode, 2)

    def test_chat_request_mistral_vs_qwen(self) -> None:
        page = {"image_media_type": "image/jpeg"}
        q = E.chat_request(E.WAVE1A_CANDIDATES[1], page, "hi", b"abc")
        self.assertEqual(q["chat_template_kwargs"], {"enable_thinking": False})
        self.assertEqual(q["max_tokens"], E.MAX_TOKENS)
        m = E.chat_request(E.WAVE1A_CANDIDATES[4], page, "hi", b"abc")
        self.assertNotIn("chat_template_kwargs", m)

    def test_skip_ok_cache_resumes_without_starting_server(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            pack = _make_fake_pack(Path(td))
            m = E.check_pack(pack)
            p = m["pages"][0]
            mdir = Path(td) / "out"
            mdir.mkdir()
            key = E.cache_key(p["image_sha256"], p["prompt_sha256"])
            (mdir / f"{key}.json").write_text(json.dumps({"status": "ok", "raw": "cached"}))
            summary = E._run_one_model(E.WAVE1A_CANDIDATES[0], m["pages"], m["prompts"], mdir, Path(td) / "s.log", pack)
            self.assertEqual(summary["status"], "completed")
            self.assertEqual(summary["skipped"], 1)
            self.assertEqual(summary["ran"], 0)

    def test_pick_free_port_and_server_has_model(self) -> None:
        from http.server import BaseHTTPRequestHandler, HTTPServer
        import threading

        port = E._pick_free_port()
        self.assertGreater(port, 0)

        class _H(BaseHTTPRequestHandler):
            def do_GET(self):
                body = json.dumps({"data": [{"id": "Qwen/Qwen3-VL-8B-Instruct"}]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body)
            def log_message(self, *args):
                pass

        srv = HTTPServer(("127.0.0.1", 0), _H)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            url = f"http://127.0.0.1:{srv.server_port}"
            self.assertTrue(E._server_has_model(url, "Qwen/Qwen3-VL-8B-Instruct"))
            self.assertFalse(E._server_has_model(url, "google/gemma-4-31b-it"))
        finally:
            srv.shutdown()
            srv.server_close()

    def test_stage_wave1b_reuses_wave1a_pages_and_dry_runs_h100_4x(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p1a = _make_fake_pack(Path(td))
            p1b = Path(td) / "index-eval-wave1b-test"
            info = E.stage_wave1b(p1b, p1a)
            self.assertEqual(info["pages"], 1)
            self.assertEqual(info["candidates"], ["gemma-4-31b-it", "qwen3.5-122b-a10b-fp8", "glm-4.6v-fp8"])
            submit = p1b / "support" / "sherlock" / "index-eval" / "submit.sh"
            res = subprocess.run(["bash", str(submit), str(p1b), "--dry-run"], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("h100-4x", res.stderr)
            self.assertNotIn("l40s-1x", res.stderr)
            self.assertNotIn("h100-1x", res.stderr)


if __name__ == "__main__":
    unittest.main()
