#!/usr/bin/env python3
"""Exercise the worker's real handlers with no downloads, sockets or GPU."""
import base64
from hashlib import sha256
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

WORKER = Path(__file__).resolve().parents[1] / "macOS/Sources/ArchiveProcessor/LocalModels/LocalModelWorker.py"


class WorkerTests(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location("worker", WORKER)
        worker = importlib.util.module_from_spec(spec)
        with patch.dict(os.environ, ARCHIVE_MODEL_REPO="stub", ARCHIVE_MODEL_REVISION="stub"):
            spec.loader.exec_module(worker)
        self.snapshot = worker.snapshot
        worker.snapshot = Mock(return_value="stub")
        self.mx = Mock()
        self.events = []
        self.mx.clear_cache.side_effect = lambda: self.events.append("cleared")
        self.template = Mock(return_value="chat")
        model = Mock()
        model.load.return_value = (SimpleNamespace(config={}), None)
        model.stream_generate.side_effect = self.generate
        self.model = model
        self.worker = worker

    def generate(self, *args, **kwargs):
        try:
            yield SimpleNamespace(text="ok", generation_tokens=1)
        finally:
            self.events.append("closed")

    def post(self, path, payload, disconnect=False):
        def handle(server):
            handler = object.__new__(server.RequestHandlerClass)
            body = json.dumps(payload).encode()
            handler.path = path
            handler.headers = {"Authorization": "test", "Content-Length": str(len(body))}
            handler.rfile = io.BytesIO(body)
            handler.wfile = io.BytesIO()
            if disconnect:
                handler.wfile.write = Mock(side_effect=BrokenPipeError)
            handler.send_response = Mock()
            handler.send_header = handler.end_headers = Mock()
            handler.send_error = Mock()
            handler.do_POST()
            self.handler = handler
            self.worker.threading.Event.return_value.set()

        class Server:
            def __init__(self, address, handler):
                self.RequestHandlerClass = handler
                self.server_port = 0

            def __enter__(self):
                return self

            def __exit__(self, *args):
                pass

            handle_request = handle

        self.worker.HTTPServer = Server
        self.worker.threading = Mock()
        self.worker.threading.Event.return_value = threading.Event()
        modules = {"mlx": SimpleNamespace(core=self.mx), "mlx.core": self.mx, "mlx_vlm": self.model,
                   "mlx_vlm.prompt_utils": SimpleNamespace(apply_chat_template=self.template),
                   "PIL": MagicMock()}
        with patch.dict(sys.modules, modules), patch("builtins.print"):
            self.worker.serve("test")
        self.mx.set_cache_limit.assert_called_once_with(128 * 2**20)
        self.mx.clear_cache.assert_called_once()

    def test_label(self):
        self.post("/read", {"image": base64.b64encode(b"photo").decode(), "prompt": "label"})
        self.assertEqual(json.loads(self.handler.wfile.getvalue()), {"text": "ok"})
        self.assertEqual(self.events, ["closed", "cleared"])

    def test_chat_preserves_context_and_limit(self):
        self.post("/v1/chat/completions", {"messages": [{"content": "words"}], "max_tokens": 4096})
        self.assertEqual(self.template.call_args.args[2], "words")
        self.assertEqual(self.model.stream_generate.call_args.kwargs["max_tokens"], 4096)
        self.assertEqual(self.events, ["closed", "cleared"])

    def test_chat_preserves_system_message_role(self):
        img = "data:image/jpeg;base64," + base64.b64encode(b"photo").decode()
        self.post("/v1/chat/completions", {
            "messages": [
                {"role": "system", "content": "Transcribe the entirety of this historical document to XML format."},
                {"role": "user", "content": [{"type": "image_url", "image_url": {"url": img}}]},
            ],
            "max_tokens": 4096,
        })
        self.assertEqual(self.template.call_args.args[2], [
            {"role": "system", "content": "Transcribe the entirety of this historical document to XML format."},
            {"role": "user", "content": ""},
        ])
        self.assertEqual(self.template.call_args.kwargs["num_images"], 1)
        self.assertEqual(self.events, ["closed", "cleared"])

    def test_quantized_download_converts_validates_and_cleans_only_staging_cache(self):
        with TemporaryDirectory() as tmp:
            repo_dir = Path(tmp) / "hub" / "models--org--model"
            other_rev = repo_dir / "snapshots" / "other-rev"
            other_rev.mkdir(parents=True)
            (other_rev / "config.json").write_text("{}")

            def fake_snapshot(local_only=False, cache_dir=None, verify_files=True):
                self.assertIsNotNone(cache_dir)
                snap_dir = Path(cache_dir) / "snap"
                if local_only:
                    self.assertTrue(verify_files)
                    self.assertEqual((snap_dir / "big").read_bytes(), b"bf16")
                else:
                    self.assertFalse(verify_files)
                    snap_dir.mkdir(parents=True, exist_ok=True)
                    (snap_dir / "big").write_bytes(b"bf16")
                return str(snap_dir)

            def fake_convert(hf_path, mlx_path, quantize, q_bits, trust_remote_code):
                self.mx.set_cache_limit.assert_called_once_with(128 * 2**20)
                self.assertTrue(quantize)
                self.assertEqual(q_bits, 8)
                self.assertFalse(trust_remote_code)
                out = Path(mlx_path)
                out.mkdir(parents=True, exist_ok=True)
                (out / "config.json").write_text("{}")
                (out / "model.safetensors").write_bytes(b"q8")

            def fake_load(path, trust_remote_code):
                self.mx.clear_cache.assert_called_once()
                self.assertFalse(trust_remote_code)
                self.assertTrue((Path(path) / "model.safetensors").is_file())
                return object(), object()

            load_mock = Mock(side_effect=fake_load)
            mlx_mod = SimpleNamespace(load=load_mock, stream_generate=Mock(), convert=fake_convert)
            with patch.dict(os.environ, HF_HOME=tmp), \
                 patch.dict(sys.modules, {"mlx_vlm": mlx_mod, "mlx": SimpleNamespace(core=self.mx),
                                          "mlx.core": self.mx}), \
                 patch.object(self.worker, "MODEL", "org/model"), \
                 patch.object(self.worker, "REVISION", "rev1"), \
                 patch.object(self.worker, "QUANTIZE_BITS", 8), \
                 patch.object(self.worker, "snapshot", side_effect=fake_snapshot):
                self.worker.stage_quantized_weights()
                self.assertFalse(load_mock.called)
                self.mx.set_cache_limit.assert_not_called()
                with patch.object(self.worker.shutil, "rmtree", side_effect=PermissionError("busy")):
                    with self.assertRaises(PermissionError):
                        self.worker.download()
                qdir = Path(self.worker.quantized_dir())
                self.assertTrue((qdir / ".complete").is_file())
                self.assertTrue((qdir / "config.json").is_file())
                self.assertTrue((qdir / "model.safetensors").is_file())
                self.assertTrue(Path(self.worker.quantization_staging_cache()).is_dir())
                self.worker.download()
                self.assertEqual(load_mock.call_count, 2)
                self.assertFalse(Path(self.worker.quantization_staging_cache()).exists())
                # Sibling revision in the shared store is untouched.
                self.assertTrue((other_rev / "config.json").is_file())

    def test_retry_cleans_staging_after_quantized_weights_were_published(self):
        with TemporaryDirectory() as tmp, patch.dict(os.environ, HF_HOME=tmp), \
                patch.object(self.worker, "QUANTIZE_BITS", 8):
            qdir = Path(self.worker.quantized_dir())
            qdir.mkdir(parents=True)
            (qdir / ".complete").touch()
            (qdir / "config.json").write_text("{}")
            (qdir / "model.safetensors").write_bytes(b"q8")
            staging = Path(self.worker.quantization_staging_cache())
            staging.mkdir()
            (staging / "source.safetensors").write_bytes(b"bf16")
            partial = Path(str(qdir) + ".tmp")
            partial.mkdir()
            (partial / "partial.safetensors").touch()
            load = Mock(return_value=(object(), object()))
            with patch.dict(sys.modules, {"mlx_vlm": SimpleNamespace(load=load, stream_generate=Mock())}):
                self.worker.stage_quantized_weights()
                load.side_effect = ValueError("invalid published weights")
                with self.assertRaises(ValueError):
                    self.worker.download()
                self.assertTrue(staging.is_dir())
                self.assertTrue(partial.is_dir())
                load.side_effect = None
                with patch.object(self.worker.shutil, "rmtree", side_effect=PermissionError("busy")):
                    with self.assertRaises(PermissionError):
                        self.worker.download()
                self.assertTrue(staging.is_dir())
                self.assertTrue(partial.is_dir())
                self.worker.download()
                self.assertFalse(staging.exists())
                self.assertFalse(partial.exists())

                partial.symlink_to(qdir, target_is_directory=True)
                staging.write_text("stale entry")
                self.worker.download()
            self.assertFalse(staging.exists())
            self.assertFalse(partial.is_symlink())
            self.assertEqual((qdir / "model.safetensors").read_bytes(), b"q8")
            load.assert_called_with(str(qdir), trust_remote_code=False)
            self.worker.snapshot.assert_not_called()

    def test_interrupted_stream(self):
        self.post("/v1/chat/completions", {"messages": [{"content": "words"}], "stream": True}, True)
        self.assertEqual(self.events, ["closed", "cleared"])

    def test_bad_request(self):
        self.post("/v1/chat/completions", {"max_tokens": 0})
        self.handler.send_error.assert_called_once_with(400)
        self.model.stream_generate.assert_not_called()

    def test_pinned_snapshot_rejects_changed_files(self):
        with TemporaryDirectory() as directory:
            config = Path(directory) / "config.json"
            content = b'{"test":true}'
            config.write_bytes(content)
            download = Mock(return_value=directory)
            modules = {"huggingface_hub": SimpleNamespace(snapshot_download=download)}
            files = {"config.json": {"bytes": len(content), "sha256": sha256(content).hexdigest()}}
            with patch.dict(sys.modules, modules), patch.object(self.worker, "FILES", files):
                self.assertEqual(self.snapshot(local_only=True), directory)
                self.assertEqual(download.call_args.kwargs["allow_patterns"], ["config.json"])
                self.assertTrue(download.call_args.kwargs["local_files_only"])
                config.write_bytes(b'{"test":null}')
                with self.assertRaisesRegex(ValueError, "differs from the pinned release"):
                    self.snapshot(local_only=True)

    def test_pin_image_processor_overrides_conflicting_defaults(self):
        ip = SimpleNamespace(
            min_pixels=65536,
            max_pixels=16777216,
            size={"shortest_edge": 65536, "longest_edge": 16777216},
        )
        processor = SimpleNamespace(image_processor=ip)
        self.model.load.return_value = (SimpleNamespace(config={}), processor)
        with patch.dict(os.environ, ARCHIVE_MODEL_MIN_PIXELS="3136", ARCHIVE_MODEL_MAX_PIXELS="500192"):
            self.post("/read", {"image": base64.b64encode(b"photo").decode(), "prompt": "label"})
        self.assertEqual(ip.min_pixels, 3136)
        self.assertEqual(ip.max_pixels, 500192)
        self.assertEqual(ip.size, {"shortest_edge": 3136, "longest_edge": 500192})

    def test_pin_image_processor_noop_when_unset_and_rejects_invalid(self):
        ip = SimpleNamespace(min_pixels=65536, max_pixels=16777216, size={"shortest_edge": 65536, "longest_edge": 16777216})
        processor = SimpleNamespace(image_processor=ip)
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("ARCHIVE_MODEL_MIN_PIXELS", None)
            os.environ.pop("ARCHIVE_MODEL_MAX_PIXELS", None)
            self.worker.pin_image_processor(processor)
        self.assertEqual(ip.min_pixels, 65536)
        self.assertEqual(ip.max_pixels, 16777216)
        with patch.dict(os.environ, ARCHIVE_MODEL_MIN_PIXELS="3136"):
            os.environ.pop("ARCHIVE_MODEL_MAX_PIXELS", None)
            with self.assertRaises(ValueError):
                self.worker.pin_image_processor(processor)
        with patch.dict(os.environ, ARCHIVE_MODEL_MIN_PIXELS="500192", ARCHIVE_MODEL_MAX_PIXELS="3136"):
            with self.assertRaises(ValueError):
                self.worker.pin_image_processor(processor)


if __name__ == "__main__":
    unittest.main()
