#!/usr/bin/env python3
"""W52.bench-index-dev-parity (I01 of execution-plans/archiveocr-index-v1-plan.md).

Hand-checked direct-API (Stanford AI API Gateway) vs. cached subscription parity read
on N8 (37 pages, Persian manuscript + print, 4 clusters) and N10 (40 pages, Urdu print,
6 clusters) = 77 pages total, well under the $5.00 item cap ($50.00 shared hard stop).

Subcommands:
  pilot   Run 1 page (kalameh-007) across the 3 active arm configs to verify gateway
          billing headers (x-litellm-response-cost) and project full batch cost.
  run     Execute all missing pages across planned arms (resumable from cache; hard
          cap check before every call; stops immediately on uncertain billing/errors):
            - n8_s55_legacy         (N8, 37p, claude-sonnet-5-5, ocr_panel.PROMPT)
            - n8_s55_canonical      (N8, 37p, claude-sonnet-5-5, prompt_contract)
            - n8_gemini37_canonical (N8, 37p, gemini-3.7-flash, prompt_contract)
            - n10_gemini37_canonical(N10, 40p, gemini-3.7-flash, prompt_contract)
  score   Score all cached arms + cached subscription baselines using ocr_panel_score
          (Unicode grapheme NES, Word F1, CER, answered/refusal rates) and write:
            - ArchiveProcessor/segbench-results/archiveocr-index/spend-ledger.json
            - ArchiveProcessor/segbench-results/archiveocr-index/dev-parity-20261222.json
            - ArchiveProcessor/segbench-results/archiveocr-index/dev-parity-20261222.md

NEVER names any output file ext-*.json (extension_manifest.py invariant).
NEVER prints or writes the Stanford Gateway API key.
"""
from __future__ import annotations

import argparse
import base64
import collections
import hashlib
import json
import mimetypes
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(HERE / "corpus")]

import ocr_panel  # noqa: E402
import ocr_truth  # noqa: E402
import prompt_contract  # noqa: E402

API_URL = "https://aiapi-prod.stanford.edu/v1/chat/completions"
REHEARSAL = Path.home() / "Library/Caches/ArchiveSuiteRehearsal"
EXT_KEPT = REHEARSAL / "bench-corpus/extension-v1/kept"
CACHE_DIR = REHEARSAL / "W52.bench-index-dev-parity"
CALLS_LOG = CACHE_DIR / "calls.jsonl"
RESP_DIR = CACHE_DIR / "responses"

RESULTS_DIR = REPO_ROOT / "ArchiveProcessor/segbench-results/archiveocr-index"
LEDGER_PATH = RESULTS_DIR / "spend-ledger.json"
JSON_OUT = RESULTS_DIR / "dev-parity-20261222.json"
MD_OUT = RESULTS_DIR / "dev-parity-20261222.md"

MANIFEST_PATH = REPO_ROOT / "ArchiveProcessor/segbench-results/bench-corpus/manifest-ext-v1.jsonl"

ITEM_CAP_USD = 5.00
SHARED_HARD_STOP_USD = 50.00
EVAL_FINAL_CAP_USD = 40.00
CALL_HEADROOM_USD = 0.25

# Conservative $/M token list rates (input, output) used when gateway header is absent.
# Hard cap counts max(token_estimate, x-litellm-response-cost) on every call.
PRICE_TABLE = {
    "claude-sonnet-5-5": (3.00, 15.00),
    "gemini-3.7-flash": (0.75, 3.75),
}

# Hand-checked against GT .txt files on 2026-12-22 for all 10 clusters in N8 and N10.
# See report markdown for the exact GT line evidence per cluster.
HAND_CHECKED_CONVENTION_FLAGS: dict[str, dict[str, bool]] = {
    # N8: Yek Kalameh (18p) — every GT file begins with folio number e.g. "(۲)" .. "(۲۸)".
    "N8:yek-kalameh": {
        "include_running_heads": False,
        "include_folios": True,
        "include_marginalia": False,
        "include_footnotes": False,
        "join_line_wrap_hyphens": False,
        "expand_abbreviations": False,
        "include_deletions": False,
    },
    # N8: Vaqaye'-e Ettefaqiyeh (15p) — 14/15 GT files begin with running head "نمرهٔ ۱۱" .. "نمرهٔ ۲۹".
    "N8:vaqaye": {
        "include_running_heads": True,
        "include_folios": False,
        "include_marginalia": False,
        "include_footnotes": False,
        "join_line_wrap_hyphens": False,
        "expand_abbreviations": False,
        "include_deletions": False,
    },
    # N8: Sharaf issue 4 (3p) — continuous prose, no running heads/folios/marginalia.
    "N8:sharaf": {
        "include_running_heads": False,
        "include_folios": False,
        "include_marginalia": False,
        "include_footnotes": False,
        "join_line_wrap_hyphens": False,
        "expand_abbreviations": False,
        "include_deletions": False,
    },
    # N8: Firman of Fath 'Ali Shah (1p) — single-sheet manuscript decree, no running heads/folios.
    "N8:firman": {
        "include_running_heads": False,
        "include_folios": False,
        "include_marginalia": False,
        "include_footnotes": False,
        "join_line_wrap_hyphens": False,
        "expand_abbreviations": False,
        "include_deletions": False,
    },
    # N10: all 6 DUTI Urdu print clusters (40p) — manifest explicitly omits running heads,
    # folios, and marginal notes; GT text is continuous single-line main text.
    "N10:duti": {
        "include_running_heads": False,
        "include_folios": False,
        "include_marginalia": False,
        "include_footnotes": False,
        "join_line_wrap_hyphens": False,
        "expand_abbreviations": False,
        "include_deletions": False,
    },
}

CLUSTER_META_NOTES = {
    "N8:yek-kalameh": "18/18 GT files begin with parenthesized Persian folio number, e.g. (۲)–(۲۸).",
    "N8:vaqaye": "14/15 GT files begin with issue header line نمرهٔ ۱۱–نمرهٔ ۲۹.",
    "N8:sharaf": "3/3 GT files are continuous body text without running heads, folios, or marginalia.",
    "N8:firman": "1/1 single-sheet manuscript decree beginning العزةلله without folio or running head.",
    "N10:duti": "40/40 DUTI pages explicitly omit running heads, folios, and marginal notes (single-line main text).",
}

ARMS = [
    ("n8_s55_legacy", "N8", "claude-sonnet-5-5", "legacy", 4096),
    ("n8_s55_canonical", "N8", "claude-sonnet-5-5", "canonical", 4096),
    ("n8_gemini37_canonical", "N8", "gemini-3.7-flash", "canonical", 8192),
    ("n10_gemini37_canonical", "N10", "gemini-3.7-flash", "canonical", 8192),
]

_KEY_CACHE: str | None = None


def get_api_key() -> str:
    global _KEY_CACHE
    if _KEY_CACHE is None:
        r = subprocess.run(
            ["/usr/bin/security", "find-generic-password", "-s", "com.archiveprocessor.app", "-a", "Gateway", "-w"],
            capture_output=True,
            text=True,
        )
        if r.returncode != 0 or not r.stdout.strip():
            raise SystemExit("ERROR: no gateway key in Keychain (com.archiveprocessor.app / Gateway)")
        _KEY_CACHE = r.stdout.strip()
    return _KEY_CACHE


def cluster_key_for_row(stratum: str, page_id: str) -> str:
    if stratum == "N8":
        if page_id.startswith("kalameh-"):
            return "N8:yek-kalameh"
        if page_id.startswith("vaqaye-"):
            return "N8:vaqaye"
        if page_id.startswith("sharaf"):
            return "N8:sharaf"
        if page_id.startswith("farman-"):
            return "N8:firman"
    if stratum == "N10" and page_id.startswith("duti-"):
        return "N10:duti"
    raise ValueError(f"Unmapped cluster key for {stratum}:{page_id}")


def load_pages(stratum: str) -> list[dict]:
    out = []
    for line in MANIFEST_PATH.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        s = r.get("stratum") or r.get("stratum_id") or r.get("id", "").split(":")[0]
        if s != stratum:
            continue
        pid = r.get("page_id") or r.get("id")
        imgs = [h for h in (EXT_KEPT / stratum).glob(f"*{pid}.*") if h.suffix.lower() in (".jpg", ".jpeg", ".png")]
        txts = list((EXT_KEPT / stratum).glob(f"*{pid}.txt"))
        if len(imgs) != 1 or len(txts) != 1:
            raise FileNotFoundError(f"Expected 1 img + 1 txt for {stratum}:{pid}, got {len(imgs)}/{len(txts)}")
        ckey = cluster_key_for_row(stratum, pid)
        out.append(
            {
                "stratum": stratum,
                "page_id": pid,
                "cluster_key": ckey,
                "collection": r.get("collection", ""),
                "image_path": imgs[0],
                "truth_path": txts[0],
                "image_sha256": r.get("image_sha256", ""),
                "convention_flags": HAND_CHECKED_CONVENTION_FLAGS[ckey],
            }
        )
    out.sort(key=lambda x: x["page_id"])
    return out


def prompt_for(page: dict, mode: str) -> tuple[str, str]:
    if mode == "legacy":
        text = ocr_panel.PROMPT
        return text, hashlib.sha256(text.encode("utf-8")).hexdigest()
    if mode == "canonical":
        bundle = prompt_contract.prompt_bundle(page["convention_flags"])
        return str(bundle["text"]), str(bundle["sha256"])
    raise ValueError(f"Unknown prompt mode: {mode}")


def load_calls() -> list[dict]:
    if not CALLS_LOG.exists():
        return []
    return [json.loads(line) for line in CALLS_LOG.read_text(encoding="utf-8").splitlines() if line.strip()]


def charge_of(rec: dict) -> float:
    return max(float(rec.get("estimate_usd") or 0.0), float(rec.get("gateway_cost_usd") or 0.0))


def total_charged(calls: list[dict] | None = None) -> float:
    return sum(charge_of(r) for r in (load_calls() if calls is None else calls))


def estimate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    pin, pout = PRICE_TABLE[model]
    return round((prompt_tokens * pin + completion_tokens * pout) / 1_000_000.0, 8)


def append_call(rec: dict) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    with CALLS_LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def extract_reply_text(raw_content: str, mode: str) -> str:
    if not raw_content:
        return ""
    if mode == "legacy":
        parsed = ocr_truth.parse_draft(raw_content)
        if parsed and isinstance(parsed.get("text"), str):
            return parsed["text"]
        return raw_content.strip()
    # Canonical prompt asks for plain text only (no JSON/markdown).
    return raw_content.strip()


def call_gateway(arm_name: str, page: dict, model: str, mode: str, max_tokens: int, timeout: int = 180) -> dict:
    spent_before = total_charged()
    if spent_before + CALL_HEADROOM_USD > ITEM_CAP_USD:
        raise RuntimeError(f"CAP_GUARD: spent=${spent_before:.6f} + headroom=${CALL_HEADROOM_USD:.2f} > ${ITEM_CAP_USD:.2f}")

    prompt_text, prompt_sha = prompt_for(page, mode)
    img_path: Path = page["image_path"]
    mime = mimetypes.guess_type(img_path.name)[0] or "image/jpeg"
    b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")

    payload: dict = {
        "model": model,
        "temperature": 0,
        "max_tokens": max_tokens,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt_text},
                    {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
                ],
            }
        ],
    }
    if model.startswith("gemini-"):
        payload["reasoning_effort"] = "low"

    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        API_URL,
        data=data,
        method="POST",
        headers={
            "Authorization": "Bearer " + get_api_key(),
            "Content-Type": "application/json",
        },
    )

    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            headers = {k.lower(): v for k, v in resp.headers.items()}
            body_bytes = resp.read()
            status = resp.status
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")[:400]
        rec = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "arm": arm_name,
            "stratum": page["stratum"],
            "page_id": page["page_id"],
            "model": model,
            "prompt_mode": mode,
            "status": f"http_{e.code}",
            "estimate_usd": CALL_HEADROOM_USD if e.code >= 500 else 0.0,
            "gateway_cost_usd": None,
            "error": err_body,
        }
        append_call(rec)
        raise RuntimeError(f"HTTP {e.code} on {arm_name}/{page['page_id']}: {err_body}")
    except Exception as e:
        rec = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "arm": arm_name,
            "stratum": page["stratum"],
            "page_id": page["page_id"],
            "model": model,
            "prompt_mode": mode,
            "status": "uncertain_error",
            "estimate_usd": CALL_HEADROOM_USD,
            "gateway_cost_usd": None,
            "error": f"{type(e).__name__}: {e}",
        }
        append_call(rec)
        raise RuntimeError(f"UNCERTAIN_ERROR on {arm_name}/{page['page_id']}: {type(e).__name__}: {e}")

    wall_s = round(time.time() - t0, 3)
    parsed_json = json.loads(body_bytes.decode("utf-8"))
    choice = (parsed_json.get("choices") or [{}])[0]
    msg = choice.get("message") or {}
    content = msg.get("content") or ""
    if isinstance(content, list):
        content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
    usage = parsed_json.get("usage") or {}
    pt = int(usage.get("prompt_tokens") or 0)
    ct = int(usage.get("completion_tokens") or 0)
    est = estimate_cost(model, pt, ct)

    gw_header = headers.get("x-litellm-response-cost")
    gw_cost = None
    if gw_header not in (None, ""):
        try:
            gw_cost = round(float(gw_header), 8)
        except ValueError:
            gw_cost = None

    finish_reason = choice.get("finish_reason")
    returned_model = parsed_json.get("model")

    out_rec = {
        "arm": arm_name,
        "stratum": page["stratum"],
        "page_id": page["page_id"],
        "cluster_key": page["cluster_key"],
        "model": model,
        "returned_model": returned_model,
        "prompt_mode": mode,
        "prompt_sha256": prompt_sha,
        "finish_reason": finish_reason,
        "wall_s": wall_s,
        "prompt_tokens": pt,
        "completion_tokens": ct,
        "estimate_usd": est,
        "gateway_cost_usd": gw_cost,
        "charged_usd": max(est, gw_cost or 0.0),
        "raw_content": content,
        "text": extract_reply_text(content, mode),
    }

    out_file = RESP_DIR / arm_name / f"{page['page_id']}.json"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(out_rec, ensure_ascii=False, indent=2), encoding="utf-8")

    append_call(
        {
            "ts": datetime.now(timezone.utc).isoformat(),
            "arm": arm_name,
            "stratum": page["stratum"],
            "page_id": page["page_id"],
            "model": model,
            "returned_model": returned_model,
            "prompt_mode": mode,
            "prompt_sha256": prompt_sha,
            "status": f"http_{status}",
            "finish_reason": finish_reason,
            "wall_s": wall_s,
            "prompt_tokens": pt,
            "completion_tokens": ct,
            "estimate_usd": est,
            "gateway_cost_usd": gw_cost,
            "charged_usd": max(est, gw_cost or 0.0),
            "chars": len(out_rec["text"]),
        }
    )
    return out_rec


def cmd_pilot(_args: argparse.Namespace) -> None:
    pages_n8 = load_pages("N8")
    p = next(x for x in pages_n8 if x["page_id"] == "kalameh-007")
    print(f"Pilot page: N8/{p['page_id']} ({p['image_path'].name}, {p['image_path'].stat().st_size}B)")
    for arm_name, stratum, model, mode, max_tokens in ARMS[:3]:
        out_file = RESP_DIR / arm_name / f"{p['page_id']}.json"
        if out_file.exists():
            rec = json.loads(out_file.read_text(encoding="utf-8"))
            print(f"  [CACHED] {arm_name}: charged=${rec['charged_usd']:.6f} gw={rec['gateway_cost_usd']} est={rec['estimate_usd']} tokens={rec['prompt_tokens']}+{rec['completion_tokens']}")
            continue
        rec = call_gateway(arm_name, p, model, mode, max_tokens)
        print(
            f"  [OK] {arm_name}: wall={rec['wall_s']}s finish={rec['finish_reason']} "
            f"tokens={rec['prompt_tokens']}+{rec['completion_tokens']} "
            f"est=${rec['estimate_usd']:.6f} gw={rec['gateway_cost_usd']} "
            f"charged=${rec['charged_usd']:.6f} chars={len(rec['text'])}"
        )
    print(f"Total charged so far: ${total_charged():.6f} / ${ITEM_CAP_USD:.2f}")


def cmd_run(args: argparse.Namespace) -> None:
    selected = set(args.arms) if args.arms else {a[0] for a in ARMS}
    for arm_name, stratum, model, mode, max_tokens in ARMS:
        if arm_name not in selected:
            continue
        pages = load_pages(stratum)
        todo = [p for p in pages if not (RESP_DIR / arm_name / f"{p['page_id']}.json").exists()]
        print(f"=== Arm {arm_name} ({stratum}, {model}, {mode}): {len(pages) - len(todo)} cached, {len(todo)} to run ===", flush=True)
        for i, p in enumerate(todo, 1):
            rec = call_gateway(arm_name, p, model, mode, max_tokens)
            if i == 1 or i % 10 == 0 or i == len(todo):
                print(
                    f"  [{i}/{len(todo)}] {p['page_id']} finish={rec['finish_reason']} "
                    f"tok={rec['prompt_tokens']}+{rec['completion_tokens']} "
                    f"charged=${rec['charged_usd']:.6f} total=${total_charged():.4f}",
                    flush=True,
                )
    print(f"DONE. Total charged: ${total_charged():.6f} / ${ITEM_CAP_USD:.2f}", flush=True)


def _mean_ci_95(values: list[float]) -> tuple[float, float, float]:
    m = statistics.mean(values)
    if len(values) < 2:
        return (m, m, m)
    se = statistics.stdev(values) / (len(values) ** 0.5)
    return (m, m - 1.96 * se, m + 1.96 * se)


def load_cached_sub_n8_s55() -> dict[str, str]:
    sub_dir = REHEARSAL / "W46.claude-5-6-bench-screen/ocr-n8-s55"
    out = {}
    for f in sorted(sub_dir.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        pid = d.get("page_id") or f.stem
        out[pid] = (d.get("parsed") or {}).get("text") or ""
    return out


def load_cached_sub_hydrogen(stratum: str) -> dict[str, str]:
    p = REHEARSAL / f"W46.p24-hydrogen-sol-prompt-parity-{stratum}/responses.jsonl"
    out = {}
    if not p.exists():
        return out
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        d = json.loads(line)
        fp = d.get("fingerprint") or {}
        pid = fp.get("page_id")
        if pid:
            txt = (d.get("parsed") or {}).get("text") or d.get("text") or ""
            if not txt and d.get("raw"):
                parsed = ocr_truth.parse_draft(d["raw"])
                txt = (parsed or {}).get("text") or d["raw"]
            out[pid] = txt
    return out


def cmd_score(_args: argparse.Namespace) -> None:
    import ocr_panel_score as ops
    from rapidfuzz.distance import Levenshtein

    def score_texts(pages: list[dict], preds: dict[str, str]) -> dict:
        per_page = {}
        by_cluster: dict[str, list[float]] = collections.defaultdict(list)
        answered = 0
        refused = 0
        tot_dist = 0
        tot_ref = 0
        for p in pages:
            pid = p["page_id"]
            truth_raw = p["truth_path"].read_text(encoding="utf-8")
            hyp_raw = preds.get(pid, "")
            is_ref = bool(ocr_truth.is_refusal_reply(hyp_raw)) if hasattr(ocr_truth, "is_refusal_reply") else False
            if is_ref:
                refused += 1
                nes_val = 0.0
                wf1 = 0.0
                hyp_norm = ""
            else:
                if hyp_raw.strip():
                    answered += 1
                truth_norm = ops.normal(truth_raw, keep=ops.LONG_S_AND_LIGATURES)
                hyp_norm = ops.normal(hyp_raw, keep=ops.LONG_S_AND_LIGATURES)
                nes_val = ops.nes(truth_norm, hyp_norm)
                tc = collections.Counter(ops.tokens(truth_norm))
                hc = collections.Counter(ops.tokens(hyp_norm))
                ov = sum((tc & hc).values())
                wf1 = (2 * ov / (sum(tc.values()) + sum(hc.values()))) if (tc or hc) else 1.0
                tot_dist += Levenshtein.distance(truth_norm, hyp_norm)
                tot_ref += len(truth_norm)
            per_page[pid] = {"nes": nes_val, "word_f1": wf1, "refused": is_ref, "chars": len(hyp_raw)}
            by_cluster[p["cluster_key"]].append(nes_val)

        nes_vals = [v["nes"] for v in per_page.values()]
        wf1_vals = [v["word_f1"] for v in per_page.values()]
        m_nes, lo, hi = _mean_ci_95(nes_vals)
        macro_nes = statistics.mean(statistics.mean(vs) for vs in by_cluster.values())
        return {
            "pages": len(pages),
            "answered": answered,
            "refused": refused,
            "micro_nes": round(m_nes, 6),
            "micro_nes_ci95": [round(lo, 6), round(hi, 6)],
            "median_nes": round(statistics.median(nes_vals), 6),
            "macro_cluster_nes": round(macro_nes, 6),
            "word_f1": round(statistics.mean(wf1_vals), 6),
            "cer": round(tot_dist / tot_ref, 6) if tot_ref else 0.0,
            "nes_ge_90_rate": round(sum(1 for x in nes_vals if x >= 0.90) / len(nes_vals), 6),
            "by_cluster_nes": {k: round(statistics.mean(vs), 6) for k, vs in sorted(by_cluster.items())},
            "_per_page": per_page,
        }

    def paired_diff(name_a: str, res_a: dict, name_b: str, res_b: dict) -> dict:
        pids = sorted(set(res_a["_per_page"]) & set(res_b["_per_page"]))
        diffs = [res_a["_per_page"][pid]["nes"] - res_b["_per_page"][pid]["nes"] for pid in pids]
        md, lo, hi = _mean_ci_95(diffs)
        return {
            "pair": f"{name_a} - {name_b}",
            "n_pages": len(pids),
            "mean_nes_diff": round(md, 6),
            "diff_ci95": [round(lo, 6), round(hi, 6)],
            "median_nes_diff": round(statistics.median(diffs), 6),
            "a_wins": sum(1 for d in diffs if d > 1e-9),
            "b_wins": sum(1 for d in diffs if d < -1e-9),
            "ties": sum(1 for d in diffs if abs(d) <= 1e-9),
            "max_abs_diff": round(max(abs(d) for d in diffs), 6),
        }

    def load_gw_arm(arm_name: str) -> tuple[dict[str, str], dict]:
        d = RESP_DIR / arm_name
        preds = {}
        est = gw = chg = 0.0
        gw_count = 0
        trunc = 0
        for f in sorted(d.glob("*.json")):
            r = json.loads(f.read_text(encoding="utf-8"))
            preds[r["page_id"]] = r.get("text") or ""
            est += float(r.get("estimate_usd") or 0.0)
            if r.get("gateway_cost_usd") is not None:
                gw += float(r["gateway_cost_usd"])
                gw_count += 1
            chg += float(r.get("charged_usd") or 0.0)
            if r.get("finish_reason") == "length":
                trunc += 1
        return preds, {
            "calls": len(preds),
            "estimate_usd": round(est, 6),
            "gateway_calls": gw_count,
            "gateway_cost_usd": round(gw, 6) if gw_count else None,
            "charged_usd": round(chg, 6),
            "truncated_length": trunc,
        }

    n8_pages = load_pages("N8")
    n10_pages = load_pages("N10")

    arms_scored = {}
    arm_billing = {}
    for arm_name, stratum, _model, _mode, _mt in ARMS:
        preds, bill = load_gw_arm(arm_name)
        pages = n8_pages if stratum == "N8" else n10_pages
        if len(preds) < len(pages):
            print(f"WARN: {arm_name} has {len(preds)}/{len(pages)} pages")
        if preds:
            arms_scored[arm_name] = score_texts(pages, preds)
            arm_billing[arm_name] = bill

    sub_n8_s55 = load_cached_sub_n8_s55()
    if sub_n8_s55:
        arms_scored["sub_n8_s55_legacy"] = score_texts(n8_pages, sub_n8_s55)

    sub_n8_h = load_cached_sub_hydrogen("N8")
    if sub_n8_h:
        arms_scored["sub_n8_hydrogen_legacy"] = score_texts(n8_pages, sub_n8_h)

    sub_n10_h = load_cached_sub_hydrogen("N10")
    if sub_n10_h:
        arms_scored["sub_n10_hydrogen_legacy"] = score_texts(n10_pages, sub_n10_h)

    pairs = []
    for a, b in [
        ("n8_s55_legacy", "sub_n8_s55_legacy"),
        ("n8_s55_canonical", "n8_s55_legacy"),
        ("n8_s55_canonical", "sub_n8_s55_legacy"),
        ("n8_gemini37_canonical", "sub_n8_hydrogen_legacy"),
        ("n10_gemini37_canonical", "sub_n10_hydrogen_legacy"),
    ]:
        if a in arms_scored and b in arms_scored:
            pairs.append(paired_diff(a, arms_scored[a], b, arms_scored[b]))

    calls = load_calls()
    est_total = round(sum(float(c.get("estimate_usd") or 0.0) for c in calls), 6)
    gw_calls = [c for c in calls if c.get("gateway_cost_usd") is not None]
    gw_total = round(sum(float(c["gateway_cost_usd"]) for c in gw_calls), 6) if gw_calls else None
    charged_total = round(sum(charge_of(c) for c in calls), 6)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    # Write shared spend ledger
    ledger_doc = {
        "schema_version": 1,
        "plan": "execution-plans/archiveocr-index-v1-plan.md",
        "authorization": "OWNER_AUTHORIZATIONS.md (2026-12-22)",
        "shared_hard_stop_usd": SHARED_HARD_STOP_USD,
        "item_caps_usd": {
            "W52.bench-index-dev-parity": ITEM_CAP_USD,
            "W52.bench-index-eval-final": EVAL_FINAL_CAP_USD,
        },
        "total_estimate_usd": est_total,
        "total_gateway_cost_usd": gw_total,
        "total_charged_usd": charged_total,
        "remaining_shared_usd": round(SHARED_HARD_STOP_USD - charged_total, 6),
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "entries": [
            {
                "item": "W52.bench-index-dev-parity",
                "date": "2026-12-22",
                "route": "Stanford AI API Gateway (December PTA)",
                "calls": len(calls),
                "gateway_cost_calls": len(gw_calls),
                "estimate_usd": est_total,
                "gateway_cost_usd": gw_total,
                "charged_usd": charged_total,
                "by_arm": arm_billing,
            }
        ],
    }
    LEDGER_PATH.write_text(json.dumps(ledger_doc, indent=2) + "\n", encoding="utf-8")

    # Strip per-page dicts from committed aggregate JSON
    clean_arms = {k: {fk: fv for fk, fv in v.items() if fk != "_per_page"} for k, v in arms_scored.items()}
    report_json = {
        "schema_version": 1,
        "item": "W52.bench-index-dev-parity",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "prompt_contract_version": prompt_contract.PROMPT_CONTRACT_VERSION,
        "hand_checked_convention_flags": HAND_CHECKED_CONVENTION_FLAGS,
        "cluster_meta_notes": CLUSTER_META_NOTES,
        "billing": {
            "total_calls": len(calls),
            "gateway_cost_calls": len(gw_calls),
            "estimate_usd": est_total,
            "gateway_cost_usd": gw_total,
            "charged_usd": charged_total,
            "cap_usd": ITEM_CAP_USD,
            "by_arm": arm_billing,
        },
        "arms": clean_arms,
        "paired_comparisons": pairs,
    }
    JSON_OUT.write_text(json.dumps(report_json, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Markdown summary
    md = [
        "# ArchiveOCR-Index v1.0 — Dev Parity Read (`W52.bench-index-dev-parity`)",
        "",
        f"Date: 2026-12-22 | Route: Stanford AI API Gateway (December PTA) | Cap: `${ITEM_CAP_USD:.2f}` (`${SHARED_HARD_STOP_USD:.2f}` shared hard stop)",
        f"Total billed: **`${charged_total:.6f}`** charged (`${est_total:.6f}` token estimate; gateway header `{gw_total}` across {len(gw_calls)}/{len(calls)} calls).",
        "Shared spend ledger: [`spend-ledger.json`](spend-ledger.json).",
        "",
        "## Hand-checked `convention_flags` (verified against GT `.txt` files)",
        "",
        "| Cluster | Pages | Key flags `True` | Evidence |",
        "|---|---:|---|---|",
        f"| `N8:yek-kalameh` | 18 | `include_folios` | {CLUSTER_META_NOTES['N8:yek-kalameh']} |",
        f"| `N8:vaqaye` | 15 | `include_running_heads` | {CLUSTER_META_NOTES['N8:vaqaye']} |",
        f"| `N8:sharaf` | 3 | *(none)* | {CLUSTER_META_NOTES['N8:sharaf']} |",
        f"| `N8:firman` | 1 | *(none)* | {CLUSTER_META_NOTES['N8:firman']} |",
        f"| `N10:duti` (6 books) | 40 | *(none)* | {CLUSTER_META_NOTES['N10:duti']} |",
        "",
        "## Arm Summary (Unicode grapheme NES, strict)",
        "",
        "| Arm | Pages | Answered | Refused | Micro NES (95% CI) | Macro Cluster NES | Word F1 | CER | NES ≥0.90 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, s in clean_arms.items():
        lo, hi = s["micro_nes_ci95"]
        md.append(
            f"| `{name}` | {s['pages']} | {s['answered']} | {s['refused']} | "
            f"{s['micro_nes']:.4f} ([{lo:.4f}, {hi:.4f}]) | {s['macro_cluster_nes']:.4f} | "
            f"{s['word_f1']:.4f} | {s['cer']:.4f} | {s['nes_ge_90_rate']:.3f} |"
        )
    md.extend(
        [
            "",
            "## Paired Comparisons",
            "",
            "| Pair (`A - B`) | n | Mean Δ NES (95% CI) | Median Δ | A / B / Tie | Max |Δ| |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for pr in pairs:
        lo, hi = pr["diff_ci95"]
        md.append(
            f"| `{pr['pair']}` | {pr['n_pages']} | {pr['mean_nes_diff']:+.4f} ([{lo:+.4f}, {hi:+.4f}]) | "
            f"{pr['median_nes_diff']:+.4f} | {pr['a_wins']} / {pr['b_wins']} / {pr['ties']} | {pr['max_abs_diff']:.4f} |"
        )
    md.extend(
        [
            "",
            "## Per-Arm Billing",
            "",
            "| Arm | Calls | Estimate USD | Gateway Header USD | Charged USD | Truncated (`length`) |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for arm_name, b in arm_billing.items():
        gw_str = f"${b['gateway_cost_usd']:.6f}" if b["gateway_cost_usd"] is not None else "n/a"
        md.append(
            f"| `{arm_name}` | {b['calls']} | ${b['estimate_usd']:.6f} | {gw_str} | "
            f"${b['charged_usd']:.6f} | {b['truncated_length']} |"
        )
    md.append("")
    MD_OUT.write_text("\n".join(md), encoding="utf-8")
    print(f"Wrote:\n  {LEDGER_PATH}\n  {JSON_OUT}\n  {MD_OUT}")
    print("\n".join(md))


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("pilot")
    p_run = sub.add_parser("run")
    p_run.add_argument("--arms", nargs="*", default=None)
    sub.add_parser("score")
    args = ap.parse_args()
    if args.cmd == "pilot":
        cmd_pilot(args)
    elif args.cmd == "run":
        cmd_run(args)
    elif args.cmd == "score":
        cmd_score(args)


if __name__ == "__main__":
    main()
