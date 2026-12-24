"""Answer a W49 metadata pack through Colab's built-in Gemini (`google.colab.ai`), in the owner's browser session.

`run_w49_metadata.ipynb` drives this file; both travel in the pack's `upload/` folder. Replies are saved to Drive in
small files as they arrive, and a restart asks only what has no saved reply, so a disconnect costs at most a minute.
Colab's model token can only be fetched by the notebook's own thread, so the workers never touch it.
"""

from __future__ import annotations

from collections import Counter, deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import time
import zipfile

JSON_ONLY = "\nIMPORTANT: Reply with ONE valid JSON object only, no markdown prose."
WORKERS = 4
SAVE_COUNT, SAVE_SECONDS = 50, 45
PAUSES = (30, 60, 120, 240, 300, 300)   # waits while Colab reports a limit; after the last, stop and say so
MAX_TRIES = 3
MAX_FAILED_IN_A_ROW = 12
REQUEST_SECONDS = 180


def pick_model(offered: list[str], patterns: list[str]) -> str | None:
    """The first wanted model on offer: the model itself or a numbered revision, never a preview or a Lite."""
    for pattern in patterns:
        matches = [m for m in offered if re.fullmatch(pattern, m.split("/")[-1])]
        if matches:
            return min(matches, key=lambda m: (len(m), m))
    return None


def has_text(text) -> bool:
    return isinstance(text, str) and bool(text.strip())


def readable(text: str | None) -> bool:
    body = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S).strip()
    if body.startswith("```"):
        body = "\n".join(body.splitlines()[1:-1])
    try:
        return isinstance(json.loads(body), dict)
    except ValueError:
        return False


def failure_kind(exc: Exception) -> str:
    code, words = getattr(exc, "status_code", None), str(exc).lower()
    if code == 401 or "unauthenticated" in words or "invalid api key" in words:
        return "sign-in"
    if code == 429 or any(w in words for w in ("resource_exhausted", "quota", "rate limit", "too many requests")):
        return "limit"
    return "other"


class Run:
    def __init__(self, pack: str | Path, results: str | Path, ai, *, sleep=time.sleep, workers: int = WORKERS):
        self.pack, self.results, self.ai, self.sleep, self.workers = Path(pack), Path(results), ai, sleep, workers
        self.results.mkdir(parents=True, exist_ok=True)
        self.manifest = json.loads((self.pack / "manifest.json").read_text(encoding="utf-8"))
        self.requests: dict[str, dict] = {}
        for shard in self.manifest["shards"]:
            path = self.pack / shard["file"]
            data = path.read_bytes() if path.exists() else b""
            if hashlib.sha256(data).hexdigest() != shard["sha256"]:
                raise SystemExit(f"{shard['file']} did not upload completely. Upload it again, then rerun this cell.")
            for line in gzip.decompress(data).decode("utf-8").split("\n"):
                if line:
                    row = json.loads(line)
                    self.requests[row["segment_id"]] = row
        if len(self.requests) != self.manifest["exported"]:
            raise SystemExit(f"{len(self.requests)} requests found, {self.manifest['exported']} expected.")
        self.saved = self._read_saved()
        self.model = self._pin_model()
        self._connect()
        self._part = 0
        self._stamp = f"{time.strftime('%Y%m%d-%H%M%S')}-{time.time_ns() % 10**6:06d}"
        print(f"{len(self.requests):,} requests, {len(self.saved):,} already answered. Model: {self.model}")

    def _read_saved(self) -> set[str]:
        saved = set()
        for path in sorted(self.results.glob("replies-*.jsonl")):
            for line in path.read_text(encoding="utf-8", errors="replace").split("\n"):
                try:
                    rec = json.loads(line)
                except ValueError:   # blank, or cut off by a disconnect: that request is asked again
                    continue
                request = self.requests.get(rec["segment_id"])
                if request and has_text(rec.get("text")) and rec["request_sha256"] == request["request_sha256"]:
                    saved.add(rec["segment_id"])
        return saved

    def _pin_model(self) -> str:
        """One model answers the whole pack, across every restart."""
        path = self.results / "run.json"
        offered = [str(m) for m in self.ai.list_models()]
        if path.exists():
            model = json.loads(path.read_text(encoding="utf-8"))["model"]
            if model not in offered:
                raise SystemExit(f"Stop here and tell Claude: this run began on {model}, and Colab now offers "
                                 f"only {offered}.")
            return model
        model = pick_model(offered, self.manifest["models"])
        if model is None:
            raise SystemExit(f"Stop here and tell Claude: none of the approved models is offered. Colab offers "
                             f"{offered}.")
        partial = path.with_suffix(".partial")
        partial.write_text(json.dumps({"pack": self.manifest["pack"], "model": model, "offered": offered,
                                       "started": time.strftime("%Y-%m-%dT%H:%M:%S%z")}, indent=1), encoding="utf-8")
        partial.rename(path)
        return model

    def _connect(self) -> None:
        """Main thread only: Colab hands its model token to nothing else."""
        self.client = self.ai._OpenAI(base_url=f"{self.ai._get_model_proxy_host()}/models/openapi",
                                      api_key=self.ai._get_model_proxy_token(),
                                      timeout=REQUEST_SECONDS, max_retries=0)

    def _ask(self, client, prompt: str) -> dict:
        started = time.time()
        reply = client.chat.completions.create(model=self.model, messages=[{"role": "user", "content": prompt}])
        choice, usage = reply.choices[0], getattr(reply, "usage", None)
        return {"text": choice.message.content, "finish": choice.finish_reason,
                "model": getattr(reply, "model", None) or self.model, "seconds": round(time.time() - started, 2),
                "tokens": [getattr(usage, "prompt_tokens", None), getattr(usage, "completion_tokens", None)]}

    def _answer(self, client, request: dict) -> dict:
        answer = self._ask(client, request["prompt"])
        if not readable(answer["text"]):
            second = self._ask(client, request["prompt"] + JSON_ONLY)
            if readable(second["text"]) or not has_text(answer["text"]):
                answer = {**second, "json_retry": True}
        return answer

    def _save(self, records: list[dict]) -> None:
        """A new file each time, renamed into place, so an earlier reply is never at risk."""
        if not records:
            return
        path = self.results / f"replies-{self._stamp}-{self._part:04d}.jsonl"
        partial = path.with_suffix(".partial")
        with partial.open("w", encoding="utf-8", errors="replace") as out:
            out.write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records))
            out.flush()
            os.fsync(out.fileno())
        partial.rename(path)
        self._part += 1
        self.saved.update(r["segment_id"] for r in records if has_text(r.get("text")))
        records.clear()

    def ask_all(self, ids: list[str]) -> dict:
        todo = deque(i for i in ids if i not in self.saved)
        total, begun = len(todo), time.time()
        counts, tries, buffer = Counter(), Counter(), []
        pauses = failed_in_a_row = 0
        workers, last_save, stopped = self.workers, time.time(), None
        running: dict = {}
        with ThreadPoolExecutor(self.workers) as pool:
            try:
                while running or (todo and not stopped):
                    while todo and not stopped and len(running) < workers:
                        seg_id = todo.popleft()
                        running[pool.submit(self._answer, self.client, self.requests[seg_id])] = (seg_id, self.client)
                    limited = signed_out = False
                    for future in wait(running, return_when=FIRST_COMPLETED, timeout=30).done:
                        seg_id, client = running.pop(future)
                        record = {"segment_id": seg_id, "request_sha256": self.requests[seg_id]["request_sha256"]}
                        try:
                            record.update(future.result())
                            if not has_text(record["text"]):
                                raise RuntimeError(f"empty reply ({record['finish']})")
                        except Exception as exc:
                            kind = failure_kind(exc)
                            limited |= kind == "limit"
                            signed_out |= kind == "sign-in" and client is self.client
                            tries[seg_id] += kind == "other"   # a limit or an expired sign-in is not the request's fault
                            failed_in_a_row += kind != "limit"
                            if tries[seg_id] < MAX_TRIES:
                                todo.append(seg_id)
                            else:
                                counts["failed"] += 1
                                buffer.append({**record, "model": self.model, "text": None,
                                               "error": f"{type(exc).__name__}: {exc}"[:500]})
                            if failed_in_a_row >= MAX_FAILED_IN_A_ROW:
                                stopped = f"{failed_in_a_row} requests in a row failed. Last error: {exc}"[:600]
                            continue
                        pauses = failed_in_a_row = 0
                        counts["answered"] += 1
                        counts["unreadable"] += not readable(record["text"])
                        buffer.append(record)
                        if counts["answered"] % 100 == 0:
                            rate = counts["answered"] / (time.time() - begun)
                            print(f"{time.strftime('%H:%M')}  {counts['answered']:,} of {total:,} answered; "
                                  f"about {len(todo) / rate / 3600:.1f} hours left")
                    if len(buffer) >= SAVE_COUNT or time.time() - last_save >= SAVE_SECONDS:
                        self._save(buffer)
                        last_save = time.time()
                    if signed_out and not stopped:
                        os.environ.pop("MODEL_PROXY_API_KEY", None)
                        self._connect()
                    if limited and not stopped:
                        self._save(buffer)
                        if pauses == len(PAUSES):
                            stopped = "Colab's usage limit was reached. Run the notebook again later."
                        else:
                            workers = max(1, workers // 2)
                            print(f"{time.strftime('%H:%M')}  Colab asked for a pause; waiting {PAUSES[pauses]} seconds")
                            self.sleep(PAUSES[pauses])
                            pauses += 1
            finally:   # also reached when the owner presses stop
                self._save(buffer)
        left = sum(i not in self.saved for i in ids)
        print(f"Answered {counts['answered']:,} now; {left:,} of {len(ids):,} still to answer.")
        if stopped:
            print("STOPPED:", stopped)
        return {**counts, "left": left, "stopped": stopped, "seconds": round(time.time() - begun, 1)}

    def first_batch(self) -> dict:
        result = self.ask_all(self.manifest["pilot"])
        if result.get("answered") and not result["left"]:
            hours = result["seconds"] / result["answered"] * (len(self.requests) - len(self.saved)) / 3600
            print(f"First batch finished. At this speed the rest would take about {hours:.0f} hours.")
        return result

    def everything(self) -> dict:
        return self.ask_all(list(self.requests))

    def bundle(self) -> Path:
        path = self.results / f"{self.manifest['pack']}-results.zip"
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
            for name in [self.results / "run.json", *sorted(self.results.glob("replies-*.jsonl"))]:
                archive.write(name, name.name)
        print(f"{len(self.saved):,} of {len(self.requests):,} answers are in {path.name}")
        return path
