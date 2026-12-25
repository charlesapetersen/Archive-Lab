"""Private mlx-vlm worker for Archive Processor's app-managed local models.

LocalModelSupervisor.swift is the only thing that starts it, one model at a time: the model and its pinned revision
arrive in ARCHIVE_MODEL_REPO and ARCHIVE_MODEL_REVISION, the per-launch secret in ARCHIVE_MODEL_SECRET.

Two requests: POST /read (one image and a prompt, the label reader's) and POST /v1/chat/completions, the subset of the
OpenAI API the app's client for a model on this Mac sends (W49.proc-managed-local-ocr): one user message of text and
data-URL JPEG parts, max_tokens, temperature, repetition_penalty, enable_thinking, and stream (server-sent events).
"""
import base64
from hashlib import file_digest
import hmac
from importlib import import_module
import io
import json
import os
import shutil
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

MODEL = os.environ["ARCHIVE_MODEL_REPO"]
REVISION = os.environ["ARCHIVE_MODEL_REVISION"]
SUBPATH = (os.environ.get("ARCHIVE_MODEL_SUBPATH") or "").strip("/")
FILES = json.loads(os.environ.get("ARCHIVE_MODEL_FILES", "{}"))
QUANTIZE_BITS = int(os.environ.get("ARCHIVE_MODEL_QUANTIZE_BITS") or "0")
MLX_CACHE_LIMIT_BYTES = 128 * 2**20
# The request names its own cap (a label reply is one short JSON object); this bounds what it may ask for.
MAX_TOKENS_CEILING = 8192
# A chat request may carry a page and the page before it, as base64 JPEGs.
MAX_CHAT_BYTES = 40_000_000


def quantized_dir():
    hf_home = os.environ.get("HF_HOME") or os.path.expanduser("~/.cache/huggingface")
    repo_dir = os.path.join(hf_home, "hub", "models--" + MODEL.replace("/", "--"))
    return os.path.join(repo_dir, f"mlx-{QUANTIZE_BITS}bit-{REVISION}")


def quantization_staging_cache():
    return os.path.join(os.path.dirname(quantized_dir()), f"staging-{REVISION}")


def has_quantized_weights(path):
    return (
        os.path.isfile(os.path.join(path, ".complete"))
        and os.path.isfile(os.path.join(path, "config.json"))
        and any(name.endswith(".safetensors") for name in os.listdir(path))
    )


def stage_quantized_weights():
    # Fetch without importing MLX. A retry after publication needs only validation and cleanup.
    if not has_quantized_weights(quantized_dir()):
        cache = quantization_staging_cache()
        if os.path.islink(cache) or not os.path.isdir(cache):
            remove_quantization_path(cache)
        snapshot(cache_dir=cache, verify_files=False)


def download():
    # Check the installed inference software before marking the download complete.
    from mlx_vlm import load, stream_generate  # noqa: F401

    required_module = os.environ.get("ARCHIVE_MODEL_REQUIRED_MODULE")
    if required_module:
        import_module(f"mlx_vlm.models.{required_module}")
    if QUANTIZE_BITS > 0:
        qdir = quantized_dir()
        tmp_dir = qdir + ".tmp"
        staging_cache = quantization_staging_cache()
        if os.path.isdir(qdir) and has_quantized_weights(qdir):
            model, processor = load(qdir, trust_remote_code=False)
            del model, processor
            clean_quantization_staging(tmp_dir, staging_cache)
            return
        model_path = snapshot(local_only=True, cache_dir=staging_cache)
        import mlx.core as mx
        from mlx_vlm import convert

        remove_quantization_path(tmp_dir)
        os.makedirs(os.path.dirname(qdir), exist_ok=True)
        mx.set_cache_limit(MLX_CACHE_LIMIT_BYTES)
        convert(hf_path=model_path, mlx_path=tmp_dir, quantize=True, q_bits=QUANTIZE_BITS, trust_remote_code=False)
        mx.clear_cache()
        # Verify the staged quantized directory loads cleanly before publishing or removing the source cache.
        model, processor = load(tmp_dir, trust_remote_code=False)
        del model, processor
        with open(os.path.join(tmp_dir, ".complete"), "w", encoding="utf-8") as sentinel:
            sentinel.write("ok\n")
        if not has_quantized_weights(tmp_dir):
            shutil.rmtree(tmp_dir, ignore_errors=True)
            raise ValueError("local quantization produced incomplete weights")
        if os.path.exists(qdir):
            shutil.rmtree(qdir)
        os.replace(tmp_dir, qdir)
        clean_quantization_staging(tmp_dir, staging_cache)
        return
    snapshot()


def clean_quantization_staging(tmp_dir, staging_cache):
    # Drop only this revision's temporary files, after its published weights have been validated.
    # A cleanup error fails the install so a retry will finish it before Swift writes the installed marker.
    for directory in (tmp_dir, staging_cache):
        remove_quantization_path(directory)


def remove_quantization_path(path):
    if os.path.isdir(path) and not os.path.islink(path):
        shutil.rmtree(path)
    elif os.path.lexists(path):
        os.unlink(path)


def snapshot(local_only=False, cache_dir=None, verify_files=True):
    from huggingface_hub import snapshot_download

    patterns = list(FILES) or ["*.jinja", "*.json", "*.model", "*.safetensors", "*.txt"]
    if SUBPATH:
        patterns = [f"{SUBPATH}/{p}" for p in patterns]
    if FILES and not local_only:
        from huggingface_hub.constants import HF_HUB_OFFLINE
        if not HF_HUB_OFFLINE:
            from huggingface_hub import get_hf_file_metadata, hf_hub_url
            for filename, expected in zip(patterns, FILES.values()):
                url = hf_hub_url(MODEL, filename, revision=REVISION)
                if get_hf_file_metadata(url, token=False).size != expected["bytes"]:
                    raise ValueError("the remote model file differs in size from the pinned release")
    kwargs = {"revision": REVISION, "token": False, "local_files_only": local_only, "allow_patterns": patterns}
    if cache_dir is not None:
        kwargs["cache_dir"] = cache_dir
    path = snapshot_download(MODEL, **kwargs)
    model_path = os.path.join(path, SUBPATH) if SUBPATH else path
    if verify_files:
        for filename, expected in FILES.items():
            with open(os.path.join(model_path, filename), "rb") as stream:
                if os.fstat(stream.fileno()).st_size != expected["bytes"] or file_digest(stream, "sha256").hexdigest() != expected["sha256"]:
                    raise ValueError("the cached model file differs from the pinned release")
    return model_path


def pin_image_processor(processor):
    """Pin image-processor pixel bounds when ARCHIVE_MODEL_MIN_PIXELS / MAX_PIXELS are set (P26-8)."""
    raw_min = (os.environ.get("ARCHIVE_MODEL_MIN_PIXELS") or "").strip()
    raw_max = (os.environ.get("ARCHIVE_MODEL_MAX_PIXELS") or "").strip()
    if not raw_min and not raw_max:
        return
    if not raw_min or not raw_max:
        raise ValueError("ARCHIVE_MODEL_MIN_PIXELS and ARCHIVE_MODEL_MAX_PIXELS must both be set")
    min_pixels = int(raw_min)
    max_pixels = int(raw_max)
    if min_pixels <= 0 or max_pixels < min_pixels:
        raise ValueError(f"invalid pixel bounds: min={min_pixels}, max={max_pixels}")
    ip = getattr(processor, "image_processor", None)
    if ip is None:
        return
    if hasattr(ip, "min_pixels"):
        ip.min_pixels = min_pixels
    if hasattr(ip, "max_pixels"):
        ip.max_pixels = max_pixels
    size = getattr(ip, "size", None)
    if isinstance(size, dict):
        size["shortest_edge"] = min_pixels
        size["longest_edge"] = max_pixels
    elif hasattr(ip, "size"):
        ip.size = {"shortest_edge": min_pixels, "longest_edge": max_pixels}


def serve(secret):
    # No SIGTERM handler: the supervisor's stop at app quit relies on SIGTERM's default action (and stdin closing).
    # The parent keeps stdin open. EOF lets an idle worker exit cleanly and bounds
    # the lifetime of a worker still loading or generating after a forced quit.
    parent_gone = threading.Event()
    stopped = threading.Event()

    def watch_parent():
        sys.stdin.buffer.read(1)
        parent_gone.set()
        if not stopped.wait(2):
            os._exit(0)

    threading.Thread(target=watch_parent, daemon=True).start()

    import mlx.core as mx
    from mlx_vlm import load, stream_generate
    from mlx_vlm.prompt_utils import apply_chat_template
    from PIL import Image

    # Reusable buffers only. Weights and the current request's attention
    # cache are live allocations. Never truncate prompt context to meet this cap.
    mx.set_cache_limit(MLX_CACHE_LIMIT_BYTES)
    if QUANTIZE_BITS > 0:
        local_path = quantized_dir()
        if not (os.path.isdir(local_path) and has_quantized_weights(local_path)):
            raise FileNotFoundError(f"quantized weights missing at {local_path}")
        model, processor = load(local_path, trust_remote_code=False)
    else:
        local_path = snapshot(local_only=True)
        model, processor = load(local_path, trust_remote_code=False) if FILES else load(local_path)
    pin_image_processor(processor)

    def chat_inputs(data):
        """The prompt text (or structured messages when a system role is present) and images, in order."""
        messages = data.get("messages") or []
        has_system = any((m.get("role") == "system") for m in messages if isinstance(m, dict))
        texts, structured, images = [], [], []
        for message in messages:
            role = message.get("role") or "user"
            content = message.get("content")
            msg_texts = []
            for part in [{"type": "text", "text": content}] if isinstance(content, str) else content or []:
                if part.get("type") == "text":
                    piece = part.get("text") or ""
                    texts.append(piece)
                    msg_texts.append(piece)
                elif part.get("type") == "image_url":
                    field = part.get("image_url")
                    url = field.get("url") if isinstance(field, dict) else field
                    if not isinstance(url, str) or not url.startswith("data:") or "," not in url:
                        raise ValueError("images must be data URLs")
                    raw = base64.b64decode(url.split(",", 1)[1], validate=True)
                    with Image.open(io.BytesIO(raw)) as photo:
                        images.append(photo.convert("RGB"))
            if has_system:
                structured.append({"role": role, "content": "\n".join(msg_texts)})
        return (structured if has_system else "\n".join(texts)), images

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            try:
                self.handle_post()
            finally:
                # The generator, request body and images are out of scope. The
                # library's normal cleanup runs earlier, and a disconnected
                # repetition stream can skip it altogether.
                mx.clear_cache()

        def handle_post(self):
            if self.path not in ("/read", "/v1/chat/completions") or not hmac.compare_digest(
                self.headers.get("Authorization", ""), secret
            ):
                self.send_error(403)
                return
            if self.path == "/v1/chat/completions":
                self.chat()
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 6_000_000:
                    self.send_error(413)
                    return
                data = json.loads(self.rfile.read(size))
                max_tokens = int(data.get("max_tokens", 640))
                if not 0 < max_tokens <= MAX_TOKENS_CEILING:
                    self.send_error(400)
                    return
                with Image.open(io.BytesIO(base64.b64decode(data["image"], validate=True))) as photo:
                    prompt = data["prompt"]
                    del data
                    chat = apply_chat_template(processor, model.config, prompt, num_images=1)
                    parts, tokens = [], 0
                    for part in stream_generate(
                        model, processor, chat, image=[photo.convert("RGB")],
                        max_tokens=max_tokens, temperature=0.0,
                    ):
                        parts.append(part.text)
                        tokens = part.generation_tokens
                body = json.dumps({"text": "".join(parts) if tokens < max_tokens else ""}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception:
                self.send_error(500)

        def chat(self):
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= MAX_CHAT_BYTES:
                    self.send_error(413)
                    return
                data = json.loads(self.rfile.read(size))
                max_tokens = int(data.get("max_tokens", 4096))
                penalty = data.get("repetition_penalty")
                if not 0 < max_tokens <= MAX_TOKENS_CEILING or (
                    penalty is not None and not 1 <= float(penalty) <= 2
                ):
                    self.send_error(400)
                    return
                prompt, images = chat_inputs(data)
                stream = data.get("stream") is True
                options = {"max_tokens": max_tokens, "temperature": float(data.get("temperature", 0.0))}
                if penalty is not None:
                    options["repetition_penalty"] = float(penalty)
            except (ValueError, KeyError, TypeError, OSError, AttributeError):
                self.send_error(400)
                return
            started = False
            try:
                thinking = data.get("enable_thinking") is True
                del data
                chat = apply_chat_template(processor, model.config, prompt, num_images=len(images),
                                           enable_thinking=thinking)
                if stream:
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.end_headers()
                    started = True
                parts, tokens = [], 0
                for part in stream_generate(model, processor, chat, image=images or None, **options):
                    tokens = part.generation_tokens
                    if stream and part.text:
                        self.event({"choices": [{"index": 0, "delta": {"content": part.text}, "finish_reason": None}]})
                    parts.append(part.text)
                finish = "length" if tokens >= max_tokens else "stop"
                answer = "".join(parts)
                usage = {"completion_tokens": tokens}
                if stream:
                    self.event({"choices": [{"index": 0, "delta": {}, "finish_reason": finish}], "usage": usage})
                    self.wfile.write(b"data: [DONE]\n\n")
                    self.wfile.flush()
                    return
                body = json.dumps({"choices": [{"index": 0, "finish_reason": finish,
                                                "message": {"role": "assistant", "content": answer}}],
                                   "usage": usage}).encode()
                started = True
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                # The app closed the stream (a reply that started repeating itself): stop generating.
                pass
            except Exception:
                try:
                    if not started:
                        self.send_error(500)
                    elif stream:
                        self.event({"error": {"message": "The model failed while answering"}})
                except OSError:
                    pass

        def event(self, payload):
            self.wfile.write(b"data: " + json.dumps(payload).encode() + b"\n\n")
            self.wfile.flush()

        def log_message(self, *_):
            pass

    class Server(HTTPServer):
        def get_request(self):
            connection, address = super().get_request()
            connection.settimeout(15)
            return connection, address

    # The OS assigns an unused port. Only this app knows the per-launch secret.
    with Server(("127.0.0.1", 0), Handler) as server:
        print(f"ARCHIVE_MODEL_PORT {server.server_port}", flush=True)
        server.timeout = 0.25
        while not parent_gone.is_set():
            server.handle_request()
    stopped.set()


if __name__ == "__main__":
    if sys.argv[1] == "download":
        download()
    elif sys.argv[1] == "stage":
        stage_quantized_weights()
    elif sys.argv[1] == "serve":
        serve(os.environ.pop("ARCHIVE_MODEL_SECRET"))
