"""W49.colab-corpus-convert-full Stage 3b: split long tag runs and new-material folders into documents (§9.14).

Targets are the manifest's `split` long runs (main corpus, over 20 pages, reviewed as several documents) and the
folders under `New Conversions To Review/`. One-page files are judged in the bench's windows: 7 photographs, stride 3,
so every gap is judged twice (`method_window.windows`), with the frozen c3 prompt, 1,600 px images from the Sherlock
kit and Stage 2's OCR text. P(new) is the mean of the judgements (`method_window.combine`). A file that already has
several pages is a document of its own and ends the strip of one-page files around it.

Many Cold Storage folders are a second copy of a folder in `JPEGS/`. A page with the same file name and the same text
as a page of an earlier strip takes that strip's answer for the gap, so a copied folder costs no calls.

Only $0 subscription routes are called (`agy`, never more than two at once). Everything is read-only except
`stage3/segmentation.sqlite`, which holds each window's reply and, once every window of a target is answered, the
target's groups in `splits`, the table `phase2_metadata.py build` reads.

    python3 phase2_segment.py plan    [--state STAGE1] [--stage2 STAGE2] [--kit KIT] [--out STAGE3]
    python3 phase2_segment.py run     [--limit WINDOWS] [--kind KIND] [--models A,B,C] [--concurrency 1|2]
    python3 phase2_segment.py import  --results DIR   # windows answered on Sherlock (`*.jsonl`)
    python3 phase2_segment.py summary [--out STAGE3]
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import closing
from dataclasses import dataclass, field
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import agy_ephemeral  # noqa: E402
from inventory import private_destination  # noqa: E402
from phase2_metadata import (  # noqa: E402
    DEFAULT_KIT, DEFAULT_STAGE1, DEFAULT_STAGE2, DEFAULT_STAGE3, _drain_requested, _is_quota_error,
    _parse_reset_seconds, _touch_heartbeat, load_kit_doc_pages,
)

SPLIT_RUN, NEW_FOLDER = "split-long-run", "new-material-folder"
# §9.4's order (Helium, then Hydrogen), then the subscription's separate Claude pool, below the model ceiling.
MODELS = ("gemini-helium-low", "gemini-4-hydrogen-low", "claude-sonnet-5-5-low")
IMAGE_PX = 1600
MAX_WORKERS = 2          # §9.14: agy's seven-image calls run at most two at a time
ATTEMPTS = 3
TWIN_F1 = 0.7            # word overlap that makes a same-named page the same page
TWIN_WORDS = 8
TWIN_SHARE = 0.8         # and this share of two strips' same-named pages must agree before one stands for the other
TWIN_PAGES = 3
DEFAULT_PAUSE_S = 3600   # a quota refusal that names no reset time

SCHEMA = """
CREATE TABLE IF NOT EXISTS windows (
    window_key TEXT PRIMARY KEY,
    model TEXT NOT NULL,
    status TEXT NOT NULL,
    attempts INTEGER NOT NULL,
    answer_json TEXT,
    raw_reply TEXT,
    error TEXT,
    wall_seconds REAL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS splits (
    kind TEXT NOT NULL,
    target_key TEXT NOT NULL,
    status TEXT NOT NULL,
    groups_json TEXT NOT NULL,
    detail_json TEXT NOT NULL,
    updated_at REAL NOT NULL,
    PRIMARY KEY (kind, target_key)
);
"""


@dataclass
class Page:
    uuid: str
    sha: str
    stem: str


@dataclass
class Strip:
    """Consecutive one-page files of one target."""
    key: str
    pages: list[Page]
    twins: dict[int, tuple["Strip", int]] = field(default_factory=dict)   # page index -> the earlier strip's page

    def borrowed(self, i: int) -> tuple["Strip", int] | None:
        """The earlier strip's gap that answers gap i|i+1, when both pages are its neighbours there."""
        left, right = self.twins.get(i), self.twins.get(i + 1)
        if left and right and left[0] is right[0] and right[1] == left[1] + 1:
            return left
        return None


@dataclass
class Target:
    kind: str
    key: str
    units: list[Strip | str]      # a strip, or the UUID of a file that is a document of its own


def natural(path: str) -> list:
    return [(0, int(x), "") if x.isdecimal() else (1, 0, x.lower()) for x in re.split(r"(\d+)", path) if x]


def load_targets(manifest: dict, doc_pages: dict[str, list[tuple[int, str]]]) -> list[Target]:
    members: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for e in manifest["entries"]:
        if e["action"] not in ("convert-pdf", "convert-image"):
            continue
        if e.get("newMaterial"):
            members[NEW_FOLDER, str(Path(e["derivedRelativePath"]).parent)].append(e)
        elif (e.get("logicalRun") or {}).get("decision") == "split":
            members[SPLIT_RUN, e["logicalRun"]["id"]].append(e)
    targets = []
    for (kind, key), entries in sorted(members.items(), key=lambda kv: (kv[0][0] != SPLIT_RUN, kv[0][1])):
        entries.sort(key=lambda e: (natural(e["derivedRelativePath"]), e["derivedRelativePath"]))
        units: list[Strip | str] = []
        for e in entries:
            pages = doc_pages.get(e["documentUUID"], [])
            if not pages:
                raise ValueError(f"{e['derivedRelativePath']}: the kit has no page of this file")
            if len(pages) != 1 or pages[0][0] != 0:
                units.append(e["documentUUID"])
                continue
            if not units or isinstance(units[-1], str):
                units.append(Strip(f"{kind}:{key}#{len(units)}", []))
            units[-1].pages.append(Page(e["documentUUID"], pages[0][1], Path(e["derivedRelativePath"]).stem))
        targets.append(Target(kind, key, units))
    return targets


def words(text: str) -> Counter:
    return Counter(re.findall(r"\w+", text.lower()))


def same_text(a: Counter, b: Counter) -> bool:
    na, nb = sum(a.values()), sum(b.values())
    if min(na, nb) < TWIN_WORDS:
        return False
    return 2 * sum((a & b).values()) / (na + nb) >= TWIN_F1


def link_twins(targets: list[Target], text) -> int:
    """Point pages of copied folders at the earlier strip's page. Longer strips are the originals. Camera names repeat
    between unrelated folders, so two strips count as copies only when most of their same-named pages agree. A page
    with too little text to compare counts as the same only between two neighbours that are, and only when neither copy has text."""
    strips = [u for t in targets for u in t.units if isinstance(u, Strip)]
    strips.sort(key=lambda s: -len(s.pages))
    by_stem: dict[str, list[tuple[Strip, int]]] = defaultdict(list)
    linked = 0
    for strip in strips:
        matches: dict[str, dict[int, tuple[Strip, int]]] = defaultdict(dict)
        compared: Counter = Counter()
        for i, page in enumerate(strip.pages):
            mine = words(text(page.sha)) if page.stem in by_stem else Counter()
            for other, j in by_stem.get(page.stem, ()):
                theirs = words(text(other.pages[j].sha))
                same = other.pages[j].sha == page.sha
                if same or min(sum(mine.values()), sum(theirs.values())) >= TWIN_WORDS:
                    compared[other.key] += 1
                    if same or same_text(mine, theirs):
                        matches[other.key].setdefault(i, (other, j))
        for key, found in sorted(matches.items(), key=lambda kv: -len(kv[1])):
            if len(found) >= max(TWIN_PAGES, TWIN_SHARE * compared[key]):
                for i, source in found.items():
                    strip.twins.setdefault(i, source)
        for i, page in enumerate(strip.pages):
            left, right = strip.twins.get(i - 1), strip.twins.get(i + 1)
            if i in strip.twins or not left or not right or left[0] is not right[0] or right[1] != left[1] + 2:
                continue
            other, j = left[0], left[1] + 1
            blank = max(sum(words(text(p.sha)).values()) for p in (page, other.pages[j])) < TWIN_WORDS
            if other.pages[j].stem == page.stem and blank:
                strip.twins[i] = (other, j)
        linked += len(strip.twins)
        for i, page in enumerate(strip.pages):
            if i not in strip.twins:
                by_stem[page.stem].append((strip, i))
    return linked


class Reader:
    """Stage 2 text and the kit's upright page images, both read-only."""

    def __init__(self, stage2: Path, kit: Path):
        self.ocr = sqlite3.connect((stage2 / "ocr.sqlite").resolve().as_uri() + "?mode=ro", uri=True, check_same_thread=False)
        self.kit = kit
        self.members: dict[str, tuple[str, int, int]] = {}
        self.cache: dict[str, str] = {}
        for rows in sorted(kit.glob("pages-*.jsonl")):
            offset, shard = 0, rows.with_suffix(".tar").name
            with rows.open(encoding="utf-8") as handle:
                for line in handle:
                    row = json.loads(line)
                    sha = row.get("packedSHA256")
                    # A row can name an image packed in an earlier shard; it takes no room in this one.
                    if not sha or sha in self.members or row["shard"] != shard:
                        continue
                    self.members[sha] = (shard, offset, row["bytes"])
                    offset += 512 + (row["bytes"] + 511) // 512 * 512

    def text(self, sha: str) -> str:
        if sha not in self.cache:
            row = self.ocr.execute("SELECT primary_text, checker_text FROM pages WHERE packed_sha256=?",
                                   (sha,)).fetchone()
            self.cache[sha] = next((t for t in row or () if t and t.strip()), "")
        return self.cache[sha]

    def image(self, sha: str) -> bytes:
        """The kit JPEG, found by its place in the shard and checked against its name."""
        shard, offset, size = self.members[sha]
        with (self.kit / shard).open("rb") as tar:
            tar.seek(offset + 512)
            raw = tar.read(size)
        if hashlib.sha256(raw).hexdigest() != sha:
            raise ValueError(f"{shard}: page {sha[:12]} is not at its recorded place")
        return raw


def window_image(raw: bytes) -> bytes:
    from PIL import Image
    with Image.open(io.BytesIO(raw)) as image:
        image = image.convert("RGB")
        image.thumbnail((IMAGE_PX, IMAGE_PX), Image.Resampling.LANCZOS)
        out = io.BytesIO()
        image.save(out, "JPEG", quality=92)
    return out.getvalue()


def build_prompt(strip: Strip, a: int, b: int, text) -> str:
    """The frozen c3 request (method_window_cues + seg_magazine_c3_refit) for files the model opens itself."""
    import method_window as W
    import method_window_cues as cues
    from seg_magazine_c3_refit import c3_prompt
    nums = list(range(a + 1, b + 1))
    shim = SimpleNamespace(text=lambda i: text(strip.pages[i].sha))
    prompt = c3_prompt(cues.prompt_template("claude").format(
        k=len(nums),
        files="\n".join(f"- {W.fname(n)}  (page {n})" for n in nums),
        texts="\n".join(f"--- page {n} ---\n{W.page_text(shim, n - 1)}" for n in nums),
        gaps=", ".join(f"[{n}, {n + 1}]" for n in nums[:-1]),
        max_text=W.MAX_TEXT,
        pages=", ".join(map(str, nums)),
    ))
    return prompt + "\nUse only the listed files."


def window_key(prompt: str, shas: list[str]) -> str:
    return hashlib.sha256(json.dumps([IMAGE_PX, prompt, shas]).encode()).hexdigest()


def needed_windows(strip: Strip) -> list[tuple[int, int]]:
    """The bench's windows, less those whose every gap is borrowed from an earlier strip."""
    import method_window as W
    return [(a, b) for a, b in W.windows(len(strip.pages))
            if any(strip.borrowed(i) is None for i in range(a, b - 1))]


def call_agy(prompt: str, directory: Path, files: list[Path], model: str, *, cleaner=None) -> str:
    """One window through the signed-in Antigravity CLI. The reply counts only if the model opened every image."""
    cmd = agy_ephemeral.with_log_null([
        "agy", "-p", prompt, "--model", model, "--mode", "plan", "--sandbox",
        "--output-format", "stream-json", "--print-timeout", "240s",
    ])
    stdout = ""
    try:
        res = subprocess.run(cmd, cwd=directory, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=270)
        stdout = res.stdout or ""
    except subprocess.TimeoutExpired as exc:
        stdout = agy_ephemeral.extract_timeout_stdout(exc)
        raise RuntimeError("timeout") from None
    finally:
        agy_ephemeral.record_or_clean(stdout, cleaner=cleaner)
    events = []
    for line in stdout.splitlines():
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    result = next((e["result"] for e in reversed(events) if e.get("event") == "result"), {})
    if res.returncode or result.get("status") != "SUCCESS":
        raise RuntimeError(str(result.get("error") or res.stderr.strip() or f"rc={res.returncode}")[:400])
    if next((e["init"].get("model") for e in events if "init" in e), None) != model:
        raise RuntimeError("agy did not acknowledge the requested model")
    opened = set()
    for event in events:
        step = event.get("step_update", {})
        params = step.get("tool_info", {}).get("parameters", {})
        path = params.get("Path") or params.get("path") or params.get("AbsolutePath")
        if (step.get("state") == "DONE" and step.get("step_type") == "tool" and path
                and step.get("tool_name") in ("read_file", "view_file")):
            opened.add((directory / path).resolve())
    if missing := {f.resolve() for f in files} - opened:
        raise RuntimeError(f"{len(missing)} of {len(files)} images were not opened")
    return result.get("response") or ""


def combine(strip: Strip, answers: dict[tuple[int, int], dict], done: dict[str, dict]) -> dict:
    """Per gap P(new) and per page kind: the strip's own windows, or the earlier strip's answer where borrowed."""
    n = len(strip.pages)
    votes: list[list[float]] = [[] for _ in range(max(0, n - 1))]
    kinds: list[list[str]] = [[] for _ in range(n)]
    for (a, b), answer in answers.items():
        for i in range(a, b):
            kinds[i].append(answer["pages"][str(i + 1)])
        for i in range(a, b - 1):
            gap = answer["boundaries"][str(i + 1)]
            votes[i].append(gap["confidence"] if gap["decision"] == "new" else 1 - gap["confidence"])
    label: list[str | None] = []
    for i, seen in enumerate(kinds):
        # A page's kind comes from the strip that answered its gaps, so a copied folder splits like its original.
        near = [strip.borrowed(g) for g in (i - 1, i) if 0 <= g < n - 1]
        if near and all(near):
            other, j = strip.twins[i]
            label.append(done[other.key]["labels"][j])
            continue
        count = Counter(seen)
        best = max(("box", "folder"), key=lambda k: count[k])
        label.append(best if count[best] > count["document"] else None)
    gaps = []
    for i in range(n - 1):
        if source := strip.borrowed(i):
            other, j = source
            gaps.append({**done[other.key]["gaps"][j], "borrowed": True})
            continue
        p = sum(votes[i]) / len(votes[i])
        gaps.append({"pNew": round(p, 4), "judged": len(votes[i]), "agree": len({v >= 0.5 for v in votes[i]}) == 1})
    return {"gaps": gaps, "labels": label}


def group_target(target: Target, done: dict[str, dict]) -> tuple[list[list[str]], dict]:
    """The target's documents, in order, and what a reviewer needs: label photos and the least certain gaps."""
    groups: list[list[str]] = []
    labels: dict[str, str] = {}
    gaps_out = []
    for unit in target.units:
        if isinstance(unit, str):
            groups.append([unit])
            continue
        answer = done[unit.key]
        for i, page in enumerate(unit.pages):
            if answer["labels"][i]:
                labels[page.uuid] = answer["labels"][i]
            if i:
                gap = answer["gaps"][i - 1]
                new = gap["pNew"] >= 0.5 or bool(answer["labels"][i] or answer["labels"][i - 1])
                gaps_out.append({"before": unit.pages[i - 1].uuid, "after": page.uuid, "new": new, **gap})
            if not i or new:
                groups.append([])
            groups[-1].append(page.uuid)
    wanted = [u for unit in target.units for u in ([unit] if isinstance(unit, str) else [p.uuid for p in unit.pages])]
    if [u for g in groups for u in g] != wanted or len(set(wanted)) != len(wanted):
        raise RuntimeError(f"{target.kind} {target.key}: the groups are not an exact partition")
    return groups, {"labels": labels, "gaps": gaps_out}


def open_db(stage3: Path) -> sqlite3.Connection:
    stage3.mkdir(mode=0o700, parents=True, exist_ok=True)
    conn = sqlite3.connect(stage3 / "segmentation.sqlite", timeout=60)
    os.chmod(stage3 / "segmentation.sqlite", 0o600)
    conn.executescript(SCHEMA)
    return conn


def finish_ready(conn: sqlite3.Connection, targets: list[Target], answers_for) -> int:
    """Write `splits` for every target whose windows, and its originals' windows, are all answered. The table is
    rebuilt each time, so a target whose text or files changed since does not keep its old groups."""
    done: dict[str, dict] = {}
    strips = [u for t in targets for u in t.units if isinstance(u, Strip)]
    for strip in sorted(strips, key=lambda s: -len(s.pages)):       # originals before their copies, as link_twins
        sources = {strip.borrowed(i)[0].key for i in range(len(strip.pages) - 1) if strip.borrowed(i)}
        answers = answers_for(strip)
        if answers is not None and sources <= done.keys():
            done[strip.key] = combine(strip, answers, done)
    count = 0
    conn.execute("DELETE FROM splits")
    for t in targets:
        if all(isinstance(u, str) or u.key in done for u in t.units):
            groups, detail = group_target(t, done)
            conn.execute("INSERT OR REPLACE INTO splits VALUES (?,?,'ok',?,?,?)",
                         (t.kind, t.key, json.dumps(groups), json.dumps(detail), time.time()))
            count += 1
    conn.commit()
    return count


# A window already answered keeps its answer, whichever route gets there second.
SAVE_WINDOW = """
INSERT INTO windows VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT (window_key) DO UPDATE SET
    model=excluded.model, status=excluded.status, attempts=excluded.attempts, answer_json=excluded.answer_json,
    raw_reply=excluded.raw_reply, error=excluded.error, wall_seconds=excluded.wall_seconds, updated_at=excluded.updated_at
WHERE windows.status!='ok'
"""


def family(model: str) -> str:
    return "gemini" if model.startswith("gemini") else "other"


class Session:
    def __init__(self, state: Path, stage2: Path, kit: Path, stage3: Path):
        self.reader = Reader(stage2, kit)
        manifest = json.loads((state / "phase2-manifest.json").read_bytes())
        self.targets = load_targets(manifest, load_kit_doc_pages(kit))
        self.linked = link_twins(self.targets, self.reader.text)
        self.conn = open_db(stage3)
        self.lock_path = stage3 / "segmentation.lock"
        self.ok = self.answered()
        self.keys: dict[tuple[str, int, int], str] = {}

    def answered(self) -> dict[str, dict]:
        return {k: json.loads(a) for k, a in self.conn.execute(
            "SELECT window_key, answer_json FROM windows WHERE status='ok'")}

    def job(self, strip: Strip, a: int, b: int) -> tuple[str, str]:
        prompt = build_prompt(strip, a, b, self.reader.text)
        key = window_key(prompt, [p.sha for p in strip.pages[a:b]])
        self.keys[strip.key, a, b] = key
        return key, prompt

    def answers_for(self, strip: Strip) -> dict | None:
        out = {}
        for a, b in needed_windows(strip):
            key = self.keys.get((strip.key, a, b)) or self.job(strip, a, b)[0]
            if key not in self.ok:
                return None
            out[a, b] = self.ok[key]
        return out

    def pending(self, kind: str | None = None) -> list[tuple[Strip, int, int]]:
        """Unanswered windows in target order. A copy's originals come first, so finishing a target is contiguous."""
        jobs, seen, keys = [], set(), set(self.ok)

        def add(strip: Strip) -> None:
            if strip.key in seen:
                return
            seen.add(strip.key)
            for i in range(len(strip.pages) - 1):
                if source := strip.borrowed(i):
                    add(source[0])
            for a, b in needed_windows(strip):
                key = self.job(strip, a, b)[0]
                if key not in keys:
                    keys.add(key)
                    jobs.append((strip, a, b))

        for t in self.targets:
            if kind in (None, t.kind):
                for u in t.units:
                    if isinstance(u, Strip):
                        add(u)
        return jobs

    def attempts(self) -> dict[str, int]:
        return dict(self.conn.execute("SELECT window_key, attempts FROM windows WHERE status!='ok'"))

    def given_up(self, jobs: list[tuple[Strip, int, int]]) -> list[str]:
        """Windows that failed every attempt. Their targets stay unfinished until someone looks."""
        tried = self.attempts()
        return [f"{strip.key} {a + 1}-{b}" for strip, a, b in jobs
                if tried.get(self.keys[strip.key, a, b], 0) >= ATTEMPTS]


def next_model(models, tried: int, paused: dict[str, float]) -> str | None:
    """The first model with quota left. A window that failed before starts one model further along."""
    k = tried % len(models)
    return next((m for m in (*models[k:], *models[:k]) if paused.get(family(m), 0) <= time.time()), None)


def run(s: Session, scratch: Path, *, limit: int | None = None, kind: str | None = None, models=MODELS,
        concurrency: int = MAX_WORKERS, call=call_agy) -> dict:
    import method_window as W
    if not 1 <= concurrency <= MAX_WORKERS:
        raise ValueError(f"concurrency must be 1 to {MAX_WORKERS}")
    lock = s.lock_path.open("w")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)      # one run at a time: each rebuilds `splits` from its own answers
    finish_ready(s.conn, s.targets, s.answers_for)        # drops groups whose inputs changed since the last run
    tried = s.attempts()
    jobs = [j for j in s.pending(kind) if tried.get(s.keys[j[0].key, j[1], j[2]], 0) < ATTEMPTS][:limit]
    paused: dict[str, float] = {}          # subscription pool -> when its quota resets
    counts: Counter = Counter()
    stop = None

    def one(strip: Strip, a: int, b: int, model: str) -> tuple:
        key, prompt = s.job(strip, a, b)
        started = time.monotonic()
        raw = None
        try:
            with tempfile.TemporaryDirectory(prefix="window-", dir=scratch) as temp:
                files = []
                for i in range(a, b):
                    path = Path(temp, W.fname(i + 1))
                    path.write_bytes(window_image(s.reader.image(strip.pages[i].sha)))
                    files.append(path)
                raw = call(prompt, Path(temp), files, model, cleaner=cleaner)
            answer = W.parse_answer(raw, list(range(a + 1, b + 1)))
            answer = json.loads(json.dumps(answer))        # string keys, as read back from the store
            return key, "ok", answer, raw, None, time.monotonic() - started
        except (W.ParseError, KeyError, TypeError) as exc:
            return key, "parse-error", None, raw, str(exc)[:400], time.monotonic() - started
        except Exception as exc:  # one window's transport failure must not stop the others; a rerun resumes it
            return key, "call-error", None, raw, str(exc)[:400], time.monotonic() - started

    queue = list(reversed(jobs))
    with (agy_ephemeral.ConversationCleaner(enabled=call is call_agy) as cleaner,
          ThreadPoolExecutor(concurrency) as pool):
        flight: dict = {}
        while queue or flight:
            while queue and len(flight) < concurrency and not stop:
                strip, a, b = queue[-1]
                model = next_model(models, tried.get(s.keys[strip.key, a, b], 0), paused)
                if model is None:
                    stop = "quota"
                elif _drain_requested():
                    stop = "drain"
                elif counts["call-error"] >= 10 and counts["call-error"] > counts["ok"]:
                    stop = "errors"
                else:
                    job = queue.pop()
                    flight[pool.submit(one, *job, model)] = (job, model)
            if not flight:
                break
            finished, _ = wait(flight, return_when=FIRST_COMPLETED)
            for future in finished:
                job, model = flight.pop(future)
                key, status, answer, raw, error, wall = future.result()
                _touch_heartbeat()
                if status == "call-error" and _is_quota_error(error):
                    paused[family(model)] = time.time() + (_parse_reset_seconds(error) or DEFAULT_PAUSE_S)
                    queue.append(job)
                    counts["quota-refusals"] += 1
                    continue
                counts[status] += 1
                tried[key] = tried.get(key, 0) + 1
                s.conn.execute(SAVE_WINDOW,
                               (key, model, status, tried[key], json.dumps(answer) if answer else None, raw, error,
                                round(wall, 1), time.time()))
                s.conn.commit()
                if answer:
                    s.ok[key] = answer
                total = counts["ok"] + counts["parse-error"] + counts["call-error"]
                if total % 25 == 0 or status != "ok":
                    print(f"[{total}/{len(jobs)}] {model} {dict(counts)}" + (f" {error}" if error else ""), flush=True)
    finished_targets = finish_ready(s.conn, s.targets, s.answers_for)
    return {"windows": len(jobs), **counts, "stopped": stop, "targetsDone": finished_targets,
            "targets": len(s.targets), "givenUp": s.given_up(s.pending(kind)),
            "quotaResets": {k: time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(v)) for k, v in paused.items()}}


def import_windows(s: Session, results: Path) -> dict:
    """Store window replies answered elsewhere. A window's key covers its prompt and images, so a reply to text that
    changed since is left out, and each reply is parsed again here. Importing twice changes nothing."""
    import method_window as W
    files = sorted(results.rglob("*.jsonl")) if results.is_dir() else [results]
    if not files:
        raise SystemExit(f"no *.jsonl in {results}")
    lock = s.lock_path.open("w")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    s.ok = s.answered()                                   # as it stands under the lock
    wanted = {s.keys[strip.key, a, b]: (a, b) for strip, a, b in s.pending()}
    tried, counts, bad = s.attempts(), Counter(), {}
    for file in files:
        for line in file.read_text(encoding="utf-8", errors="replace").split("\n"):
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
                key, raw, error, wall = rec["window_key"], rec.get("raw_reply"), rec.get("error"), rec.get("wall_seconds")
                if not (isinstance(key, str) and isinstance(raw, str | None) and isinstance(wall, int | float | None)):
                    raise TypeError("not a reply")
            except (ValueError, KeyError, TypeError, AttributeError):   # cut off mid-write; that window is asked again
                counts["unreadable-line"] += 1
                continue
            if not raw and not error:                       # a request row, not a reply
                counts["not-a-reply"] += 1
                continue
            if key in s.ok:
                counts["already-answered"] += 1
                continue
            if key not in wanted:
                counts["not-needed"] += 1
                continue
            a, b = wanted[key]
            answer, error = None, str(error)[:400] if error else None
            if raw:
                try:
                    answer = json.loads(json.dumps(W.parse_answer(raw, list(range(a + 1, b + 1)))))
                    error = None
                except (W.ParseError, KeyError, TypeError, ValueError, AttributeError) as exc:
                    error = str(exc)[:400]
            status = "ok" if answer else "parse-error" if raw else "call-error"
            s.conn.execute(SAVE_WINDOW, (key, str(rec.get("model") or "unreported"), status, max(tried.get(key, 0), 1),
                                         json.dumps(answer) if answer else None, raw, error,
                                         wall, time.time()))
            counts[status] += 1
            if answer:
                s.ok[key] = answer
                bad.pop(key, None)
            else:
                bad[key] = error
    s.conn.commit()
    done = finish_ready(s.conn, s.targets, s.answers_for)
    return {**counts, "failed": bad, "targetsDone": done, "targets": len(s.targets), "windowsLeft": len(s.pending())}


def plan(s: Session) -> dict:
    out: dict = {"targets": len(s.targets), "pagesTakenFromACopy": s.linked}
    for kind in (SPLIT_RUN, NEW_FOLDER):
        strips = [u for t in s.targets if t.kind == kind for u in t.units if isinstance(u, Strip)]
        out[kind] = {"targets": sum(t.kind == kind for t in s.targets), "onePageFiles": sum(len(x.pages) for x in strips),
                     "windows": sum(len(needed_windows(x)) for x in strips)}
    left = s.pending()
    out["windowsLeft"], out["givenUp"] = len(left), s.given_up(left)
    return out


def summary(stage3: Path) -> dict:
    with closing(open_db(stage3)) as conn:
        out = {
            "windows": {f"{m} {st}": n for m, st, n in conn.execute(
                "SELECT model, status, count(*) FROM windows GROUP BY 1, 2")},
            "splits": {},
        }
        for kind, groups, detail in conn.execute("SELECT kind, groups_json, detail_json FROM splits WHERE status='ok'"):
            row = out["splits"].setdefault(kind, Counter())
            groups, detail = json.loads(groups), json.loads(detail)
            row.update(targets=1, files=sum(map(len, groups)), documents=len(groups),
                       multiFileDocuments=sum(len(g) > 1 for g in groups), labelPhotos=len(detail["labels"]),
                       gaps=len(detail["gaps"]), gapsTheWindowsDisagreeOn=sum(not g["agree"] for g in detail["gaps"]))
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("plan", "run", "import", "summary"))
    parser.add_argument("--state", type=Path, default=DEFAULT_STAGE1)
    parser.add_argument("--stage2", type=Path, default=DEFAULT_STAGE2)
    parser.add_argument("--kit", type=Path, default=DEFAULT_KIT)
    parser.add_argument("--out", type=Path, default=DEFAULT_STAGE3)
    parser.add_argument("--results", type=Path, help="import: a results file, or a folder of them")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--kind", choices=(SPLIT_RUN, NEW_FOLDER))
    parser.add_argument("--models", default=",".join(MODELS))
    parser.add_argument("--concurrency", type=int, default=MAX_WORKERS)
    args = parser.parse_args()
    if args.command == "import" and not (args.results and args.results.exists()):
        parser.error("import needs --results")
    os.umask(0o077)
    out = private_destination(args.out)
    if args.command == "summary":
        print(json.dumps(summary(out), indent=1))
        return
    session = Session(args.state, args.stage2, args.kit, out)
    if args.command == "plan":
        print(json.dumps(plan(session), indent=1))
        return
    if args.command == "import":
        print(json.dumps(import_windows(session, args.results), indent=1))
        return
    with tempfile.TemporaryDirectory(prefix="phase2-segment-") as scratch:
        print(json.dumps(run(session, Path(scratch), limit=args.limit, kind=args.kind,
                             models=tuple(args.models.split(",")), concurrency=args.concurrency), indent=1))


if __name__ == "__main__":
    main()
